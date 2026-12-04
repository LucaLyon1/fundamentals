"""Panier de sous-jacents (spec basket-analytics) : calculs purs, sans cache ni réseau.

Séries de clôtures → volatilités, corrélations, position technique ; fiches → verdict de fondamentaux ;
le tout assemblé en `BasketAnalysis`. La sélection par critères est gloutonne et déterministe.
"""
import math
import statistics
from collections.abc import Callable
from datetime import date
from typing import Literal

from pydantic import Field

from app.metrics import realized_vol
from app.models import ApiModel, PricePoint, ScreenerStock

MIN_BASKET = 2
MAX_BASKET = 10
DEFAULT_BASKET = 4
MAX_CANDIDATES = 15  # plus grandes capitalisations gardées par la sélection par critères
VOL_WINDOWS = (30, 90, 252)
DAILY_WINDOW = 252  # rendements quotidiens communs
WEEKLY_WINDOW = 104  # rendements hebdomadaires communs (2 ans)
MIN_COMMON_RETURNS = 60
DRAWDOWN_1Y, DRAWDOWN_5Y = 252, 1260
RANGE_WINDOW = 252
NEAR_HIGH = -5.0  # écart au plus haut historique, en %
DEEP_DROP = -30.0

CorrelationMethod = Literal["daily", "weekly"]
Preference = Literal["low", "high", "any"]
Verdict = Literal["solid", "mixed", "fragile", "unknown"]
TestStatus = Literal["pass", "fail", "unknown"]
Flag = Literal["near_high", "deep_drop"]


# --- Rendements, volatilités et corrélations ---------------------------------------

def log_returns(points: list[PricePoint], method: CorrelationMethod) -> dict[object, float]:
    """Rendements logarithmiques indexés par date (quotidiens) ou par semaine ISO (hebdomadaires, sur la
    dernière clôture de chaque semaine), pour aligner deux séries sur leurs dates communes."""
    if method == "weekly":
        last_of_week: dict[tuple[int, int], float] = {}
        for p in points:
            last_of_week[p.date.isocalendar()[:2]] = p.close
        keyed = sorted(last_of_week.items())
    else:
        keyed = [(p.date, p.close) for p in points]
    return {k1: math.log(c1 / c0) for (_, c0), (k1, c1) in zip(keyed, keyed[1:]) if c0 > 0 and c1 > 0}


def volatilities(points: list[PricePoint]) -> dict[int, float | None]:
    """Volatilité réalisée annualisée (%) sur 30, 90 et 252 séances ; `None` si l'historique est trop court."""
    closes = [p.close for p in points]
    return {n: realized_vol(closes, n) for n in VOL_WINDOWS}


def correlation_method(markets: list[str]) -> CorrelationMethod:
    """Hebdomadaire dès que le panier mêle l'Asie à l'Europe ou aux États-Unis (clôtures non simultanées)."""
    return "weekly" if "asia" in markets and ({"europe", "us"} & set(markets)) else "daily"


def pair_correlation(a: dict[object, float], b: dict[object, float], window: int) -> tuple[float | None, int]:
    """Corrélation de Pearson sur les `window` derniers rendements communs, et leur nombre.
    `None` sous 60 rendements communs ou si une série est constante."""
    common = sorted(set(a) & set(b))[-window:]
    n = len(common)
    if n < MIN_COMMON_RETURNS:
        return None, n
    xs, ys = [a[k] for k in common], [b[k] for k in common]
    try:
        return max(-1.0, min(1.0, statistics.correlation(xs, ys))), n
    except statistics.StatisticsError:
        return None, n


class CorrelationMatrix(ApiModel):
    tickers: list[str]
    matrix: list[list[float | None]]
    method: CorrelationMethod
    window: str  # « 1 an », « 2 ans »
    observations: int | None  # plus petit nombre de rendements communs d'une paire connue


def correlation_matrix(series: dict[str, list[PricePoint]], tickers: list[str],
                       method: CorrelationMethod) -> CorrelationMatrix:
    window = WEEKLY_WINDOW if method == "weekly" else DAILY_WINDOW
    returns = {t: log_returns(series.get(t, []), method) for t in tickers}
    n = len(tickers)
    matrix: list[list[float | None]] = [[1.0 if i == j else None for j in range(n)] for i in range(n)]
    counts = []
    for i in range(n):
        for j in range(i + 1, n):
            rho, count = pair_correlation(returns[tickers[i]], returns[tickers[j]], window)
            matrix[i][j] = matrix[j][i] = rho
            if rho is not None:
                counts.append(count)
    return CorrelationMatrix(tickers=tickers, matrix=matrix, method=method,
                             window="2 ans" if method == "weekly" else "1 an",
                             observations=min(counts) if counts else None)


def basket_volatility(vols: list[float | None], matrix: list[list[float | None]]) -> float | None:
    """Volatilité du panier équipondéré : √(Σᵢ Σⱼ wᵢ wⱼ σᵢ σⱼ ρᵢⱼ), w = 1/n ; `None` si une donnée manque."""
    n = len(vols)
    if n == 0 or any(v is None for v in vols) or any(r is None for row in matrix for r in row):
        return None
    variance = sum(vols[i] * vols[j] * matrix[i][j] for i in range(n) for j in range(n)) / n ** 2
    return math.sqrt(max(variance, 0.0))


# --- Position technique -------------------------------------------------------------

def max_drawdown(closes: list[float]) -> float | None:
    """Plus forte baisse (%) depuis un plus haut précédent ; 0 si la série ne baisse jamais."""
    if len(closes) < 2:
        return None
    peak, worst = closes[0], 0.0
    for c in closes:
        peak = max(peak, c)
        worst = min(worst, c / peak - 1)
    return worst * 100


class Position(ApiModel):
    all_time_high: float | None = None
    all_time_high_date: date | None = None
    from_all_time_high: float | None = None  # en %, ≤ 0
    max_drawdown_1y: float | None = Field(None, alias="maxDrawdown1y")  # to_camel écrirait « maxDrawdown1Y »
    max_drawdown_5y: float | None = Field(None, alias="maxDrawdown5y")
    history_start: date | None = None
    range52w: float | None = Field(None, alias="range52w")  # 0 au plus bas, 100 au plus haut
    flags: list[Flag] = []


def position(points: list[PricePoint]) -> Position:
    """Plus haut historique, drawdowns 1 et 5 ans (sur l'historique disponible s'il est plus court),
    position dans le range 52 semaines et repères."""
    if not points:
        return Position()
    closes = [p.close for p in points]
    high = max(points, key=lambda p: p.close)  # la première date en cas d'égalité
    from_high = (closes[-1] / high.close - 1) * 100 if high.close > 0 else None
    year = closes[-RANGE_WINDOW:]
    low52, high52 = min(year), max(year)
    flags: list[Flag] = []
    gap = round(from_high, 6) if from_high is not None else None  # bornes incluses malgré l'arrondi flottant
    if gap is not None and gap >= NEAR_HIGH:
        flags.append("near_high")
    if gap is not None and gap <= DEEP_DROP:
        flags.append("deep_drop")
    return Position(
        all_time_high=high.close, all_time_high_date=high.date, from_all_time_high=from_high,
        max_drawdown_1y=max_drawdown(closes[-(DRAWDOWN_1Y + 1):]),
        max_drawdown_5y=max_drawdown(closes[-(DRAWDOWN_5Y + 1):]),
        history_start=points[0].date,
        range52w=(closes[-1] - low52) / (high52 - low52) * 100 if high52 > low52 else None,
        flags=flags,
    )


# --- Fondamentaux ------------------------------------------------------------------

class FundamentalTest(ApiModel):
    id: str
    label: str
    status: TestStatus


# (id, libellé, champ, test) ; dette / fonds propres est un ratio (1,5 = 150 %).
FUNDAMENTAL_TESTS: tuple[tuple[str, str, str, Callable[[float], bool]], ...] = (
    ("revenueGrowth", "Croissance du CA > 0", "revenue_growth", lambda v: v > 0),
    ("earningsGrowth", "Croissance des bénéfices > 0", "earnings_growth", lambda v: v > 0),
    ("operatingMargin", "Marge opérationnelle ≥ 10 %", "operating_margin", lambda v: v >= 10),
    ("returnOnEquity", "ROE ≥ 10 %", "return_on_equity", lambda v: v >= 10),
    ("freeCashflow", "Free cash flow > 0", "free_cashflow", lambda v: v > 0),
    ("debtToEquity", "Dette / fonds propres < 150 %", "debt_to_equity", lambda v: v < 1.5),
)
MIN_KNOWN_TESTS = 4


def fundamental_tests(values: dict[str, float | None]) -> list[FundamentalTest]:
    """`values` : champs de la fiche (`revenue_growth`, …, `free_cashflow`, `debt_to_equity`)."""
    out = []
    for test_id, label, field, check in FUNDAMENTAL_TESTS:
        v = values.get(field)
        out.append(FundamentalTest(id=test_id, label=label,
                                   status="unknown" if v is None else "pass" if check(v) else "fail"))
    return out


def verdict(tests: list[FundamentalTest]) -> Verdict:
    known = [t for t in tests if t.status != "unknown"]
    if len(known) < MIN_KNOWN_TESTS:
        return "unknown"
    share = sum(t.status == "pass" for t in known) / len(known)
    return "solid" if share >= 0.8 else "fragile" if share <= 0.4 else "mixed"


def fundamentals_of(stock: ScreenerStock, free_cashflow: float | None) -> dict[str, float | None]:
    fields = {field: getattr(stock, field) for _, _, field, _ in FUNDAMENTAL_TESTS if field != "free_cashflow"}
    return fields | {"free_cashflow": free_cashflow}


# --- Assemblage ----------------------------------------------------------------------

class BasketRow(ApiModel):
    ticker: str
    name: str
    market: str
    sector: str | None = None
    currency: str | None = None
    market_cap_eur: float | None = None
    vol30: float | None = None
    vol90: float | None = None
    vol252: float | None = None
    verdict: Verdict
    tests: list[FundamentalTest]
    dividend_yield: float | None = None
    next_earnings_date: date | None = None
    position: Position


class CorrelatedPair(ApiModel):
    a: str
    b: str
    correlation: float


class NextEarnings(ApiModel):
    ticker: str
    date: date


class BasketAggregates(ApiModel):
    count: int
    currencies: list[str]
    multi_currency: bool
    mean_vol252: float | None
    basket_vol252: float | None
    mean_correlation: float | None
    least_correlated: CorrelatedPair | None
    most_correlated: CorrelatedPair | None
    mean_dividend_yield: float | None
    next_earnings: NextEarnings | None
    solid_count: int
    fragile_count: int


class BasketAnalysis(ApiModel):
    rows: list[BasketRow]
    aggregates: BasketAggregates
    correlation: CorrelationMatrix


class StockInputs(ApiModel):
    """Ce que le cache apporte pour une valeur, en plus de sa ligne du Screener."""
    stock: ScreenerStock
    free_cashflow: float | None = None
    next_earnings_date: date | None = None
    history: list[PricePoint] = []


def _mean(values: list[float | None]) -> float | None:
    known = [v for v in values if v is not None]
    return statistics.fmean(known) if known else None


def aggregates(rows: list[BasketRow], corr: CorrelationMatrix, today: date | None = None) -> BasketAggregates:
    currencies = list(dict.fromkeys(r.currency for r in rows if r.currency))
    pairs = [CorrelatedPair(a=corr.tickers[i], b=corr.tickers[j], correlation=corr.matrix[i][j])
             for i in range(len(corr.tickers)) for j in range(i + 1, len(corr.tickers))
             if corr.matrix[i][j] is not None]
    upcoming = sorted((r.next_earnings_date, r.ticker) for r in rows
                      if r.next_earnings_date is not None and (today is None or r.next_earnings_date >= today))
    return BasketAggregates(
        count=len(rows),
        currencies=currencies,
        multi_currency=len(currencies) > 1,
        mean_vol252=_mean([r.vol252 for r in rows]),
        basket_vol252=basket_volatility([r.vol252 for r in rows], corr.matrix),
        mean_correlation=_mean([p.correlation for p in pairs]),
        least_correlated=min(pairs, key=lambda p: p.correlation) if pairs else None,
        most_correlated=max(pairs, key=lambda p: p.correlation) if pairs else None,
        mean_dividend_yield=_mean([r.dividend_yield for r in rows]),
        next_earnings=NextEarnings(ticker=upcoming[0][1], date=upcoming[0][0]) if upcoming else None,
        solid_count=sum(r.verdict == "solid" for r in rows),
        fragile_count=sum(r.verdict == "fragile" for r in rows),
    )


def basket_row(inputs: StockInputs) -> BasketRow:
    s = inputs.stock
    vols = volatilities(inputs.history)
    tests = fundamental_tests(fundamentals_of(s, inputs.free_cashflow))
    return BasketRow(
        ticker=s.ticker, name=s.name, market=s.market, sector=s.sector, currency=s.currency,
        market_cap_eur=s.market_cap_eur, vol30=vols[30], vol90=vols[90], vol252=vols[252],
        verdict=verdict(tests), tests=tests, dividend_yield=s.dividend_yield,
        next_earnings_date=inputs.next_earnings_date, position=position(inputs.history),
    )


def analyze(inputs: list[StockInputs], today: date | None = None) -> BasketAnalysis:
    """Lignes, agrégats et matrice d'un panier, dans l'ordre des valeurs données."""
    rows = [basket_row(i) for i in inputs]
    tickers = [i.stock.ticker for i in inputs]
    corr = correlation_matrix({i.stock.ticker: i.history for i in inputs}, tickers,
                              correlation_method([i.stock.market for i in inputs]))
    return BasketAnalysis(rows=rows, aggregates=aggregates(rows, corr, today), correlation=corr)


# --- Sélection par critères -----------------------------------------------------------

class BasketParams(ApiModel):
    count: int = DEFAULT_BASKET
    markets: list[str] = []
    sectors: list[str] = []
    vol30_min: float | None = None
    vol30_max: float | None = None
    solid_fundamentals: bool = False
    correlation: Preference = "any"
    include: list[str] = []
    exclude: list[str] = []


def _by_cap(s: ScreenerStock) -> tuple[float, str]:
    return (-(s.market_cap_eur or 0.0), s.ticker)


def filter_candidates(rows: list[ScreenerStock], params: BasketParams, verdicts: dict[str, Verdict]) -> list[ScreenerStock]:
    """Valeurs qui passent les critères (une donnée de filtre manquante exclut la valeur), sans les valeurs
    imposées ni exclues, réduites aux 15 plus grandes capitalisations en euros."""
    skip = set(params.include) | set(params.exclude)

    def keep(s: ScreenerStock) -> bool:
        if s.ticker in skip or s.market_cap_eur is None:
            return False
        if params.markets and s.market not in params.markets:
            return False
        if params.sectors and s.sector not in params.sectors:
            return False
        if params.vol30_min is not None and (s.vol30 is None or s.vol30 < params.vol30_min):
            return False
        if params.vol30_max is not None and (s.vol30 is None or s.vol30 > params.vol30_max):
            return False
        return not params.solid_fundamentals or verdicts.get(s.ticker) == "solid"

    return sorted(filter(keep, rows), key=_by_cap)[:MAX_CANDIDATES]


def select_basket(candidates: list[ScreenerStock], include: list[str], count: int, preference: Preference,
                  correlation: Callable[[str, str], float | None]) -> list[str]:
    """Panier glouton : les valeurs imposées, ou à défaut la plus grande capitalisation, puis une à une la
    candidate de corrélation moyenne la plus faible (`low`) ou la plus forte (`high`) avec les valeurs déjà
    retenues, ou la plus grande capitalisation (`any`). Égalités : capitalisation, puis ticker."""
    count = max(MIN_BASKET, min(count, MAX_BASKET))
    pool = sorted(candidates, key=_by_cap)
    chosen = list(dict.fromkeys(include))[:count]
    if not chosen and pool:
        chosen.append(pool[0].ticker)
    remaining = [s for s in pool if s.ticker not in chosen]
    while len(chosen) < count and remaining:
        if preference == "any":
            pick = remaining[0]
        else:
            def score(s: ScreenerStock) -> tuple[int, float, float, str]:
                mean = _mean([correlation(s.ticker, t) for t in chosen])
                if mean is None:  # corrélation inconnue : en dernier
                    return (1, 0.0, *_by_cap(s))
                return (0, mean if preference == "low" else -mean, *_by_cap(s))
            pick = min(remaining, key=score)
        chosen.append(pick.ticker)
        remaining.remove(pick)
    return chosen
