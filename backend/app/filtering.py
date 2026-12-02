"""Recherche et filtres simples sur la liste d'un indice (fonctions pures, spec index-filters)."""
from collections import Counter
from collections.abc import Collection, Sequence

from app.models import RecommendationLabel, SectorOut, StockSnapshot
from app.sorting import text_key


def filter_stocks(
    stocks: Sequence[StockSnapshot],
    q: str | None = None,
    sectors: Collection[str] = (),
    labels: Collection[RecommendationLabel] = (),
    positive_upside: bool = False,
) -> list[StockSnapshot]:
    """Fiches qui passent tous les filtres fournis (ET) ; au sein d'une liste, l'une des valeurs suffit (OU)."""
    needle = text_key(q.strip()) if q else ""

    def keep(s: StockSnapshot) -> bool:
        if needle and needle not in text_key(s.name) and needle not in text_key(s.ticker):
            return False
        if sectors and s.sector not in sectors:
            return False
        if labels and s.recommendation_label not in labels:
            return False
        if positive_upside and not (s.upside_pct is not None and s.upside_pct > 0):
            return False
        return True

    return [s for s in stocks if keep(s)]


def index_sectors(stocks: Sequence[StockSnapshot]) -> list[SectorOut]:
    """Secteurs portés par les fiches, avec leur nombre de valeurs, triés par nom (sans casse ni accents)."""
    counts = Counter(s.sector for s in stocks if s.sector is not None)
    return [SectorOut(name=n, count=c) for n, c in sorted(counts.items(), key=lambda kv: text_key(kv[0]))]
