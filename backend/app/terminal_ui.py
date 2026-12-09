"""Catalogue GenUI « Option A » du Terminal (spec ai-terminal) et sélection des cartes par Jev.

Le catalogue est fermé : une carte est l'un des modèles ci-dessous (union discriminée par `type`), validée
strictement avant envoi. Les cartes de faits ne portent que des chiffres issus des outils déterministes ; les
cartes d'opinion ne portent que du texte rédigé par les agents.
"""
import json
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, TypeAdapter
from pydantic.alias_generators import to_camel
from typesafe_sdk import Choice, Noul, Score

from app.ai_clients import JevDecisionClient
from app.basket import MAX_BASKET, MIN_BASKET, BasketAggregates, BasketRow
from app.product_analytics import Backtest, PricingGrid, Sensitivities
from app.structurer import Archetype, PayoffPoint, ProductStats, ProductTerms, StressRow
from app.terminal_tools import RiskFreeRate, Underlying
from app.visual_grammar import ResolvedVisual
from app.models import (
    ApiModel, Breakdown, MetricId, NewsSentiment, PricePoint, Provenance, RecommendationLabel, TargetRange,
    TerminalMessage,
)

Density = Literal["compact", "standard", "expanded"]
EpistemicKind = Literal["facts", "opinion", "hybrid"]
Stance = Literal["bullish", "neutral", "bearish"]


class StrictModel(ApiModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class CardBase(StrictModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    title: str = Field(min_length=1, max_length=120)
    priority: float = Field(0.5, ge=0, le=1)
    density: Density = "standard"
    pinned: bool = False
    epistemic_kind: EpistemicKind
    provenance: Provenance
    subjects: list[str] = []  # valeurs ou thème couverts (« AAPL », « macro ») : aide l'élagage des tours suivants


# --- Cartes de faits ------------------------------------------------------------------

KpiFormat = Literal["pct", "signedPct", "multiple", "money", "compactMoney", "number", "bp"]


class Kpi(StrictModel):
    label: str
    value: float | None
    format: KpiFormat
    currency: str | None = None


class KpiStripCard(CardBase):
    type: Literal["KpiStripCard"] = "KpiStripCard"
    epistemic_kind: Literal["facts"] = "facts"
    ticker: str | None = None
    items: list[Kpi] = Field(min_length=1, max_length=8)


class StockMetrics(StrictModel):
    """Les indicateurs du catalogue du Screener (`MetricId`) : une ligne de tableau les porte tous, et la liste
    `columns` de la carte choisit ceux qui s'affichent. Ajouter une colonne ne demande donc aucun nouveau chiffre."""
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


# Identifiant de colonne (camelCase, celui de l'API) -> attribut de `StockMetrics`.
METRIC_FIELDS: dict[str, str] = {f.alias or to_camel(n): n for n, f in StockMetrics.model_fields.items()}

# Colonnes d'un tableau de valeurs : un indicateur du catalogue, ou une colonne propre à la carte.
TableColumn = Literal[MetricId, "sector", "consensus", "perf", "sectorMedian"]
FUNDAMENTALS_COLUMNS: list[str] = [
    "marketCapEur", "pe", "forwardPe", "peg", "priceToBook", "dividendYield", "revenueGrowth", "operatingMargin",
    "profitMargin", "returnOnEquity", "debtToEquity", "upsidePct", "consensus",
]
DROP_SCREEN_COLUMNS: list[str] = [
    "sector", "marketCapEur", "perf", "sectorMedian", "fromHigh52w", "revenueGrowth", "earningsGrowth", "operatingMargin", "pe",
    "forwardPe", "upsidePct", "consensus",
]
MAX_TABLE_ROWS = 12
MAX_CHART_SERIES = 5  # séries d'un graphique de cours, lignes d'un profil de risque


class FundamentalsRow(StockMetrics):
    ticker: str
    name: str
    currency: str | None = None
    sector: str | None = None
    recommendation_label: RecommendationLabel | None = None


class FundamentalsTableCard(CardBase):
    type: Literal["FundamentalsTableCard"] = "FundamentalsTableCard"
    epistemic_kind: Literal["facts"] = "facts"
    columns: list[TableColumn] = Field(default_factory=lambda: list(FUNDAMENTALS_COLUMNS), min_length=1)
    rows: list[FundamentalsRow] = Field(min_length=1, max_length=MAX_TABLE_ROWS)


class PriceSeries(StrictModel):
    ticker: str
    currency: str | None = None
    points: list[PricePoint] = Field(min_length=2)


class PriceChartCard(CardBase):
    type: Literal["PriceChartCard"] = "PriceChartCard"
    epistemic_kind: Literal["facts"] = "facts"
    period: Literal["6mo", "1y", "2y", "5y"]
    series: list[PriceSeries] = Field(min_length=1, max_length=MAX_CHART_SERIES)


class ConsensusCard(CardBase):
    type: Literal["ConsensusCard"] = "ConsensusCard"
    epistemic_kind: Literal["facts"] = "facts"
    ticker: str
    currency: str | None = None
    recommendation_label: RecommendationLabel | None = None
    recommendation_score: float | None = None
    analyst_count: int | None = None
    breakdown: Breakdown | None = None
    last_close: float | None = None
    target_range: TargetRange | None = None
    upside_pct: float | None = None


class StatementLine(StrictModel):
    statement: Literal["income", "balance", "cashflow"]
    line: str
    label: str
    values: list[float | None]


class FinancialStatementsCard(CardBase):
    type: Literal["FinancialStatementsCard"] = "FinancialStatementsCard"
    epistemic_kind: Literal["facts"] = "facts"
    ticker: str
    currency: str | None = None
    periods: list[date] = Field(min_length=1)
    lines: list[StatementLine] = Field(min_length=1)


class MacroItem(StrictModel):
    id: str
    label: str
    kind: Literal["market", "economy"]
    # Marché : price, index, rate, spread ; économie : percent, thousands, points.
    unit: Literal["price", "index", "rate", "spread", "percent", "thousands", "points"]
    last: float | None = None
    change: float | None = None  # marché : variation 1 mois (en % ou en pb) ; économie : écart au précédent
    period: date | None = None  # date de la dernière valeur
    frequency: Literal["monthly", "quarterly", "policy"] | None = None  # économie : l'écart d'un taux directeur est en pb


class MacroContextCard(CardBase):
    type: Literal["MacroContextCard"] = "MacroContextCard"
    epistemic_kind: Literal["facts"] = "facts"
    items: list[MacroItem] = Field(min_length=1)


class RiskRow(StrictModel):
    ticker: str
    period: Literal["6mo", "1y", "2y", "5y"]
    sessions: int
    vol30: float | None = None
    annual_vol: float | None = None
    max_drawdown: float | None = None
    period_return: float | None = None
    beta: float | None = None
    from_high52w: float | None = None
    from_low52w: float | None = None


class RiskProfileCard(CardBase):
    type: Literal["RiskProfileCard"] = "RiskProfileCard"
    epistemic_kind: Literal["facts"] = "facts"
    rows: list[RiskRow] = Field(min_length=1, max_length=MAX_CHART_SERIES)


class BreadthItem(StrictModel):
    """Agrégats d'un marché ou d'un secteur sur l'univers en cache (spec terminal-specialists)."""
    group: Literal["market", "sector"]
    key: str
    label: str
    count: int
    perf1m: float | None = Field(None, alias="perf1m")
    perf3m: float | None = Field(None, alias="perf3m")
    above_ma200: float | None = None
    forward_pe: float | None = None
    vol30: float | None = None


class MarketBreadthCard(CardBase):
    type: Literal["MarketBreadthCard"] = "MarketBreadthCard"
    epistemic_kind: Literal["facts"] = "facts"
    markets: list[BreadthItem] = Field(min_length=1)
    sectors: list[BreadthItem] = []


class TechnicalRow(StrictModel):
    """Indicateurs techniques d'une valeur, calculés sur ses clôtures quotidiennes."""
    ticker: str
    currency: str | None = None
    sessions: int
    last_close: float | None = None
    sma20: float | None = None
    sma50: float | None = None
    sma200: float | None = None
    vs_sma20: float | None = None
    vs_sma50: float | None = None
    vs_sma200: float | None = None
    cross50_200: Literal["golden", "death"] | None = None
    cross50_200_date: date | None = None
    rsi14: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    macd_hist: float | None = None
    macd_cross: Literal["bullish", "bearish"] | None = None
    macd_cross_date: date | None = None
    trend: Literal["up", "down", "neutral"]
    supports: list[float] = []
    resistances: list[float] = []
    range52w: float | None = None
    window_high: float | None = None
    window_high_date: date | None = None
    from_window_high: float | None = None


class TechnicalSnapshotCard(CardBase):
    type: Literal["TechnicalSnapshotCard"] = "TechnicalSnapshotCard"
    epistemic_kind: Literal["facts"] = "facts"
    period: Literal["6mo", "1y", "2y", "5y"]
    rows: list[TechnicalRow] = Field(min_length=1, max_length=MAX_TABLE_ROWS)


class NewsImpactItem(StrictModel):
    id: str
    title: str
    url: str
    publisher: str | None = None
    published_at: datetime
    importance: int = Field(ge=1, le=5)
    sentiment: NewsSentiment
    related_tickers: list[str] = []


class NewsImpactCard(CardBase):
    type: Literal["NewsImpactCard"] = "NewsImpactCard"
    epistemic_kind: Literal["facts"] = "facts"
    items: list[NewsImpactItem] = Field(min_length=1, max_length=8)


class DropScreenRowOut(StockMetrics):
    ticker: str
    name: str
    sector: str | None = None
    perf: float | None = None  # variation sur la période du screening
    sector_median: float | None = None
    recommendation_label: RecommendationLabel | None = None
    in_basket: bool = False  # retenue par l'Analyst dans son panier


class DropScreenCard(CardBase):
    type: Literal["DropScreenCard"] = "DropScreenCard"
    epistemic_kind: Literal["facts"] = "facts"
    period: Literal["1m", "3m"]
    criteria: list[str] = Field(min_length=1)
    scope_count: int
    match_count: int
    selected_count: int | None = None  # valeurs retenues (le nombre demandé) ; absent des vues plus anciennes
    columns: list[TableColumn] = Field(default_factory=lambda: list(DROP_SCREEN_COLUMNS), min_length=1)
    rows: list[DropScreenRowOut] = Field(min_length=1, max_length=MAX_TABLE_ROWS)


class BasketCard(CardBase):
    """Panier construit (spec basket-analytics) : une ligne par valeur, dans l'ordre du panier, et ses agrégats.
    Le verdict de chaque ligne est contraint à `solid | mixed | fragile | unknown` (« Solides », « Mixtes »,
    « Fragiles », « Inconnus »). La matrice de corrélation passe par le visuel qui porte le même `basketId`."""
    type: Literal["BasketCard"] = "BasketCard"
    epistemic_kind: Literal["facts"] = "facts"
    basket_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    mode: Literal["named", "criteria"]
    criteria: list[str] = []  # libellés en clair ; vide pour un panier de valeurs citées
    aggregates: BasketAggregates
    rows: list[BasketRow] = Field(min_length=MIN_BASKET, max_length=MAX_BASKET)
    missing_history: list[str] = []  # valeurs dont l'historique n'a pas pu être lu


# Avertissement des cartes d'un produit structuré (spec product-structurer), affiché en Texte 3.
PRODUCT_DISCLAIMER = ("Simulation indicative sur paramètres historiques, ni cotation d'émetteur ni conseil "
                      "d'investissement. Hors marge de structuration, volatilité implicite, coûts de financement "
                      "et ajustement quanto.")


class ProductCardBase(CardBase):
    """Carte d'un produit structuré : faits calculés par le moteur déterministe. `productId` relie les trois cartes
    d'un produit ; `basketId` (absent pour une valeur seule), le panier dont elles suivent les modifications."""
    epistemic_kind: Literal["facts"] = "facts"
    product_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    basket_id: str | None = None
    params: ProductTerms
    disclaimer: Literal[PRODUCT_DISCLAIMER] = PRODUCT_DISCLAIMER


class LossExample(ApiModel):
    """Mauvais cas chiffré : performance finale 10 points sous la protection, et remboursement lu sur le payoff."""
    performance: float
    redemption: float  # dernier coupon compris s'il est versé ; barrière touchée pour une barrière américaine
    american: bool = False


class BacktestSummary(ApiModel):
    """Ce que la carte « Le produit en clair » retient du backtest (spec product-structurer, « Le produit dans le
    passé »)."""
    launches: int
    first_launch: date
    last_launch: date
    loss_frequency: float
    early_recall_frequency: float | None = None


class ProductSummaryCard(ProductCardBase):
    """« Le produit en clair » : les faits d'un produit pour un non-spécialiste, mis en phrases par le frontend."""
    type: Literal["ProductSummaryCard"] = "ProductSummaryCard"
    underlyings: list[Underlying] = Field(min_length=1, max_length=MAX_BASKET)
    stats: ProductStats  # sans l'échéancier des observations
    loss_example: LossExample | None = None  # nul pour la note protégée : le plancher suffit
    backtest: BacktestSummary | None = None
    backtest_note: str | None = None  # motif de l'absence du backtest


class TermSheetCard(ProductCardBase):
    """Paramètres, sous-jacents, taux, coupon au pair, indicateurs simulés et échéancier des observations."""
    type: Literal["TermSheetCard"] = "TermSheetCard"
    underlyings: list[Underlying] = Field(min_length=1, max_length=MAX_BASKET)
    rate: RiskFreeRate
    stats: ProductStats
    notes: list[str] = []  # paramètres corrigés (bornes, maturité arrondie)


class PayoffDiagramCard(ProductCardBase):
    """Remboursement à maturité selon la performance finale du panier, au coupon de référence."""
    type: Literal["PayoffDiagramCard"] = "PayoffDiagramCard"
    reference_coupon_pct: float | None = None
    participation_pct: float | None = None
    points: list[PayoffPoint] = Field(min_length=2)


class ScenarioStressCard(ProductCardBase):
    """Cinq scénarios, même graine, au coupon (ou à la participation) de référence."""
    type: Literal["ScenarioStressCard"] = "ScenarioStressCard"
    reference_coupon_pct: float | None = None
    participation_pct: float | None = None
    rows: list[StressRow] = Field(min_length=1, max_length=8)


# Avertissement du backtest (spec product-analytics), affiché en Texte 3.
BACKTEST_DISCLAIMER = ("Performances passées, qui ne préjugent pas des performances futures. Panier d'aujourd'hui : "
                       "les valeurs disparues n'y figurent pas (biais du survivant). Lancements hebdomadaires qui se "
                       "chevauchent et ne sont pas indépendants. Coupon d'aujourd'hui appliqué au passé.")


class BacktestCard(ProductCardBase):
    """Le produit relancé chaque semaine sur l'historique réel du panier (spec product-analytics)."""
    type: Literal["BacktestCard"] = "BacktestCard"
    disclaimer: Literal[BACKTEST_DISCLAIMER] = BACKTEST_DISCLAIMER
    backtest: Backtest


class PricingGridCard(ProductCardBase):
    """Coupon (ou participation) au pair et probabilité de perte : barrière (ou plancher) × maturité."""
    type: Literal["PricingGridCard"] = "PricingGridCard"
    grid: PricingGrid


class SensitivityCard(ProductCardBase):
    """Sensibilités du coupon au pair à la corrélation, à la volatilité, au dividende et à chaque sous-jacent."""
    type: Literal["SensitivityCard"] = "SensitivityCard"
    sensitivities: Sensitivities


PRODUCT_CARD_TYPES = ("ProductSummaryCard", "TermSheetCard", "PayoffDiagramCard", "ScenarioStressCard", "BacktestCard",
                      "PricingGridCard", "SensitivityCard")


# --- Cartes d'opinion -----------------------------------------------------------------

class OpinionSection(StrictModel):
    """Rubrique propre à un spécialiste : « Régime », « Valorisation », « Niveaux clés »…"""
    label: str = Field(min_length=1, max_length=40)
    items: list[str] = Field(min_length=1, max_length=8)


class ThesisSynthesisCard(CardBase):
    type: Literal["ThesisSynthesisCard"] = "ThesisSynthesisCard"
    epistemic_kind: Literal["opinion"] = "opinion"
    # Les spécialistes ; « analyst » et « economist » restent valides pour relire les vues sauvegardées.
    agent: Literal["market_strategist", "financial_analyst", "technical_analyst", "structurer", "analyst", "economist"]
    headline: str
    stance: Stance
    sections: list[OpinionSection] = Field(default_factory=list, max_length=4)
    points: list[str] = Field(min_length=1, max_length=6)
    risks: list[str] = Field(default_factory=list, max_length=5)


class AgentVisualCard(CardBase):
    """Visuel d'un spécialiste (spec agent-visuals) : modèle de sa bibliothèque résolu sur les faits du tour. Opinion
    s'il lit un modèle nourri d'hypothèses de l'IA (DCF), faits sinon. Aucun chiffre ne vient d'un LLM."""
    type: Literal["AgentVisualCard"] = "AgentVisualCard"
    epistemic_kind: Literal["facts", "opinion"]
    agent: Literal["market_strategist", "financial_analyst", "technical_analyst"]
    template_id: str
    template_status: Literal["builtin", "kept", "draft"]
    visual: ResolvedVisual
    basket_id: str | None = None  # panier construit lu par le visuel : il suit les modifications du panier


class MentorCritiqueCard(CardBase):
    """Carte de l'ancien Trader Mentor : plus produite, conservée pour relire les vues sauvegardées."""
    type: Literal["MentorCritiqueCard"] = "MentorCritiqueCard"
    epistemic_kind: Literal["opinion"] = "opinion"
    agent: Literal["trader_mentor"] = "trader_mentor"
    headline: str
    strengths: list[str] = Field(default_factory=list, max_length=5)
    biases: list[str] = Field(default_factory=list, max_length=5)
    invalidation_criteria: list[str] = Field(min_length=1, max_length=5)
    risk_reward: str


TerminalCard = Annotated[
    KpiStripCard | FundamentalsTableCard | PriceChartCard | ConsensusCard | FinancialStatementsCard
    | MacroContextCard | MarketBreadthCard | RiskProfileCard | TechnicalSnapshotCard | NewsImpactCard | DropScreenCard
    | BasketCard | ProductSummaryCard | TermSheetCard | PayoffDiagramCard | ScenarioStressCard | BacktestCard | PricingGridCard
    | SensitivityCard | ThesisSynthesisCard | MentorCritiqueCard | AgentVisualCard,
    Field(discriminator="type"),
]
CARD_ADAPTER: TypeAdapter[TerminalCard] = TypeAdapter(TerminalCard)

# Rôle de chaque type de carte, tel que Jev le lit pour choisir les cartes utiles.
CARD_PURPOSE = {
    "KpiStripCard": "headline valuation and market metrics of one stock",
    "FundamentalsTableCard": "side-by-side fundamentals table (valuation, growth, margins, leverage)",
    "PriceChartCard": "price history chart",
    "ConsensusCard": "analyst consensus, votes and price targets",
    "FinancialStatementsCard": "multi-year income statement, balance sheet and cash flow",
    "MacroContextCard": "rates, inflation, policy rates, FX and commodities snapshot",
    "MarketBreadthCard": "market breadth by market and sector: median performance, share above the 200-day "
                         "average, median forward P/E and volatility",
    "RiskProfileCard": "volatility, drawdown and beta risk profile",
    "TechnicalSnapshotCard": "technical indicators per stock: trend, moving averages, RSI, MACD, supports and "
                             "resistances",
    "NewsImpactCard": "recent market-moving news linked to the subject",
    "DropScreenCard": "screening results: stocks that fell while their fundamentals hold, with sector comparison",
    "BasketCard": "custom basket of stocks for a structured product (worst-of, autocall): per-stock volatility, "
                  "fundamentals verdict, all-time high and drawdowns, plus basket dispersion, average correlation, "
                  "basket volatility and upcoming earnings",
    "ProductSummaryCard": "plain-language summary of a structured product: what the investor receives, what they can "
                          "lose and how likely, the coupon versus its fair value, and how it behaved in the past",
    "TermSheetCard": "term sheet of a structured product: terms, underlyings, fair coupon, simulated probabilities "
                     "of early recall, coupon and capital loss, observation schedule",
    "PayoffDiagramCard": "payoff of a structured product at maturity versus the final basket performance",
    "ScenarioStressCard": "stress scenarios of a structured product: volatility, correlation, initial shock, rates",
    "BacktestCard": "historical backtest of a structured product launched every week on the basket's real prices: "
                    "recall, loss and return frequencies versus the simulated probabilities",
    "PricingGridCard": "grid of the fair coupon and loss probability of a structured product by barrier and maturity",
    "SensitivityCard": "sensitivity of a structured product's fair coupon to correlation, volatility, dividends and "
                       "each underlying",
    "ThesisSynthesisCard": "AI specialist opinion: market strategist, financial analyst, technical analyst or "
                           "structurer",
    "MentorCritiqueCard": "AI trader mentor critique (legacy saved views only)",
    "AgentVisualCard": "chart or table built by an AI specialist from its visual library",
}


def validate_card(data: dict) -> TerminalCard:
    return CARD_ADAPTER.validate_python(data)


def dump_card(card: TerminalCard) -> dict:
    return CARD_ADAPTER.dump_python(card, mode="json", by_alias=True)


# --- Sélection par Jev ------------------------------------------------------------------

# Profil de l'utilisateur, dans l'état de chaque décision System One : le vocabulaire du métier oriente le routage.
USER_PROFILE = ("Structurer of equity structured products (autocalls, worst-of, reverse convertibles) at a private "
                "bank: picks baskets of underlyings, cares about volatility, correlation, dispersion, drawdowns, "
                "fundamentals and upcoming earnings, and reads markets to pitch products to clients.")

INCLUDE_THRESHOLD = 0.5
PRIORITY_RUBRIC = [
    "Peripheral: not needed to answer the request",
    "Useful context for the answer",
    "Important to the answer",
    "Essential: the answer is incomplete without it",
]
DENSITY_CRITERIA = {
    "compact": "A glance is enough: a few key figures",
    "standard": "Normal reading: the card's full content at regular size",
    "expanded": "The answer hinges on this card: show it wide with all details",
}


# Cartes toujours en tête d'un tour, dans cet ordre : les tableaux de valeurs.
STOCK_TABLE_ORDER = {"DropScreenCard": 0, "BasketCard": 1, "FundamentalsTableCard": 2}

# Détails d'un produit structuré, affichés seulement à la demande (spec product-structurer, « Détails sur demande ») :
# `analyst` est l'avis du Financial Analyst, les autres une carte du produit ou son panier.
DetailKind = Literal["terms", "basket", "stress", "backtest", "grid", "sensitivities", "analyst"]
DETAIL_CARD_TYPES: dict[str, str] = {
    "terms": "TermSheetCard", "basket": "BasketCard", "stress": "ScenarioStressCard", "backtest": "BacktestCard",
    "grid": "PricingGridCard", "sensitivities": "SensitivityCard",
}


def structuring_slot(card: TerminalCard) -> str | None:
    """Place d'une carte dans un tour de structuration : `summary`, `payoff`, `structurer`, un détail, ou None (carte
    jamais affichée dans ce tour)."""
    if card.type == "ProductSummaryCard":
        return "summary"
    if card.type == "PayoffDiagramCard":
        return "payoff"
    if isinstance(card, ThesisSynthesisCard):
        return {"structurer": "structurer", "financial_analyst": "analyst"}.get(card.agent)
    return next((kind for kind, t in DETAIL_CARD_TYPES.items() if t == card.type), None)


# Ordre d'un tour de structuration : le produit en clair, le payoff, l'avis du Structureur, puis les détails demandés.
STRUCTURING_ORDER = ["summary", "payoff", "structurer", "terms", "basket", "stress", "backtest", "grid",
                     "sensitivities", "analyst"]


def structuring_cards(candidates: list[TerminalCard], details: list[str]) -> list[TerminalCard]:
    """Cartes d'un tour de structuration (spec product-structurer, « Sélection des cartes du produit ») : le produit
    en clair, le payoff et l'avis du Structureur, plus les seuls détails demandés. Sans produit simulé, l'avis du
    Structureur (qui en dit la raison) et le panier."""
    allowed = {"summary", "payoff", "structurer", *details}
    if not any(c.type == "ProductSummaryCard" for c in candidates):
        allowed |= {"basket"}
    return [c for c in candidates if structuring_slot(c) in allowed]


# Cartes toujours retenues pour une intention (spec ai-terminal, spec product-structurer). Pour `structuring`, les
# candidates sont déjà filtrées par `structuring_cards` : tout ce qui est proposé est affiché.
ALWAYS_KEPT = {"basket": {"BasketCard"},
               "structuring": {"BasketCard", "ThesisSynthesisCard", *PRODUCT_CARD_TYPES}}


class JevUISelector:
    """Étape 4 du pipeline : Jev évalue en un appel parallèle l'inclusion (Noul), la priorité (Score) et la
    densité (Choice) de chaque carte candidate ; seules les cartes retenues sont affichées, par priorité."""

    def __init__(self, jev: JevDecisionClient, threshold: float = INCLUDE_THRESHOLD):
        self.jev, self.threshold = jev, threshold

    async def select(self, prompt: str, intent: str, candidates: list[TerminalCard]) -> list[TerminalCard]:
        if not candidates:
            return []
        questions = {}
        for c in candidates:
            questions[f"include_{c.id}"] = Noul(
                instructions=f"Should the card '{c.title}' ({CARD_PURPOSE[c.type]}) be displayed to answer "
                             f"the user's request? Prefer a tight set of cards over the whole catalogue.")
            questions[f"priority_{c.id}"] = Score(
                instructions=f"How central is the card '{c.title}' to the answer?", criteria=PRIORITY_RUBRIC)
            questions[f"density_{c.id}"] = Choice(
                instructions=f"How much space should the card '{c.title}' take?", criteria=DENSITY_CRITERIA)
        state = json.dumps({
            "userProfile": USER_PROFILE,
            "request": prompt,
            "intent": intent,
            "candidates": [{"id": c.id, "type": c.type, "title": c.title, "subjects": c.subjects}
                           for c in candidates],
        }, ensure_ascii=False)
        answers = await self.jev.decide(state, questions)
        include = {c.id: answers.nouls.get(f"include_{c.id}", 0.0) for c in candidates}
        # Pour `basket`, la carte du panier est toujours retenue ; pour `structuring`, aussi celles du produit.
        forced = ALWAYS_KEPT.get(intent, set())
        kept = [c for c in candidates if include[c.id] >= self.threshold or c.type in forced]
        if not kept:  # au moins la carte la plus probable
            kept = [max(candidates, key=lambda c: include[c.id])]
        top = len(PRIORITY_RUBRIC) - 1
        out = []
        for c in kept:
            density = answers.choices.get(f"density_{c.id}", "standard")
            out.append(c.model_copy(update={
                "priority": round(min(max(answers.scores.get(f"priority_{c.id}", 0.0) / top, 0.0), 1.0), 3),
                "density": density if density in DENSITY_CRITERIA else "standard",
            }))
        if intent == "structuring":
            return sorted(out, key=lambda c: STRUCTURING_ORDER.index(structuring_slot(c) or "analyst"))
        # Les tableaux de valeurs passent devant tout le reste, quelle que soit leur priorité.
        return sorted(out, key=lambda c: (STOCK_TABLE_ORDER.get(c.type, len(STOCK_TABLE_ORDER)), -c.priority))


# --- Vues sauvegardées ------------------------------------------------------------------

class TerminalViewIn(StrictModel):
    title: str = Field(min_length=1, max_length=80)
    messages: list[TerminalMessage] = Field(default_factory=list, max_length=200)
    cards: list[TerminalCard] = Field(default_factory=list, max_length=60)


class TerminalViewPatch(StrictModel):
    """Renommage et/ou remplacement du contenu ; les champs absents restent inchangés."""
    title: str | None = Field(None, min_length=1, max_length=80)
    messages: list[TerminalMessage] | None = Field(None, max_length=200)
    cards: list[TerminalCard] | None = Field(None, max_length=60)


class TerminalViewSummaryOut(ApiModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class TerminalViewOut(TerminalViewSummaryOut):
    messages: list[TerminalMessage]
    cards: list[TerminalCard]


class TerminalStatusOut(ApiModel):
    anthropic_configured: bool
    jev_configured: bool  # moteur System One prêt : clé Jev présente, ou serveur Laya joignable
    ready: bool
    fast_model: str
    reasoning_model: str
    jev_model: str  # modèle du moteur System One
    system_one: Literal["laya", "jev"] = "jev"
    laya_url: str | None = None
