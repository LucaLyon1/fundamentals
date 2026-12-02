"""Catalogue GenUI « Option A » du Terminal (spec ai-terminal) et sélection des cartes par Jev.

Le catalogue est fermé : une carte est l'un des onze modèles ci-dessous (union discriminée par `type`), validée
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
    "sector", "perf", "sectorMedian", "fromHigh52w", "revenueGrowth", "earningsGrowth", "operatingMargin", "pe",
    "forwardPe", "upsidePct", "consensus",
]
MAX_TABLE_ROWS = 12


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
    period: Literal["6mo", "2y", "5y"]
    series: list[PriceSeries] = Field(min_length=1, max_length=5)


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
    period: Literal["6mo", "2y", "5y"]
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
    rows: list[RiskRow] = Field(min_length=1, max_length=5)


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
    columns: list[TableColumn] = Field(default_factory=lambda: list(DROP_SCREEN_COLUMNS), min_length=1)
    rows: list[DropScreenRowOut] = Field(min_length=1, max_length=MAX_TABLE_ROWS)


# --- Cartes d'opinion -----------------------------------------------------------------

class ThesisSynthesisCard(CardBase):
    type: Literal["ThesisSynthesisCard"] = "ThesisSynthesisCard"
    epistemic_kind: Literal["opinion"] = "opinion"
    agent: Literal["analyst", "economist"]
    headline: str
    stance: Stance
    points: list[str] = Field(min_length=1, max_length=6)
    risks: list[str] = Field(default_factory=list, max_length=5)


class MentorCritiqueCard(CardBase):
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
    | MacroContextCard | RiskProfileCard | NewsImpactCard | DropScreenCard | ThesisSynthesisCard | MentorCritiqueCard,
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
    "RiskProfileCard": "volatility, drawdown and beta risk profile",
    "NewsImpactCard": "recent market-moving news linked to the subject",
    "DropScreenCard": "screening results: stocks that fell while their fundamentals hold, with sector comparison",
    "ThesisSynthesisCard": "AI analyst or economist synthesis and thesis",
    "MentorCritiqueCard": "AI trader mentor critique: biases, invalidation criteria, risk/reward",
}


def validate_card(data: dict) -> TerminalCard:
    return CARD_ADAPTER.validate_python(data)


def dump_card(card: TerminalCard) -> dict:
    return CARD_ADAPTER.dump_python(card, mode="json", by_alias=True)


# --- Sélection par Jev ------------------------------------------------------------------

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
            "request": prompt,
            "intent": intent,
            "candidates": [{"id": c.id, "type": c.type, "title": c.title, "subjects": c.subjects}
                           for c in candidates],
        }, ensure_ascii=False)
        answers = await self.jev.decide(state, questions)
        include = {c.id: answers.nouls.get(f"include_{c.id}", 0.0) for c in candidates}
        kept = [c for c in candidates if include[c.id] >= self.threshold]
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
        return sorted(out, key=lambda c: c.priority, reverse=True)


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
