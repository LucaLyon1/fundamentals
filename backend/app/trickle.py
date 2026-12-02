"""Compte-gouttes : rafraîchit en arrière-plan les fiches complètes de tout l'univers, une valeur à la fois.

L'ordre se relit dans le cache à chaque pas : une fiche écrite entre-temps par un rafraîchissement de
marché est vue aussitôt, et n'est pas reprise.
"""
import logging
import os
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from app.cache import Cache
from app.markets import Universe
from app.refresh import FetchOutcome, Refresher, utcnow
from app.universe import members

log = logging.getLogger(__name__)

STALE_AFTER = timedelta(hours=24)
MIN_INTERVAL = 3.0  # pause entre deux récupérations, en secondes
BUSY_RECHECK = 5.0  # nouvelle vérification pendant un rafraîchissement de marché
MAX_IDLE_WAIT = 600.0  # attente plafonnée quand tout est frais, pour rester réactif
RATE_LIMIT_PAUSE = 600.0  # pause après une limitation de débit persistante


def settings_from_env(env: Mapping[str, str] = os.environ) -> tuple[bool, float]:
    """`(actif, pause)` d'après `FUNDAMENTALS_TRICKLE` et `FUNDAMENTALS_TRICKLE_INTERVAL` (3 s au minimum)."""
    enabled = env.get("FUNDAMENTALS_TRICKLE", "").strip().lower() != "off"
    try:
        interval = float(env.get("FUNDAMENTALS_TRICKLE_INTERVAL", MIN_INTERVAL))
    except ValueError:
        interval = MIN_INTERVAL
    return enabled, max(MIN_INTERVAL, interval)


@dataclass(frozen=True)
class Step:
    kind: Literal["fetched", "busy", "fresh"]
    wait: float  # secondes avant le pas suivant
    ticker: str | None = None
    outcome: FetchOutcome | None = None


class DeepTrickle:
    def __init__(
        self,
        universe: Universe,
        cache: Cache,
        refresher: Refresher,
        interval: float = MIN_INTERVAL,
        enabled: bool = True,
        clock: Callable[[], datetime] = utcnow,
        sleep: Callable[[float], object] | None = None,
    ):
        self.universe, self.cache, self.refresher = universe, cache, refresher
        self.interval, self.enabled, self.clock = max(MIN_INTERVAL, interval), enabled, clock
        self._stop = threading.Event()
        # Par défaut, une pause est une attente interrompue par `stop()`.
        self.sleep = sleep or self._stop.wait
        self._thread: threading.Thread | None = None
        self._rate_limited = False
        # Dernière tentative en échec par valeur : sa fiche garde son ancienne date, il faut passer à la suivante.
        self._failed_at: dict[str, datetime] = {}

    @property
    def running(self) -> bool:
        """Actif : démarré, ni arrêté, ni en pause après une limitation de débit."""
        return (self._thread is not None and self._thread.is_alive()
                and not self._stop.is_set() and not self._rate_limited)

    def fresh_count(self) -> int:
        """Nombre de valeurs de l'univers dont la fiche a moins de 24 h."""
        as_of, now = self.cache.read_as_of(), self.clock()
        return sum(1 for _, c in members(self.universe) if c.ticker in as_of and now - as_of[c.ticker] < STALE_AFTER)

    def step(self) -> Step:
        if self.refresher.any_running():
            return Step("busy", BUSY_RECHECK)
        as_of, now = self.cache.read_as_of(), self.clock()

        def last_seen(ticker: str) -> datetime | None:
            dates = [d for d in (as_of.get(ticker), self._failed_at.get(ticker)) if d is not None]
            return max(dates, default=None)

        # Jamais récupérée d'abord, puis la plus ancienne ; à égalité, l'ordre de l'univers.
        ranked = [(last_seen(c.ticker), i, market, c) for i, (market, c) in enumerate(members(self.universe))]
        seen, _, market, c = min(ranked, key=lambda r: (r[0] is not None, r[0] or now, r[1]))
        if seen is not None and now - seen < STALE_AFTER:
            return Step("fresh", min((seen + STALE_AFTER - now).total_seconds(), MAX_IDLE_WAIT))

        outcome = self.refresher.refresh_one(market, c)
        if outcome == "failed":
            self._failed_at[c.ticker] = now
        else:
            self._failed_at.pop(c.ticker, None)
        wait = RATE_LIMIT_PAUSE if outcome == "rate_limited" else self.interval
        return Step("fetched", wait, c.ticker, outcome)

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                step = self.step()
            except Exception:
                log.exception("Pas du compte-gouttes interrompu")
                step = Step("busy", BUSY_RECHECK)
            if step.outcome == "rate_limited":
                log.warning("Yahoo limite le débit : compte-gouttes en pause %d min", RATE_LIMIT_PAUSE // 60)
            elif step.kind == "fetched":
                log.info("Compte-gouttes : %s %s", step.ticker, step.outcome)
            self._rate_limited = step.outcome == "rate_limited"
            self.sleep(step.wait)
            self._rate_limited = False

    def start(self) -> bool:
        if not self.enabled or self._thread is not None:
            return False
        self._thread = threading.Thread(target=self.run, name="deep-trickle", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
