"""Agrégats par secteur d'un indice (fonctions pures, spec sector-overview)."""
from collections import defaultdict
from collections.abc import Sequence

from app.models import SectorStatsOut, StockSnapshot
from app.sorting import text_key
from app.summary import index_summary, mean


def accounts_currency(currency: str | None) -> str | None:
    """Devise des comptes : Londres cote en pence (GBp), mais les capitalisations sont en livres (GBP)."""
    return "GBP" if currency == "GBp" else currency


def _cap_in_index_currency(s: StockSnapshot, index_currency: str) -> float | None:
    """Capitalisation comparable à celle de l'indice : connue et dans sa devise des comptes, sinon None."""
    if s.market_cap is None or accounts_currency(s.currency) != accounts_currency(index_currency):
        return None
    return s.market_cap


def sector_stats(
    all_stocks: Sequence[StockSnapshot], retained: Sequence[StockSnapshot], index_currency: str,
) -> list[SectorStatsOut]:
    """Une entrée par secteur des valeurs retenues (avec données et secteur connu), triée par nom.

    Le poids rapporte la capitalisation des valeurs retenues du secteur à celle de tout l'indice, filtres
    ignorés ; seules comptent les capitalisations dans la devise des comptes de l'indice.
    """
    groups: dict[str, list[StockSnapshot]] = defaultdict(list)
    for s in retained:
        if s.sector is not None and s.data_status in ("ok", "stale"):
            groups[s.sector].append(s)

    caps = (_cap_in_index_currency(s, index_currency) for s in all_stocks)
    index_cap = sum(c for c in caps if c is not None)

    def weight(group: list[StockSnapshot]) -> float | None:
        if index_cap <= 0:
            return None
        caps = (_cap_in_index_currency(s, index_currency) for s in group)
        return sum(c for c in caps if c is not None) / index_cap * 100

    return [
        SectorStatsOut(
            name=name,
            count=len(group),
            weight=weight(group),
            day_change_pct=mean(s.day_change_pct for s in group),
            summary=index_summary(group),
        )
        for name, group in sorted(groups.items(), key=lambda kv: text_key(kv[0]))
    ]
