"""Contrat JSON de l'API (champs Python en snake_case, JSON en camelCase)."""
from datetime import date, datetime
from typing import Annotated, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from app.markets import MARKETS


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class IndexOut(ApiModel):
    id: str
    label: str
    count: int
    currency: str


class MarketOut(ApiModel):
    id: str
    label: str
    indices: list[IndexOut]


class Breakdown(ApiModel):
    strong_buy: int
    buy: int
    hold: int
    sell: int
    strong_sell: int


DataStatus = Literal["ok", "stale", "unavailable"]
RecommendationLabel = Literal["strong_buy", "buy", "hold", "sell", "strong_sell"]


class StockSnapshot(ApiModel):
    # Identité
    ticker: str
    name: str
    sector: str | None = None
    currency: str | None = None
    financial_currency: str | None = None
    indices: list[str]
    # Valorisation
    pe: float | None = None
    eps: float | None = None
    peg: float | None = None
    market_cap: float | None = None
    # Dividende
    dividend_yield: float | None = None
    ex_dividend_date: date | None = None
    # Consensus
    recommendation_score: float | None = None
    recommendation_label: RecommendationLabel | None = None
    analyst_count: int | None = None
    recommendation_breakdown: Breakdown | None = None
    # Prix
    target_price: float | None = None
    last_close: float | None = None
    last_close_date: date | None = None
    day_change: float | None = None
    day_change_pct: float | None = None
    upside: float | None = None
    upside_pct: float | None = None
    # Volatilité
    vol10: float | None = None
    vol20: float | None = None
    vol30: float | None = None
    vol50: float | None = None
    # Agenda
    next_earnings_date: date | None = None
    # Fraîcheur
    data_status: DataStatus
    as_of: datetime | None = None


class MeanOut(ApiModel):
    value: float | None
    count: int


class CountOut(ApiModel):
    """Nombre de valeurs qui remplissent une condition (`value`), parmi `count` valeurs connues."""
    value: int | None
    count: int


class IndexSummaryOut(ApiModel):
    pe: MeanOut
    dividend_yield: MeanOut
    recommendation_score: MeanOut
    recommendation_label: RecommendationLabel | None
    buy_count: CountOut
    vol30: MeanOut
    upside_pct: MeanOut


class SectorOut(ApiModel):
    name: str
    count: int


class SectorStatsOut(ApiModel):
    """Agrégats d'un secteur sur ses valeurs retenues par les filtres (spec sector-overview)."""
    name: str
    count: int
    # % de la capitalisation de tout l'indice, filtres ignorés ; null si celle-ci est inconnue.
    weight: float | None
    day_change_pct: MeanOut
    summary: IndexSummaryOut


class CalendarEventOut(ApiModel):
    """Événement corporate à venir d'une valeur (spec corporate-calendar)."""
    date: date
    type: Literal["earnings", "exDividend"]
    stock: StockSnapshot


class IndexCalendarOut(ApiModel):
    market: str
    index: str
    refreshing: bool
    # Bornes incluses de l'horizon ; `from` est un mot réservé en Python.
    from_: date = Field(alias="from")
    to: date
    events: list[CalendarEventOut]


class IndexSectorsOut(ApiModel):
    market: str
    index: str
    refreshing: bool
    sectors: list[SectorStatsOut]


class IndexStocksOut(ApiModel):
    market: str
    index: str
    last_refreshed_at: datetime | None
    refreshing: bool
    total: int
    ok_count: int
    last_close_date: date | None
    summary: IndexSummaryOut
    # Sur tout l'indice, filtres ignorés (spec index-filters).
    sectors: list[SectorOut]
    # Nombre de valeurs retenues par les filtres.
    match_count: int
    stocks: list[StockSnapshot]


# --- Couche légère de l'univers (spec universe-quotes) -------------------------

class UniverseQuote(ApiModel):
    # Identité
    ticker: str
    name: str
    market: str
    indices: list[str]
    currency: str | None = None
    # Cotation
    market_cap: float | None = None  # devise de cotation, sans conversion
    market_cap_eur: float | None = None
    pe: float | None = None
    forward_pe: float | None = None
    price_to_book: float | None = None
    dividend_yield: float | None = None
    recommendation_score: float | None = None
    recommendation_label: RecommendationLabel | None = None
    next_earnings_date: date | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None
    # Calculés sur l'historique
    last_close: float | None = None
    last_close_date: date | None = None
    day_change_pct: float | None = None
    vol10: float | None = None
    vol30: float | None = None
    vol50: float | None = None
    perf1m: float | None = Field(None, alias="perf1m")  # to_camel écrirait « perf1M »
    perf3m: float | None = Field(None, alias="perf3m")
    from_high52w: float | None = Field(None, alias="fromHigh52w")
    from_low52w: float | None = Field(None, alias="fromLow52w")
    from_ma200: float | None = None
    # Fraîcheur
    data_status: DataStatus
    as_of: datetime | None = None


class FxOut(ApiModel):
    """Unités de chaque devise pour 1 euro, au taux du rafraîchissement de l'univers."""
    date: date | None
    rates: dict[str, float]


class DeepCoverageOut(ApiModel):
    """Couverture des fiches complètes (spec deep-data-trickle)."""
    fresh: int  # valeurs de l'univers dont la fiche a moins de 24 h
    total: int
    running: bool  # compte-gouttes actif : ni désactivé, ni en pause après une limitation


class UniverseOut(ApiModel):
    last_refreshed_at: datetime | None
    refreshing: bool
    total: int
    ok_count: int
    fx: FxOut
    deep: DeepCoverageOut
    stocks: list[UniverseQuote]


# --- Screener (spec stock-screener) ----------------------------------------------

# Identifiants du catalogue (JSON, camelCase) : ils valident les critères et le tri.
LightMetric = Literal[
    "marketCapEur", "dayChangePct", "pe", "forwardPe", "priceToBook", "dividendYield", "recommendationScore",
    "vol10", "vol30", "vol50", "perf1m", "perf3m", "fromHigh52w", "fromLow52w", "fromMa200",
]
DeepMetric = Literal[
    "peg", "upsidePct", "analystCount", "revenueGrowth", "earningsGrowth", "grossMargin", "operatingMargin",
    "profitMargin", "returnOnEquity", "debtToEquity", "beta",
]
MetricId = Literal[LightMetric, DeepMetric]
ListField = Literal["market", "index", "sector", "consensus"]
ScreenerSort = Literal["name", MetricId]

MAX_CRITERIA = 20


class ScreenerStock(ApiModel):
    """Une valeur de l'univers, fusion de la couche légère, de sa fiche et de ses données approfondies."""
    ticker: str
    name: str
    market: str
    indices: list[str]
    sector: str | None = None
    currency: str | None = None
    recommendation_label: RecommendationLabel | None = None
    # Couche légère
    market_cap_eur: float | None = None
    day_change_pct: float | None = None
    pe: float | None = None
    forward_pe: float | None = None
    price_to_book: float | None = None
    dividend_yield: float | None = None
    recommendation_score: float | None = None
    vol10: float | None = None
    vol30: float | None = None
    vol50: float | None = None
    perf1m: float | None = Field(None, alias="perf1m")  # to_camel écrirait « perf1M »
    perf3m: float | None = Field(None, alias="perf3m")
    from_high52w: float | None = Field(None, alias="fromHigh52w")
    from_low52w: float | None = Field(None, alias="fromLow52w")
    from_ma200: float | None = None
    # Couche approfondie
    peg: float | None = None
    upside_pct: float | None = None
    analyst_count: int | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    gross_margin: float | None = None
    operating_margin: float | None = None
    profit_margin: float | None = None
    return_on_equity: float | None = None
    debt_to_equity: float | None = None
    beta: float | None = None
    deep_as_of: datetime | None = None


class RangeCriterion(ApiModel):
    kind: Literal["range"]
    metric: MetricId
    min: float | None = None
    max: float | None = None

    @model_validator(mode="after")
    def _bounds(self) -> "RangeCriterion":
        if self.min is None and self.max is None:
            raise ValueError("Un critère numérique demande au moins une borne")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("Le minimum dépasse le maximum")
        return self


class ListCriterion(ApiModel):
    kind: Literal["list"]
    field: ListField
    values: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _known_values(self) -> "ListCriterion":
        allowed = {
            "market": {m.id for m in MARKETS},
            "index": {i.id for m in MARKETS for i in m.indices},
            "consensus": set(get_args(RecommendationLabel)),
        }.get(self.field)
        unknown = [v for v in self.values if allowed is not None and v not in allowed]
        if unknown:
            raise ValueError(f"Valeurs inconnues pour {self.field} : {', '.join(unknown)}")
        return self


Criterion = Annotated[RangeCriterion | ListCriterion, Field(discriminator="kind")]


class ScreenerQuery(ApiModel):
    match: Literal["all", "any"] = "all"
    criteria: list[Criterion] = Field(default_factory=list, max_length=MAX_CRITERIA)
    sort: ScreenerSort = "marketCapEur"
    order: Literal["asc", "desc"] = "desc"
    offset: int = Field(0, ge=0)
    limit: int = Field(20, ge=1, le=500)


class UniverseStatusOut(ApiModel):
    last_refreshed_at: datetime | None
    refreshing: bool
    fx: FxOut
    deep: DeepCoverageOut


class ScreenerOut(ApiModel):
    total: int
    match_count: int
    missing_data: int
    universe: UniverseStatusOut
    stocks: list[ScreenerStock]


# --- Page d'une valeur ---------------------------------------------------------

class PricePoint(ApiModel):
    date: date
    close: float


class StockDetails(ApiModel):
    total_revenue: float | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    gross_margin: float | None = None
    operating_margin: float | None = None
    profit_margin: float | None = None
    return_on_equity: float | None = None
    total_debt: float | None = None
    total_cash: float | None = None
    debt_to_equity: float | None = None
    free_cashflow: float | None = None
    beta: float | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None


class ConsensusMonth(ApiModel):
    period: Literal["-3m", "-2m", "-1m", "0m"]
    strong_buy: int
    buy: int
    hold: int
    sell: int
    strong_sell: int


class TargetRange(ApiModel):
    low: float | None = None
    mean: float | None = None
    median: float | None = None
    high: float | None = None


class StockDetailsRecord(ApiModel):
    """Ce que le rafraîchissement du marché enregistre pour la page d'une valeur (table `stock_details`)."""
    history: list[PricePoint]
    details: StockDetails
    consensus_trend: list[ConsensusMonth]
    target_range: TargetRange


class NewsItem(ApiModel):
    title: str
    publisher: str | None = None
    published_at: datetime
    url: str
    summary: str | None = None


class NewsRecord(ApiModel):
    """Actualités en cache d'une valeur (table `news`)."""
    items: list[NewsItem]
    fetched_at: datetime


class NewsOut(ApiModel):
    items: list[NewsItem]
    fetched_at: datetime | None
    refreshing: bool


# --- Révisions des analystes (spec analyst-revisions) ----------------------------

EpsPeriod = Literal["0q", "+1q", "0y", "+1y"]


class BrokerActionRecord(ApiModel):
    """Action d'un courtier telle que Yahoo la donne (code `up`, `down`, `init`, `main` ou `reit`)."""
    date: date
    firm: str | None = None
    action: Literal["up", "down", "init", "main", "reit"]
    from_grade: str | None = None
    to_grade: str | None = None
    prior_target: float | None = None
    target: float | None = None


class EpsTrendRecord(ApiModel):
    """BPA moyen attendu d'une période, actuel et d'il y a 7, 30 et 90 jours."""
    period: EpsPeriod
    current: float
    ago7d: float | None = None
    ago30d: float | None = None
    ago90d: float | None = None
    up_last30d: int | None = None
    down_last30d: int | None = None
    currency: str | None = None


class RevisionsRecord(ApiModel):
    """Révisions en cache d'une valeur (table `analyst_revisions`)."""
    actions: list[BrokerActionRecord]
    eps: list[EpsTrendRecord]
    fetched_at: datetime


class VoteChange(ApiModel):
    since: Literal["-1m", "-2m", "-3m"]
    buy: int
    hold: int
    sell: int
    score_from: float | None
    score_to: float | None
    score_change: float | None


class ActionWindow(ApiModel):
    days: int
    upgrades: int
    downgrades: int
    initiations: int
    maintained: int
    target_raised: int
    target_lowered: int


class BrokerAction(ApiModel):
    date: date
    firm: str | None
    action: Literal["upgrade", "downgrade", "init", "maintain", "reiterate"]
    from_grade: str | None
    to_grade: str | None
    prior_target: float | None
    target: float | None


class BrokerActionsOut(ApiModel):
    windows: list[ActionWindow]
    recent: list[BrokerAction]


class EpsRevision(ApiModel):
    period: EpsPeriod
    current: float
    # to_camel écrirait « change7D », « upLast30D »
    change7d: float | None = Field(alias="change7d")
    change30d: float | None = Field(alias="change30d")
    change90d: float | None = Field(alias="change90d")
    up_last30d: int | None = Field(alias="upLast30d")
    down_last30d: int | None = Field(alias="downLast30d")
    currency: str | None


class RevisionsOut(ApiModel):
    votes: list[VoteChange]
    actions: BrokerActionsOut | None
    eps: list[EpsRevision] | None
    fetched_at: datetime | None
    refreshing: bool


class StockPageOut(ApiModel):
    market: str
    indices: list[str]
    last_refreshed_at: datetime | None
    refreshing: bool
    stock: StockSnapshot
    history: list[PricePoint]
    details: StockDetails | None
    consensus_trend: list[ConsensusMonth] | None
    target_range: TargetRange | None
    news: NewsOut
    revisions: RevisionsOut


# --- Macro (spec macro-dashboard) ---------------------------------------------

MacroSource = Literal["yahoo", "fred", "shiller"]
# price : cours (variations en %, colorées) ; index : VIX (en %, non colorées) ;
# rate : taux (niveau en %, variations en pb) ; spread : écart de taux (niveau en points de %, variations en pb).
MarketUnit = Literal["price", "index", "rate", "spread"]


class MacroPoint(ApiModel):
    date: date
    value: float


class MarketSeriesOut(ApiModel):
    id: str
    label: str
    source: MacroSource
    unit: MarketUnit
    last: float | None = None
    last_date: date | None = None
    # Variations : en % (price, index) ou en pb (rate, spread). Alias explicites : `to_camel` écrirait « change1D ».
    change_1d: float | None = Field(None, alias="change1d")
    change_1w: float | None = Field(None, alias="change1w")
    change_1m: float | None = Field(None, alias="change1m")
    change_ytd: float | None = None
    change_1y: float | None = Field(None, alias="change1y")
    history: list[MacroPoint] = []
    data_status: DataStatus = "unavailable"
    as_of: datetime | None = None


class EconomySeriesOut(ApiModel):
    id: str
    label: str
    zone: Literal["us", "ea"]
    source: MacroSource = "fred"
    frequency: Literal["monthly", "quarterly", "weekly", "policy"]
    unit: Literal["percent", "thousands", "points", "billions", "index"]
    last: float | None = None
    # Période de la dernière valeur : 1er jour du mois ou du trimestre ; pour un taux directeur, date du dernier changement.
    period: date | None = None
    previous: float | None = None
    previous_period: date | None = None
    # Écart dernier − précédent : en points de %, en milliers, en points (indice compris) ou en milliards de dollars ;
    # en pb pour un taux directeur.
    change: float | None = None
    year_ago: float | None = None
    history: list[MacroPoint] = []
    data_status: DataStatus = "unavailable"
    as_of: datetime | None = None


class ValuationEstimate(ApiModel):
    """Estimation à date : valeur officielle × évolution du S&P 500 depuis la fin du trimestre."""
    value: float
    date: date  # clôture du S&P 500 utilisée


class ValuationSeriesOut(ApiModel):
    id: str
    label: str
    sources: list[MacroSource]
    unit: Literal["ratio", "percent"]
    frequency: Literal["monthly", "quarterly"]
    decimals: int  # décimales d'affichage, propres à l'indicateur
    last: float | None = None
    period: date | None = None  # 1er jour du mois ou du trimestre
    median: float | None = None  # sur tout l'historique
    percentile: int | None = None  # part, en %, des valeurs antérieures strictement inférieures à la dernière
    since: date | None = None  # première période de l'historique
    estimate: ValuationEstimate | None = None
    history: list[MacroPoint] = []  # tout l'historique
    data_status: DataStatus = "unavailable"
    as_of: datetime | None = None


class ValuationGroupOut(ApiModel):
    id: str
    label: str
    series: list[ValuationSeriesOut]


class MarketGroupOut(ApiModel):
    id: str
    label: str
    series: list[MarketSeriesOut]


class EconomyGroupOut(ApiModel):
    id: str
    label: str
    series: list[EconomySeriesOut]


class MacroOut(ApiModel):
    last_refreshed_at: datetime | None
    refreshing: bool
    valuation: list[ValuationGroupOut]
    markets: list[MarketGroupOut]
    economy: list[EconomyGroupOut]


# --- Market-wide News (spec market-news) ---------------------------------------

NewsCategory = Literal["macro", "equities", "rates", "commodities_fx", "corporate", "geopolitics"]
ScoringMethod = Literal["jev", "deterministic"]
NewsSentiment = Literal["bullish", "neutral", "bearish"]


class NewsTickerOut(ApiModel):
    """Cotation d'une valeur liée à un article, lue dans la couche légère de l'univers au moment de la requête."""
    ticker: str
    name: str
    currency: str | None = None
    last_close: float | None = None
    day_change_pct: float | None = None


class MarketNewsItemOut(ApiModel):
    id: str
    title: str
    summary: str | None = None
    publisher: str | None = None
    published_at: datetime
    url: str
    category: NewsCategory
    importance: int = Field(ge=1, le=5)
    scoring_method: ScoringMethod
    why_it_matters: str | None = None
    related_tickers: list[str] = []
    # Défaut « neutral » : les articles mis en cache avant l'ajout du champ restent lisibles.
    sentiment: NewsSentiment = "neutral"
    # Rempli à la requête (cours du jour), jamais stocké avec l'article.
    tickers: list[NewsTickerOut] = []


class MarketNewsOut(ApiModel):
    last_refreshed_at: datetime | None
    refreshing: bool
    total_count: int
    match_count: int
    items: list[MarketNewsItemOut]


# --- Terminal (spec ai-terminal) --------------------------------------------------

class Provenance(ApiModel):
    """Origine d'un chiffre du Terminal : sources, date de la dernière récupération réussie, péremption."""
    sources: list[str]
    as_of: datetime | None = None
    stale: bool = False


class TerminalMessage(ApiModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class TerminalCardState(ApiModel):
    """Ce que le serveur doit savoir d'une carte du canvas pour décider de l'élaguer ou la modifier."""
    id: str
    type: str
    title: str
    pinned: bool = False
    subjects: list[str] = []
    content: dict | None = None  # la carte complète (JSON du catalogue) : validée seulement pour la modifier


class TerminalContext(ApiModel):
    """Contexte préchargé par une passerelle d'un autre onglet (page d'une valeur, Screener, Macro, News)."""
    source: Literal["stock", "screener", "macro", "news"] | None = None
    tickers: list[str] = Field(default_factory=list, max_length=20)


class TerminalStreamRequest(ApiModel):
    prompt: str = Field(min_length=1, max_length=2000)
    history: list[TerminalMessage] = Field(default_factory=list, max_length=40)
    cards: list[TerminalCardState] = Field(default_factory=list, max_length=60)
    context: TerminalContext | None = None
