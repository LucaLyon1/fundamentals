"""Synthèse d'un indice : moyennes équipondérées sur toutes ses valeurs (fonctions pures)."""
from collections.abc import Iterable, Sequence

from app.metrics import consensus_label
from app.models import CountOut, IndexSummaryOut, MeanOut, StockSnapshot


def mean(values: Iterable[float | None]) -> MeanOut:
    known = [v for v in values if v is not None]
    return MeanOut(value=sum(known) / len(known) if known else None, count=len(known))


def _harmonic_mean(values: Iterable[float | None]) -> MeanOut:
    """PER d'un portefeuille à parts égales : n / Σ(1/PER), sur les PER strictement positifs."""
    positive = [v for v in values if v is not None and v > 0]
    return MeanOut(value=len(positive) / sum(1 / v for v in positive) if positive else None, count=len(positive))


def _buy_count(labels: Iterable[str | None]) -> CountOut:
    """Valeurs au moins à l'achat (Buy ou Strong Buy), parmi celles qui ont un consensus."""
    known = [label for label in labels if label is not None]
    return CountOut(value=sum(label in ("strong_buy", "buy") for label in known) if known else None, count=len(known))


def index_summary(stocks: Sequence[StockSnapshot]) -> IndexSummaryOut:
    with_data = [s for s in stocks if s.data_status in ("ok", "stale")]
    score = mean(s.recommendation_score for s in with_data)
    return IndexSummaryOut(
        pe=_harmonic_mean(s.pe for s in with_data),
        # 0 % compte (société sans dividende) ; `null` (inconnu) est exclu.
        dividend_yield=mean(s.dividend_yield for s in with_data),
        recommendation_score=score,
        recommendation_label=consensus_label(score.value),
        buy_count=_buy_count(s.recommendation_label for s in with_data),
        vol30=mean(s.vol30 for s in with_data),
        upside_pct=mean(s.upside_pct for s in with_data),
    )
