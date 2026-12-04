"""Révisions des analystes d'une valeur (spec analyst-revisions).

- Fonctions pures : variation des votes, fenêtres de 30 et 90 jours, actions récentes et variations du BPA,
  calculées à chaque réponse à partir du cache.
- `RevisionsFetcher` : récupération à la demande, en arrière-plan, gardée en cache 24 h (calqué sur `NewsFetcher`).
"""
import logging
import threading
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta

from app.cache import Cache
from app.models import (
    ActionWindow, BrokerAction, BrokerActionRecord, BrokerActionsOut, ConsensusMonth, EpsRevision, EpsTrendRecord,
    RevisionsOut, RevisionsRecord, VoteChange,
)
from app.refresh import utcnow
from app.retry import with_retry
from app.source_yahoo import download_revisions, normalize_revisions

log = logging.getLogger(__name__)

REVISIONS_TTL = timedelta(hours=24)
# Après un échec, pas de nouvelle tentative avant ce délai (la page interroge l'API toutes les 2,5 s).
REVISIONS_RETRY_AFTER = timedelta(minutes=15)
WINDOWS = (30, 90)
RECENT_LIMIT = 10
ACTION_NAMES = {"up": "upgrade", "down": "downgrade", "init": "init", "main": "maintain", "reit": "reiterate"}


# --- Calculs purs ----------------------------------------------------------------

def _score(m: ConsensusMonth) -> float | None:
    """Moyenne des votes pondérés de 1 (strong buy) à 5 (strong sell), comme le score moyen Yahoo."""
    votes = (m.strong_buy, m.buy, m.hold, m.sell, m.strong_sell)
    total = sum(votes)
    return round(sum(w * n for w, n in enumerate(votes, 1)) / total, 2) if total else None


def vote_changes(consensus_trend: list[ConsensusMonth] | None) -> list[VoteChange]:
    """Votes du mois en cours comparés à ceux de -1m, -2m puis -3m ; un mois absent ne donne pas d'élément."""
    by_period = {m.period: m for m in consensus_trend or []}
    now = by_period.get("0m")
    if now is None:
        return []
    out = []
    for since in ("-1m", "-2m", "-3m"):
        past = by_period.get(since)
        if past is None:
            continue
        score_from, score_to = _score(past), _score(now)
        out.append(VoteChange(
            since=since,
            buy=(now.strong_buy + now.buy) - (past.strong_buy + past.buy),
            hold=now.hold - past.hold,
            sell=(now.sell + now.strong_sell) - (past.sell + past.strong_sell),
            score_from=score_from,
            score_to=score_to,
            # Scores arrondis avant l'écart : l'écart affiché est celui des deux scores affichés.
            score_change=round(score_to - score_from, 2) if score_from is not None and score_to is not None else None,
        ))
    return out


def action_windows(actions: list[BrokerActionRecord], today: date) -> list[ActionWindow]:
    """Décompte des actions des courtiers sur 30 puis 90 jours avant `today`."""
    out = []
    for days in WINDOWS:
        inside = [a for a in actions if today - timedelta(days=days) <= a.date <= today]
        known = [a for a in inside if a.prior_target is not None and a.target is not None]
        out.append(ActionWindow(
            days=days,
            upgrades=sum(a.action == "up" for a in inside),
            downgrades=sum(a.action == "down" for a in inside),
            initiations=sum(a.action == "init" for a in inside),
            maintained=sum(a.action in ("main", "reit") for a in inside),
            target_raised=sum(a.target > a.prior_target for a in known),
            target_lowered=sum(a.target < a.prior_target for a in known),
        ))
    return out


def recent_actions(actions: list[BrokerActionRecord]) -> list[BrokerAction]:
    """Les 10 actions les plus récentes, de la plus récente à la plus ancienne."""
    latest = sorted(actions, key=lambda a: a.date, reverse=True)[:RECENT_LIMIT]
    return [BrokerAction(
        date=a.date, firm=a.firm, action=ACTION_NAMES[a.action], from_grade=a.from_grade, to_grade=a.to_grade,
        prior_target=a.prior_target, target=a.target,
    ) for a in latest]


def _change(current: float, past: float | None) -> float | None:
    """Variation en % ; la valeur absolue au dénominateur garde le sens de la révision d'une perte attendue."""
    return round((current - past) / abs(past) * 100, 2) if past else None


def eps_rows(eps: list[EpsTrendRecord]) -> list[EpsRevision]:
    return [EpsRevision(
        period=e.period, current=e.current,
        change7d=_change(e.current, e.ago7d), change30d=_change(e.current, e.ago30d),
        change90d=_change(e.current, e.ago90d),
        up_last30d=e.up_last30d, down_last30d=e.down_last30d, currency=e.currency,
    ) for e in eps]


# --- Récupération à la demande ----------------------------------------------------

class RevisionsFetcher:
    def __init__(
        self,
        cache: Cache,
        fetch: Callable[[str], dict] = download_revisions,
        attempts: int = 3,
        backoff: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.cache, self.fetch = cache, fetch
        self.attempts, self.backoff, self.sleep, self.clock = attempts, backoff, sleep, clock
        self._running: set[str] = set()
        self._failed_at: dict[str, datetime] = {}
        self._lock = threading.Lock()

    def is_fetching(self, ticker: str) -> bool:
        with self._lock:
            return ticker in self._running

    def revisions_for(self, ticker: str, consensus_trend: list[ConsensusMonth] | None) -> RevisionsOut:
        """Révisions en cache ; lance une récupération en arrière-plan si elles manquent ou ont plus de 24 h.
        Les votes viennent du `consensusTrend` déjà enregistré : ils ne dépendent pas de la récupération."""
        record = self.cache.read_revisions(ticker)
        now = self.clock()
        stale = record is None or now - record.fetched_at > REVISIONS_TTL
        with self._lock:
            failed_at = self._failed_at.get(ticker)
        if stale and (failed_at is None or now - failed_at >= REVISIONS_RETRY_AFTER):
            self.start_background(ticker)
        return RevisionsOut(
            votes=vote_changes(consensus_trend),
            actions=BrokerActionsOut(windows=action_windows(record.actions, now.date()),
                                     recent=recent_actions(record.actions)) if record else None,
            eps=eps_rows(record.eps) if record else None,
            fetched_at=record.fetched_at if record else None,
            refreshing=self.is_fetching(ticker),
        )

    def start_background(self, ticker: str) -> bool:
        """Une seule récupération à la fois par valeur."""
        with self._lock:
            if ticker in self._running:
                return False
            self._running.add(ticker)

        def run():
            try:
                self._fetch(ticker)
                with self._lock:
                    self._failed_at.pop(ticker, None)
            except Exception as exc:
                # Échec : les révisions déjà en cache restent servies ; nouvel essai après REVISIONS_RETRY_AFTER.
                log.warning("Échec de récupération des révisions de %s : %r", ticker, exc)
                with self._lock:
                    self._failed_at[ticker] = self.clock()
            finally:
                with self._lock:
                    self._running.discard(ticker)

        threading.Thread(target=run, name=f"revisions-{ticker}", daemon=True).start()
        return True

    def _fetch(self, ticker: str) -> None:
        raw = with_retry(lambda: self.fetch(ticker), self.attempts, self.backoff, self.sleep)
        now = self.clock()
        self.cache.write_revisions(ticker, RevisionsRecord(**normalize_revisions(raw, now.date()), fetched_at=now))
