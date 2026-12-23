"""Suggestions de sous-jacents à ajouter au panier d'un produit (spec underlying-suggestions) : calculs purs.

Présélection sur la corrélation moyenne avec le panier aux 6 mois des fiches, filtres « Fondamentaux solides » et
« Grandes capitalisations », tri ; puis, sur l'historique long des seules valeurs rendues, corrélation sur 1 an comme le
Diagnostic et volatilité sur la durée du produit.
"""
import statistics
from typing import Literal

from app.basket import DAILY_WINDOW, pair_correlation
from app.metrics import TRADING_DAYS, realized_vol
from app.models import ApiModel, ScreenerStock

SUGGESTIONS = 9  # affichées trois par trois
LARGE_CAP_USD = 100e9
SuggestionSort = Literal["correlation", "correlation_high", "peg", "upside"]
# Indices proposés à un panier fait uniquement d'indices (change suggest-index-underlyings) : ticker Yahoo, libellé,
# devise et marché (le marché choisit corrélation quotidienne ou hebdomadaire, comme pour une action).
INDEX_CANDIDATES: tuple[tuple[str, str, str, str], ...] = (
    ("^GSPC", "S&P 500", "USD", "us"), ("^NDX", "Nasdaq 100", "USD", "us"), ("^DJI", "Dow Jones", "USD", "us"),
    ("^OEX", "S&P 100", "USD", "us"), ("^RUT", "Russell 2000", "USD", "us"),
    ("^STOXX50E", "Euro Stoxx 50", "EUR", "europe"), ("^FCHI", "CAC 40", "EUR", "europe"),
    ("^GDAXI", "DAX", "EUR", "europe"), ("^FTSE", "FTSE 100", "GBp", "europe"), ("^SSMI", "SMI", "CHF", "europe"),
    ("^AEX", "AEX", "EUR", "europe"), ("^IBEX", "IBEX 35", "EUR", "europe"), ("FTSEMIB.MI", "FTSE MIB", "EUR", "europe"),
    ("^N225", "Nikkei 225", "JPY", "asia"), ("^HSI", "Hang Seng", "HKD", "asia"), ("^KS11", "KOSPI", "KRW", "asia"),
    ("^AXJO", "S&P/ASX 200", "AUD", "asia"),
)


class Suggestion(ApiModel):
    ticker: str
    name: str
    sector: str | None = None
    currency: str | None = None
    correlation: float  # moyenne avec les sous-jacents du panier
    vol_pct: float | None = None  # volatilité historique annualisée sur la durée du produit, en %
    peg: float | None = None
    upside_pct: float | None = None
    kind: Literal["stock", "index"] = "stock"


def mean_correlation(candidate: dict[object, float], basket: list[dict[object, float]],
                     window: int = DAILY_WINDOW) -> float | None:
    """Moyenne des corrélations avec chaque sous-jacent sur les `window` derniers rendements communs ; None si l'une
    d'elles est inconnue (moins de 60 rendements)."""
    values = [pair_correlation(candidate, b, window)[0] for b in basket]
    return None if not values or None in values else statistics.fmean(values)


def solid(row: ScreenerStock) -> bool:
    """« Fondamentaux solides » : PEG connu, strictement positif et d'au plus 2, potentiel positif."""
    return row.peg is not None and 0 < row.peg <= 2 and row.upside_pct is not None and row.upside_pct > 0


def large(row: ScreenerStock, usd_per_eur: float | None) -> bool:
    """« Grandes capitalisations » : plus de 100 milliards de dollars ; capitalisation ou taux inconnus, écartée."""
    return row.market_cap_eur is not None and usd_per_eur is not None and row.market_cap_eur * usd_per_eur >= LARGE_CAP_USD


def rank(rows: list[ScreenerStock], correlations: dict[str, float], sort: SuggestionSort, solid_only: bool,
         large_only: bool = False, usd_per_eur: float | None = None) -> list[ScreenerStock]:
    """Les neuf premières valeurs retenues, une donnée inconnue en dernier (un PEG négatif ou nul compte pour inconnu)."""
    key = {
        "correlation": lambda r: correlations[r.ticker],
        "correlation_high": lambda r: -correlations[r.ticker],  # worst-of moins risqué
        "peg": lambda r: r.peg if r.peg is not None and r.peg > 0 else None,
        "upside": lambda r: -r.upside_pct if r.upside_pct is not None else None,
    }[sort]
    kept = [r for r in rows if r.ticker in correlations and (not solid_only or solid(r))
            and (not large_only or large(r, usd_per_eur))]
    return sorted(kept, key=lambda r: (key(r) is None, key(r) or 0.0, r.ticker))[:SUGGESTIONS]


def maturity_vol(closes: list[float], months: int) -> float | None:
    """Volatilité des rendements quotidiens sur la durée du produit ; None si l'historique est plus court."""
    return realized_vol(closes, round(months / 12 * TRADING_DAYS))


def suggestion(row: ScreenerStock, correlation: float, vol_pct: float | None,
               kind: Literal["stock", "index"] = "stock") -> Suggestion:
    return Suggestion(ticker=row.ticker, name=row.name, sector=row.sector, currency=row.currency,
                      correlation=correlation, vol_pct=vol_pct, peg=row.peg, upside_pct=row.upside_pct, kind=kind)
