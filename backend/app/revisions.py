"""Révisions des analystes d'une valeur (spec analyst-revisions) : variation des votes, calculée à chaque réponse
à partir du `consensusTrend` en cache, sans appel Yahoo."""
from app.models import ConsensusMonth, VoteChange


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


def month_score_change_pct(consensus_trend: list[ConsensusMonth] | None) -> float | None:
    """Variation relative du score depuis -1m, en % (colonne Consensus du tableau) ; négative = amélioration."""
    change = next((c for c in vote_changes(consensus_trend) if c.since == "-1m"), None)
    if change is None or change.score_change is None:
        return None
    return change.score_change / change.score_from * 100
