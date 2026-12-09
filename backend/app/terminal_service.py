"""Pipeline d'un tour du Terminal (spec ai-terminal), émis en événements SSE.

1. Routage Jev (un appel parallèle) : intention, agents, besoins de données, maintien des cartes non épinglées.
   En même temps, le modèle léger lit la demande face au canvas : modifications de cartes existantes (lignes,
   colonnes, tri), besoin d'une nouvelle analyse, screening des baisses. Une demande qui ne fait que modifier
   le canvas s'arrête là : cartes remplacées sur place, sans agent ni nouvelle carte.
2. Élagage des cartes non épinglées hors sujet, extraction des valeurs, récupération à la demande, outils
   (ou, sans valeur citée, screening de l'univers : baisses sans justification visible).
3. Spécialistes en parallèle (modèle de raisonnement) : Market Strategist, Financial Analyst, Technical Analyst.
4. Sélection des cartes par Jev (inclusion, priorité, densité).
5. Assemblage déterministe, validation Pydantic, réponse courte (modèle léger, en flux).
"""
import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel
from typesafe_sdk import Choice, Noul

from app.ai_clients import AIConfigError, JevAnswers, JevDecisionClient, LLMProvider, describe_error
from app.models import (
    ListCriterion, Provenance, ScreenerQuery, ScreenerStock, TerminalCardState, TerminalStreamRequest,
)
from app.refresh import utcnow
from app.terminal_agents import AGENTS, AgentResult, AnalystOutput, Opinion, build_visual, run_agent
from app.terminal_edit import (
    COLUMN_LABELS, CanvasEdit, CardEdit, EditResult, ProductSolve, apply_edit, describe_canvas, edit_reply,
)
from app.basket import MAX_BASKET, MIN_BASKET, BasketParams
from app.product_analytics import (
    Backtest, PricingGrid, Sensitivities, backtest, default_parameter, pricing_grid, sensitivities, solve,
    solve_refusal,
)
from app.structurer import (
    ARCHETYPE_LABELS, BOUNDS, COUPON_ARCHETYPES, FIELD_LABELS, MODE_LABELS, ProductParams, ProductResult,
    explicit_params, maturity_label, payoff_point, resolve_terms, structure, term_changes, term_value,
)
from app.terminal_tools import (
    SECTORS, BasketFacts, DropScreen, DropScreenParams, FinancialStatements, ProductMarket, RiskMetrics, StockFacts,
    TerminalTools, basket_criteria,
)
from app.valuation import DcfResult, dcf, dcf_inputs
from app.visual_grammar import VisualFacts, available_datasets, describe_errors, epistemic_kind, resolve
from app.visual_library import BASKET_CORRELATION, VisualLibrary, VisualTemplate
from app.terminal_ui import (
    MAX_CHART_SERIES, USER_PROFILE, AgentVisualCard, BasketCard, BreadthItem, ConsensusCard, DropScreenCard, DropScreenRowOut, FinancialStatementsCard, FundamentalsRow,
    FundamentalsTableCard, JevUISelector, Kpi, KpiStripCard, MacroContextCard, MacroItem, MarketBreadthCard,
    NewsImpactCard, NewsImpactItem, OpinionSection, PayoffDiagramCard, PriceChartCard, PriceSeries, BacktestCard,
    PricingGridCard, SensitivityCard, BacktestSummary, LossExample, ProductSummaryCard,
    PRODUCT_CARD_TYPES, STRUCTURING_ORDER, DETAIL_CARD_TYPES, DetailKind, structuring_cards, structuring_slot, RiskProfileCard, RiskRow, ScenarioStressCard, StatementLine, TechnicalRow,
    TechnicalSnapshotCard, TermSheetCard, TerminalCard, ThesisSynthesisCard, dump_card, validate_card,
)

log = logging.getLogger(__name__)

PRUNE_THRESHOLD = 0.45  # carte non épinglée retirée sous ce seuil
AGENT_THRESHOLD = 0.55  # agent activé à partir de ce seuil
FETCH_THRESHOLD = 0.5  # récupération à la demande déclenchée à partir de ce seuil
NEW_VISUAL_THRESHOLD = 0.6  # création d'un modèle à la volée à partir de ce seuil
MAX_VISUALS = 1  # visuel par spécialiste et par tour : le mieux classé qui a des données
BASKET_HISTORY = "1y"  # historique récupéré pour le panier d'un screening
PEERS_THRESHOLD = 0.5  # pairs ajoutés au tableau à partir de ce seuil
MAX_PEERS = 3
STOCK_INTENTS = {"stock_analysis", "comparison", "technical_analysis"}
DCF_INTENTS = {"stock_analysis", "comparison"}
MAX_DCF = 3  # valeurs au plus pour lesquelles un DCF est proposé (spec valuation-models)
INTENTS = {
    "stock_analysis": "Analysis of one stock: valuation, fundamentals, consensus, outlook",
    "comparison": "Side-by-side comparison of a few named stocks on given metrics (valuation, growth, margins), "
                  "without building a basket",
    "basket": "Build, analyze or change a basket of stocks, e.g. the underlyings of a structured product: named "
              "stocks or stocks picked by criteria (market, sector, volatility, correlation, fundamentals), without "
              "asking for the product's own terms",
    "structuring": "Design, price or adjust a structured product itself (autocall, Phoenix, Athena, reverse "
                   "convertible, capital-protected note): its coupon, barriers, maturity, observation schedule, "
                   "payoff or probabilities, on named stocks or on a basket picked by criteria",
    "technical_analysis": "Chart reading of one or more stocks: trend, levels, momentum, timing",
    "macro": "Macroeconomic context: rates, inflation, central banks, growth, FX, commodities",
    "news": "What is happening in markets: news flow and its impact",
    "general": "Any other question",
}
# Spécialiste lancé quand le moteur n'en active aucun ; par défaut, le Financial Analyst.
FALLBACK_AGENT = {"macro": "market_strategist", "news": "market_strategist", "technical_analysis": "technical_analyst"}
PERIOD_DAYS = {"6mo": 183, "1y": 366, "2y": 731, "5y": 1827}
# Lecture de la demande : trois appels parallèles au modèle léger, un par schéma. Un seul schéma pour tout dépasse la
# grammaire que l'API accepte pour une sortie structurée stricte (« compiled grammar is too large »).
READING_HEADER = ("You read the user's latest request to a stock-analysis terminal, with the recent conversation and "
                  "the cards shown on its canvas (CANVAS). Fill these fields.\n")
CANVAS_READING_PROMPT = READING_HEADER + (
    "edits: when the request asks to change cards already on the canvas, one entry per card, card_id taken from "
    "CANVAS: remove_rows or keep_rows (row keys from CANVAS), add_rows (tickers or company names to add to a "
    "table of stocks), add_columns or remove_columns (ids from COLUMNS), sort_by (an id from COLUMNS) with "
    "sort_descending, or remove_card. To replace a stock in a table or a basket (BasketCard), put it in remove_rows "
    "and its replacement in add_rows. 'The table' means the only table of stocks on the canvas. Empty when the "
    "request does not change existing cards. The terms of a structured product shown (a card with `product` in "
    "CANVAS) are read separately: a request that only changes those terms, or asks which value of a term reaches "
    "a target coupon on it, gives no entry here.\n"
    "needs_new_analysis: false when the request only changes cards already on the canvas, including the terms of a "
    "structured product shown or a question on which value of its terms reaches a target coupon; true when it asks "
    "for new information, a new analysis, another question or a screen. A request that only asks to see detailed "
    "views of the structured product shown (term sheet, basket, stress test, backtest, grid, sensitivities) needs "
    "no new analysis."
)
SCREEN_READING_PROMPT = READING_HEADER + (
    "wants_screen: true when the request asks to find "
    "stocks across the market whose price fell although their fundamentals or the economy do not justify it: "
    "oversold or mispriced quality stocks, rebound candidates, a basket of fallen stocks. wants_screen is false "
    "for a question about the macro context, the news, a named company or anything else. When true, fill params. "
    "period: '1m' if the user speaks of the last month or the last few weeks, otherwise '3m'. minDrop: the "
    "minimum price fall in percent, as a positive number, if the user states one, otherwise 10. markets: only if "
    "the user restricts the geography, a subset of 'us' (United States), 'europe' (Europe, UK) and 'asia' "
    "(Japan); otherwise empty. sectors: only if the user restricts the sectors, names taken exactly from this "
    "list: " + ", ".join(SECTORS) + "; otherwise empty. count: the number of stocks the user wants, from 1 to 10, "
    "if stated ('5 valeurs', 'top 3'), otherwise 5.\n"
    "basket_params: only when the request asks to build, propose or show a new basket of stocks (for instance the "
    "underlyings of a new structured product), not a screen of fallen stocks nor a change to cards already shown. "
    "count: the number of stocks wanted, from "
    "2 to 10, otherwise 4. markets and sectors: as for params. vol30Min and vol30Max: bounds on the 30-day "
    "volatility in percent, only if stated. solidFundamentals: true if the user asks for solid fundamentals. "
    "correlation: 'low' for weakly correlated or diversified stocks, 'high' for highly correlated stocks, otherwise "
    "'any'. include: every stock the user names for the basket, in the order cited, as its Yahoo Finance ticker "
    "when you know it (MC.PA for LVMH, SAP.DE for SAP), otherwise as written. exclude: the stocks the user rules "
    "out, written the same way."
)
PRODUCT_TERMS = (
    "archetype: autocall_phoenix (autocall, "
    "Phoenix), athena, barrier_reverse_convertible (reverse convertible, BRC) or capital_protected_note "
    "(capital-protected or participation note). basketMode: single for a product on one stock; worst_of, best_of or "
    "equally_weighted if stated. Then only the terms the user states, otherwise null: maturityMonths, "
    "observationFrequency (monthly, quarterly, semi_annual, annual), autocallBarrierPct, autocallStepDownPct "
    "(decrease of the autocall barrier at each observation), couponBarrierPct, memoryCoupon, protectionBarrierPct, "
    "barrierObservation (european: at maturity only; american: continuous or daily), couponRateAnnualPct, "
    "capitalProtectionFloorPct. Barriers in percent of the initial level (60 for 60 %)."
)
PRODUCT_READING_PROMPT = READING_HEADER + (
    "product_edit: when the request changes the terms of a structured product already shown on the canvas (a card "
    "with `product` in CANVAS) or asks which value of a term reaches a target coupon on it ('quelle barrière me "
    "donne 8 % ?'), without asking for another product on other stocks: card_id of that card from CANVAS, then "
    "`product` with only the changed terms (same names as product_params), and/or `product_solve` (see below). "
    "Otherwise null.\n"
    "product_params: only when the request asks to design or price a new structured product (not only to judge a "
    "basket, nor to change the product shown). " + PRODUCT_TERMS + "\n"
    "product_solve: only for a new product, when the user asks which value of a term reaches a target coupon (or, "
    "for a capital-protected note, a target participation): 'la maturité la plus courte qui paie 9 %'. In "
    "product_edit and here: target_pct, the target in percent per year; parameter: protection_barrier_pct, "
    "coupon_barrier_pct, maturity_months or capital_protection_floor_pct, only if the user names it, otherwise null; "
    "'la barrière' alone is the protection barrier (protection_barrier_pct), coupon_barrier_pct only when the user "
    "says coupon barrier ('barrière de coupon').\n"
    "details: the detailed views of a structured product the request explicitly asks to see, for a new product or "
    "for the product shown: terms (term sheet, observation schedule), basket (the basket of underlyings, its "
    "correlations), stress (stress test, scenarios), backtest (historical backtest), grid (grid of coupons by "
    "barrier and maturity), sensitivities, analyst (the financial analyst's opinion on the stocks). Empty unless "
    "the user names them ('montre le stress test', '… avec le backtest')."
)


Event = dict[str, Any]


class CanvasReading(BaseModel):
    """Lecture de la demande, partie canvas : modifications des cartes affichées, besoin d'une nouvelle analyse."""
    edits: list[CardEdit] = []
    needs_new_analysis: bool = True


class ScreenReading(BaseModel):
    """Lecture de la demande, partie screening et panier."""
    wants_screen: bool = False
    params: DropScreenParams = DropScreenParams()
    basket_params: BasketParams = BasketParams()


class ProductEdit(BaseModel):
    """Termes changés d'un produit affiché, ou résolution sur ce produit."""
    card_id: str
    product: ProductParams | None = None
    product_solve: ProductSolve | None = None


class ProductReading(BaseModel):
    """Lecture de la demande, partie produit structuré : produit affiché à ajuster, ou nouveau produit, et détails
    demandés (spec product-structurer, « Détails sur demande »)."""
    product_edit: ProductEdit | None = None
    product_params: ProductParams = ProductParams()
    product_solve: ProductSolve | None = None
    details: list[DetailKind] = []


class RequestReading(BaseModel):
    """Lecture de la demande face au canvas, fusion des trois parties : modifications de cartes existantes, besoin
    d'une nouvelle analyse, screening des baisses, panier et produit structuré."""
    edits: list[CanvasEdit] = []
    needs_new_analysis: bool = True
    wants_screen: bool = False
    params: DropScreenParams = DropScreenParams()
    basket_params: BasketParams = BasketParams()
    product_params: ProductParams = ProductParams()
    product_solve: ProductSolve | None = None
    details: list[DetailKind] = []


class TickerExtraction(BaseModel):
    """Extraction par le modèle léger des sociétés citées sans leur ticker exact."""
    tickers: list[str]
    companies: list[str]


def sse(event: Event) -> str:
    """Encodage `text/event-stream` : le type d'événement et sa charge JSON."""
    data = {k: v for k, v in event.items() if k != "type"}
    return f"event: {event['type']}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def slug(*parts: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", "-".join(parts).lower()).strip("-")[:64]


def merge_provenance(items: list[Provenance], sources: list[str] | None = None) -> Provenance:
    """Provenance d'une carte qui agrège plusieurs faits : sources réunies, date la plus ancienne, périmée si l'une l'est."""
    dates = [p.as_of for p in items if p.as_of is not None]
    merged = sorted({s for p in items for s in p.sources} | set(sources or []))
    return Provenance(sources=merged, as_of=min(dates, default=None), stale=any(p.stale for p in items))


def basket_card(built: BasketFacts) -> BasketCard:
    """Carte d'un panier construit ; son identifiant est celui du panier (gardé quand le panier est modifié)."""
    n = len(built.analysis.rows)
    return BasketCard(
        id=built.basket_id, basket_id=built.basket_id, subjects=[r.ticker for r in built.analysis.rows],
        provenance=built.provenance,
        title=f"Panier de {n} valeurs" if built.mode == "named" else f"Panier proposé ({n} valeurs)",
        mode=built.mode, criteria=built.criteria, aggregates=built.analysis.aggregates, rows=built.analysis.rows,
        missing_history=built.missing_history)


def basket_visual_facts(built: BasketFacts, stocks: list[dict]) -> tuple[list[dict], dict]:
    """Jeux `basket` (indicateurs du Screener et métriques du panier, dans l'ordre du panier) et `correlation`."""
    by_ticker = {r["ticker"]: r for r in stocks}
    rows = [{**by_ticker.get(r.ticker, {"ticker": r.ticker, "name": r.name}),
             "vol30": r.vol30, "vol90": r.vol90, "vol252": r.vol252,
             "fromAllTimeHigh": r.position.from_all_time_high,
             "maxDrawdown1y": r.position.max_drawdown_1y, "maxDrawdown5y": r.position.max_drawdown_5y,
             "range52w": r.position.range52w} for r in built.analysis.rows]
    return rows, built.analysis.correlation.model_dump(mode="json", by_alias=True)


@dataclass
class ProductFacts:
    """Produit structuré simulé (spec product-structurer) : identifiants, résultat, données de marché, notes."""
    product_id: str
    basket_id: str | None  # panier affiché dont le produit suit les modifications ; nul pour une valeur seule
    result: ProductResult
    market: ProductMarket
    notes: list[str]
    # Analyses (spec product-analytics) : le backtest manque si l'historique est trop court (motif dans la note).
    grid: PricingGrid | None = None
    sensitivities: Sensitivities | None = None
    backtest: Backtest | None = None
    backtest_note: str | None = None


# Maturités dont les analyses lisent le taux sans risque (grille, solveur), en mois.
ANALYSIS_MONTHS = list(range(int(BOUNDS["maturity_months"][0]), int(BOUNDS["maturity_months"][1]) + 1))


def _pct_text(value: float) -> str:
    return f"{value:.1f} %".replace(".", ",")


def product_id_of(basket_id: str) -> str:
    """Identifiant d'un produit : celui de son panier, gardé quand le panier ou les paramètres changent."""
    return ("product-" + basket_id.removeprefix("basket-"))[:56].rstrip("-")


def product_title(p: ProductFacts) -> str:
    terms = p.result.terms
    tickers = [u.ticker for u in p.market.underlyings]
    scope = f"sur {tickers[0]}" if terms.basket_mode == "single" else MODE_LABELS[terms.basket_mode]
    return f"{ARCHETYPE_LABELS[terms.archetype]} {scope} · {maturity_label(terms.maturity_months)}"


def merge_reading(canvas: CanvasReading, screen: ScreenReading, product: ProductReading) -> RequestReading:
    """Les trois parties de la lecture en une seule. Un produit affiché à ajuster devient une modification de sa carte
    (fusionnée avec celle de la partie canvas sur la même carte) ; s'il est la seule modification, aucune nouvelle
    analyse n'est demandée."""
    edits = [CanvasEdit(**e.model_dump()) for e in canvas.edits]
    needs_new_analysis = canvas.needs_new_analysis
    target = product.product_edit
    if target is not None and (target.product is not None or target.product_solve is not None):
        update = {"product": target.product, "product_solve": target.product_solve}
        same = next((i for i, e in enumerate(edits) if e.card_id == target.card_id), None)
        if same is None:
            if not edits:
                needs_new_analysis = False
            edits.append(CanvasEdit(card_id=target.card_id, **update))
        else:
            edits[same] = edits[same].model_copy(update=update)
    return RequestReading(edits=edits, needs_new_analysis=needs_new_analysis, wants_screen=screen.wants_screen,
                          params=screen.params, basket_params=screen.basket_params,
                          product_params=product.product_params, product_solve=product.product_solve,
                          details=product.details)


LOSS_EXAMPLE_GAP = 10  # exemple de perte : points de performance sous la barrière de protection
# Détails d'un produit, nommés dans la réponse d'un tour de modification.
DETAIL_LABELS: dict[str, str] = {"terms": "term sheet", "basket": "panier", "stress": "stress test",
                                 "backtest": "backtest", "grid": "grille des coupons", "sensitivities": "sensibilités"}


def loss_example(p: ProductFacts) -> LossExample | None:
    """Mauvais cas de la carte « Le produit en clair » : 10 points sous la protection (borné à −80 %), remboursement
    lu sur le payoff au coupon de référence ; barrière touchée pour une barrière américaine. Nul pour la note."""
    terms, stats = p.result.terms, p.result.stats
    if terms.archetype == "capital_protected_note" or terms.protection_barrier_pct is None:
        return None
    performance = max(terms.protection_barrier_pct - 100 - LOSS_EXAMPLE_GAP, -80)
    point = payoff_point(terms, stats.reference_coupon_pct or 0.0, None, performance)
    american = terms.barrier_observation == "american"
    return LossExample(performance=performance, redemption=point.redemption_touched if american else point.redemption,
                       american=american)


def backtest_summary(b: Backtest | None) -> BacktestSummary | None:
    if b is None:
        return None
    return BacktestSummary(launches=b.launches, first_launch=b.first_launch, last_launch=b.last_launch,
                           loss_frequency=b.loss_frequency, early_recall_frequency=b.early_recall_frequency)


def product_cards(p: ProductFacts) -> list[TerminalCard]:
    """Les cartes d'un produit : « Le produit en clair », term sheet, payoff à maturité, scénarios de stress, puis ses
    analyses (backtest si l'historique suffit, grille, sensibilités)."""
    terms, stats = p.result.terms, p.result.stats
    note = terms.archetype == "capital_protected_note"
    reference = None if note else stats.reference_coupon_pct
    participation = stats.fair_participation_pct if note else None
    common = dict(product_id=p.product_id, basket_id=p.basket_id, params=terms, provenance=p.market.provenance,
                  subjects=[u.ticker for u in p.market.underlyings])
    cards: list[TerminalCard] = [
        ProductSummaryCard(id=f"{p.product_id}-summary", title="Le produit en clair", underlyings=p.market.underlyings,
                           stats=stats.model_copy(update={"observations": []}), loss_example=loss_example(p),
                           backtest=backtest_summary(p.backtest), backtest_note=p.backtest_note, **common),
        TermSheetCard(id=f"{p.product_id}-terms", title=product_title(p), underlyings=p.market.underlyings,
                      rate=p.market.rate, stats=stats, notes=p.notes, **common),
        PayoffDiagramCard(id=f"{p.product_id}-payoff", title="Remboursement à maturité",
                          reference_coupon_pct=reference, participation_pct=participation, points=p.result.payoff,
                          **common),
        ScenarioStressCard(id=f"{p.product_id}-stress", title="Scénarios de stress", reference_coupon_pct=reference,
                           participation_pct=participation, rows=p.result.stress, **common),
    ]
    if p.backtest is not None:
        cards.append(BacktestCard(id=f"{p.product_id}-backtest", title="Backtest historique", backtest=p.backtest,
                                  **common))
    if p.grid is not None:
        title = "Participation au pair par plancher et maturité" if note else "Coupon au pair par barrière et maturité"
        cards.append(PricingGridCard(id=f"{p.product_id}-grid", title=title, grid=p.grid, **common))
    if p.sensitivities is not None:
        title = "Sensibilités de la participation au pair" if note else "Sensibilités du coupon au pair"
        cards.append(SensitivityCard(id=f"{p.product_id}-sensitivity", title=title, sensitivities=p.sensitivities,
                                     **common))
    return cards


def product_agent_facts(p: ProductFacts) -> dict:
    """Le produit tel que le Structureur le lit : paramètres, défauts, données de marché, indicateurs, stress."""
    r = p.result

    def js(model, **kw):
        return model.model_dump(mode="json", by_alias=True, exclude_none=True, **kw)
    return {"terms": js(r.terms, exclude={"defaults"}), "defaults": r.terms.defaults,
            "underlyings": [js(u) for u in p.market.underlyings], "rate": js(p.market.rate),
            "stats": js(r.stats, exclude={"observations"}), "stress": [js(x) for x in r.stress], "notes": p.notes,
            "backtest": js(p.backtest, exclude={"points"}) if p.backtest else {"unavailable": p.backtest_note},
            "grid": js(p.grid) if p.grid else None,
            "sensitivities": js(p.sensitivities) if p.sensitivities else None}


class TerminalService:
    def __init__(self, tools: TerminalTools, jev: JevDecisionClient, llm: LLMProvider,
                 clock: Callable[[], datetime] = utcnow, library: VisualLibrary | None = None):
        self.tools, self.jev, self.llm, self.clock = tools, jev, llm, clock
        self.selector = JevUISelector(jev)
        self.library = library or VisualLibrary(tools.cache, clock)

    async def run_turn(self, req: TerminalStreamRequest) -> AsyncIterator[Event]:
        try:
            async for event in self._turn(req):
                yield event
        except Exception as exc:  # noqa: BLE001 — l'utilisateur reçoit un message lisible, le détail va au journal
            if not isinstance(exc, AIConfigError):
                log.exception("Tour du Terminal interrompu")
            yield {"type": "error", "message": describe_error(exc),
                   **({"variable": exc.variable} if isinstance(exc, AIConfigError) else {})}

    async def _turn(self, req: TerminalStreamRequest) -> AsyncIterator[Event]:
        if not self.llm.configured:
            raise AIConfigError("ANTHROPIC_API_KEY")
        if not self.jev.configured:
            raise AIConfigError("TYPESAFE_API_KEY")
        history = [m.model_dump() for m in req.history]

        # 1. Routage Jev
        yield {"type": "routing", "stage": "started"}
        routing = self.jev.decide(self._routing_state(req), self._routing_questions(req))
        # Pendant le routage, le modèle léger lit la demande face au canvas (inutile : canvas vide et valeur citée).
        named = self._named_tickers(req)
        skip_reading = len(named) == 1 and not req.cards
        if skip_reading:
            answers, reading = await routing, None
        else:
            answers, reading = await asyncio.gather(routing, self._read_request(req))
        if reading is not None:
            reading = self._details_on_shown_product(req, self._solve_on_shown_product(req, reading, named), named)
        edits: list[EditResult] = []
        if reading and reading.edits:
            # Valeurs ajoutées à un panier : historiques complets récupérés avant le recalcul (spec basket-analytics).
            plan = await asyncio.to_thread(self._edit_fetch_plan, req, reading.edits)
            async for event in self._fetch_events(plan):
                yield event
            edits = await asyncio.to_thread(self._apply_edits, req, reading.edits)
        edited = {e.card_id for e in edits}

        if edits and not reading.needs_new_analysis:
            # Modification seule : cartes remplacées sur place, sans agent ni nouvelle carte.
            yield {"type": "routing", "stage": "decided", "intent": "canvas_edit", "agents": [], "tickers": [],
                   "fetch": False}
            for event in self._edit_events(edits):
                yield event
            yield {"type": "message_delta", "text": edit_reply(edits)}
            yield {"type": "done", "intent": "canvas_edit", "agents": [],
                   "cardIds": [e.card_id for e in edits if e.card is not None and e.changes]}
            return

        intent = answers.choices.get("intent", "general")
        agents = self._active_agents(answers, intent)
        screening = reading is not None and reading.wants_screen and not named
        if screening:
            intent = "drop_screen"
            agents = agents if "financial_analyst" in agents else ["financial_analyst", *agents]
            tickers: list[str] = []
        structuring = intent == "structuring" and not screening
        basket_turn = intent in ("basket", "structuring") and not screening
        basket_notes: list[str] = []
        single: str | None = None
        product_params = ProductParams()
        if basket_turn:  # panier construit (spec basket-analytics) : composé avant les spécialistes
            if skip_reading:
                reading = await self._read_request(req)
            agents = agents if "financial_analyst" in agents else ["financial_analyst", *agents]
            params, tickers, basket_notes = self._basket_request(req, reading)
            if structuring:  # produit structuré (spec product-structurer) : le Structureur, sur ce panier
                agents = ["structurer", *agents]
                product_params = reading.product_params if reading else ProductParams()
                single = self._single_underlying(params, tickers, product_params)
        elif not screening:
            tickers = await self._tickers(req, intent)
        needs_financials = answers.nouls.get("needs_financial_statements", 0.0) >= FETCH_THRESHOLD
        long_history = "2y" if answers.nouls.get("needs_long_history", 0.0) >= FETCH_THRESHOLD else None
        if basket_turn:  # l'historique complet du panier couvre graphique et indicateurs techniques
            long_history = None
        elif "technical_analyst" in agents:  # les indicateurs techniques portent sur 2 ans de clôtures
            long_history = long_history or "2y"
        wants_peers = answers.nouls.get("wants_peers", 0.0) >= PEERS_THRESHOLD
        # DCF possible : le Financial Analyst reçoit les entrées, donc les états financiers sont récupérés.
        dcf_scope = "financial_analyst" in agents and intent in DCF_INTENTS and 1 <= len(tickers) <= MAX_DCF
        needs_financials = needs_financials or dcf_scope
        yield {"type": "routing", "stage": "decided", "intent": intent, "agents": agents, "tickers": tickers,
               "fetch": basket_turn or bool(tickers) and (needs_financials or long_history is not None)}

        # 2. Élagage des cartes non épinglées hors sujet, puis données
        for card in req.cards:
            if (not card.pinned and card.id not in edited
                    and answers.nouls.get(f"keep_card_{card.id}", 1.0) < PRUNE_THRESHOLD):
                yield {"type": "card_pruned", "cardId": card.id}
        for event in self._edit_events(edits):
            yield event

        basket: BasketFacts | None = None
        underlying: BasketFacts | None = None  # produit sur une valeur seule : son analyse, sans carte « Panier »
        if single is not None:
            plan = await asyncio.to_thread(self.tools.basket_fetch_plan, [single])
            async for event in self._fetch_events(plan):
                yield event
            underlying = await asyncio.to_thread(self.tools.build_basket, [single], slug("basket", single))
            tickers = [single]
        elif basket_turn:
            if len(tickers) >= MIN_BASKET:
                plan = await asyncio.to_thread(self.tools.basket_fetch_plan, tickers)
                async for event in self._fetch_events(plan):
                    yield event
                basket = await asyncio.to_thread(self.tools.build_basket, tickers, slug("basket", *tickers))
            else:
                yield {"type": "data_fetching", "key": "basket", "label": "Composition du panier", "status": "started"}
                candidates = await asyncio.to_thread(self.tools.basket_candidates, params)
                plan = await asyncio.to_thread(self.tools.basket_fetch_plan, params.include + candidates)
                async for event in self._fetch_events(plan):
                    yield event
                basket = await asyncio.to_thread(self.tools.propose_basket, params, candidates, "basket")
                yield {"type": "data_fetching", "key": "basket", "label": "Composition du panier", "status": "done"}
            if basket is not None and len(basket.analysis.rows) < MIN_BASKET:
                basket = None
            basket_notes += self._basket_notes(params, basket, named=len(tickers) >= MIN_BASKET)
            tickers = [r.ticker for r in basket.analysis.rows] if basket else []
            if basket is not None:
                basket = basket.model_copy(update={"basket_id": slug("basket", *tickers)})
        product: ProductFacts | str | None = None
        if structuring and (basket or underlying) is not None:
            yield {"type": "data_fetching", "key": "product", "label": "Simulation du produit", "status": "started"}
            built = basket or underlying
            if reading is not None and reading.product_solve is not None:
                solved, message = await asyncio.to_thread(self._solved_params, built, product_params,
                                                          reading.product_solve)
                product_params = solved or product_params
                basket_notes.append(f"Résolution : {message}.")
            product = await asyncio.to_thread(self._product, built, product_params,
                                              basket.basket_id if basket else None, product_id_of(built.basket_id))
            yield {"type": "data_fetching", "key": "product", "label": "Simulation du produit",
                   "status": "failed" if isinstance(product, str) else "done"}
            if isinstance(product, str):
                basket_notes.append(f"Produit non simulé : {product}.")
            elif product.backtest_note:
                basket_notes.append(f"Backtest absent : {product.backtest_note}.")

        plan = await asyncio.to_thread(self.tools.fetch_plan, tickers, needs_financials, long_history)
        for task in plan:
            yield {"type": "data_fetching", "key": task.key, "label": task.label, "status": "started"}
            ok = await asyncio.to_thread(self.tools.run_fetch, task)
            yield {"type": "data_fetching", "key": task.key, "label": task.label, "status": "done" if ok else "failed"}
        screen = None
        if screening:
            yield {"type": "data_fetching", "key": "screen", "label": "Screening de l'univers", "status": "started"}
            screen = await asyncio.to_thread(self.tools.screen_drops, reading.params)
            yield {"type": "data_fetching", "key": "screen", "label": "Screening de l'univers", "status": "done"}
        facts = await asyncio.to_thread(self._facts, tickers, agents, intent, screen, wants_peers, dcf_scope)
        if basket is not None:
            await asyncio.to_thread(self._built_basket_facts, facts, basket, agents)
        if isinstance(product, ProductFacts):
            facts["product"] = product
            facts["agents"]["product"] = product_agent_facts(product)
        elif isinstance(product, str):
            facts["agents"]["product"] = {"error": product}

        # 3. Agents : en parallèle ; en screening, le Financial Analyst d'abord, puis l'historique d'un an de son
        # panier, et les autres commentent ce panier.
        results: list[AgentResult] = []
        waves = [["financial_analyst"], [n for n in agents if n != "financial_analyst"]] \
            if screen is not None and "financial_analyst" in agents else [agents]
        for i, wave in enumerate(waves):
            if i == 1:
                basket = self._basket(results, [r.ticker for r in screen.rows])[:screen.count] \
                    or [r.ticker for r in screen.rows[:screen.count]]
                facts["agents"]["basket"] = [row for row in (facts["agents"]["screen"] or {}).get("rows", [])
                                             if row.get("ticker") in basket]
                plan = await asyncio.to_thread(self.tools.fetch_plan, basket, False, BASKET_HISTORY)
                for task in (t for t in plan if t.kind == "history_long"):
                    yield {"type": "data_fetching", "key": task.key, "label": task.label, "status": "started"}
                    ok = await asyncio.to_thread(self.tools.run_fetch, task)
                    yield {"type": "data_fetching", "key": task.key, "label": task.label,
                           "status": "done" if ok else "failed"}
                await asyncio.to_thread(self._basket_history, facts, basket, agents)
            if not wave:
                continue
            for name in wave:
                yield {"type": "agent_started", "agent": name, "label": AGENTS[name].label}
            tasks = [asyncio.create_task(run_agent(AGENTS[n], self.llm, req.prompt, history, facts["agents"], agents))
                     for n in wave]
            for done in asyncio.as_completed(tasks):
                result = await done
                results.append(result)
                yield {"type": "agent_completed", "agent": result.name, "label": AGENTS[result.name].label,
                       "ok": result.error is None, "error": result.error, "seconds": round(result.seconds, 2)}

        # DCF calculé en Python sur les hypothèses du Financial Analyst (spec valuation-models)
        facts["dcf"], facts["dcf_refusals"] = self._dcf(facts["dcf_inputs"], results)

        # 4. Sélection GenUI par Jev, et choix des visuels par chaque spécialiste (spec agent-visuals), en parallèle
        candidates = self._candidates(facts, results)
        details = reading.details if structuring and reading is not None else []
        if structuring:  # trois cartes, plus les détails demandés (spec product-structurer)
            candidates = sorted(structuring_cards(candidates, details),
                                key=lambda c: STRUCTURING_ORDER.index(structuring_slot(c)))
        yield {"type": "ui_selecting", "candidates": len(candidates)}
        visual_facts = await asyncio.to_thread(self._visual_facts, facts, results)
        # Les visuels des spécialistes n'entrent dans un tour de structuration qu'avec l'avis de l'analyste demandé.
        done = [r for r in results if r.output is not None and AGENTS[r.name].visuals
                and (not structuring or "analyst" in details)]
        selection, *choices = await asyncio.gather(
            self.selector.select(req.prompt, intent, candidates),
            *(self._visual_choice(req.prompt, r, visual_facts) for r in done), return_exceptions=True)
        if isinstance(selection, BaseException):  # les faits sont prêts : on les montre dans l'ordre par défaut
            log.warning("Sélection Jev indisponible, cartes par défaut : %r", selection)
            selection = candidates
        cards = list(selection)
        # Le tableau du screening est la réponse : réduit, il perdrait la moitié de ses colonnes.
        cards = [c.model_copy(update={"density": "expanded"}) if isinstance(c, (DropScreenCard, BasketCard)) else c
                 for c in cards]
        subjects = tickers
        if screen is not None and not tickers:  # screening : le panier retenu, ou les premières candidates
            screened = [r.ticker for r in screen.rows]
            subjects = (self._basket(results, screened) or screened)[:screen.count]
        visuals, build = self._visual_cards(done, choices, visual_facts, subjects or ["macro"])
        cards += visuals
        build_id = slug("visual", build[0].name, "new") if build else None
        if build:
            yield {"type": "visual_building", "buildId": build_id, "agent": build[0].name,
                   "label": AGENTS[build[0].name].label}
        # 5. Validation stricte (depuis le JSON : une copie modifiée n'échappe pas au schéma) et envoi
        for card in cards:
            yield {"type": "card_ready", "card": dump_card(validate_card(dump_card(card)))}

        notes = basket_notes + list(facts["dcf_notes"]) + list(facts["dcf_refusals"])
        if build:
            built = await self._build_visual(req.prompt, build[0], build[1], visual_facts, build_id,
                                             subjects or ["macro"])
            if isinstance(built, AgentVisualCard):
                cards.append(built)
                yield {"type": "card_ready", "card": dump_card(validate_card(dump_card(built)))}
            else:
                notes.append(f"Le {AGENTS[build[0].name].label} n'a pas pu construire le visuel demandé : {built}")
                yield {"type": "visual_failed", "buildId": build_id, "agent": build[0].name, "message": built}
        if screen is not None and screen.match_count < screen.count:
            notes.append(f"{screen.count} valeurs demandées, mais les critères n'en retiennent que "
                         f"{screen.match_count} : il n'y en a pas davantage.")
        async for event in self._reply(req, intent, results, cards, notes):
            yield event
        yield {"type": "done", "intent": intent, "agents": agents, "cardIds": [c.id for c in cards]}

    # --- Routage -------------------------------------------------------------------------

    @staticmethod
    def _routing_state(req: TerminalStreamRequest) -> str:
        return json.dumps({
            "userProfile": USER_PROFILE,
            "request": req.prompt,
            "recentConversation": [m.model_dump() for m in req.history[-6:]],
            "context": req.context.model_dump() if req.context else None,
            "canvas": [{"id": c.id, "type": c.type, "title": c.title, "subjects": c.subjects, "pinned": c.pinned}
                       for c in req.cards],
        }, ensure_ascii=False)

    @staticmethod
    def _routing_questions(req: TerminalStreamRequest) -> dict:
        questions: dict = {
            "intent": Choice(instructions="What is the main intent of the user's latest request?", criteria=INTENTS),
            "needs_financial_statements": Noul(
                instructions="Does the request need multi-year financial statements (revenue, margins, balance "
                             "sheet, debt or cash flow over several years)?"),
            "needs_long_history": Noul(
                instructions="Does the request need price history longer than six months (two years or more)?"),
            "wants_peers": Noul(
                instructions="Does the request explicitly ask to compare the stocks with their peers or their sector?"),
        }
        for name, spec in AGENTS.items():
            if spec.intent is None:  # le Structureur suit l'intention `structuring`, pas un profil
                questions[f"needs_{name}"] = Noul(instructions=spec.profile)
        for card in req.cards:
            if not card.pinned:
                # Panier : un suivi (« et la vol 90 j ? ») ne doit pas l'élaguer tant qu'on parle de ce panier.
                basket = card.type == "BasketCard" or bool((card.content or {}).get("basketId"))
                about = (f"the basket {', '.join(card.subjects)}. It stays relevant as long as the conversation is "
                         f"about this basket, its stocks, its risks or changes to it" if basket
                         else ', '.join(card.subjects) or 'n/a')
                questions[f"keep_card_{card.id}"] = Noul(
                    instructions=f"The canvas shows the card '{card.title}' about {about}. "
                                 f"Is it still relevant to the user's latest request?")
        return questions

    def _active_agents(self, answers: JevAnswers, intent: str) -> list[str]:
        active = [n for n, spec in AGENTS.items()
                  if spec.intent is None and answers.nouls.get(f"needs_{n}", 0.0) >= AGENT_THRESHOLD]
        if active:
            return active
        return [FALLBACK_AGENT.get(intent, "financial_analyst")]

    @staticmethod
    def _shown_product(req: TerminalStreamRequest, reading: RequestReading,
                       named: list[str]) -> list[TerminalCardState]:
        """Cartes du seul produit affiché, quand la demande n'en vise pas un autre (ni valeur citée, ni panier, ni
        autre mécanisme), la carte « Le produit en clair » en tête ; sinon aucune. Le modèle léger ne décide donc
        pas seul du produit visé."""
        if named or reading.basket_params.include:
            return []
        shown = [c for c in req.cards if c.type in PRODUCT_CARD_TYPES and c.content is not None]
        if len({c.content.get("productId") for c in shown}) != 1:
            return []
        archetype = reading.product_params.archetype
        if archetype is not None and archetype != (shown[0].content.get("params") or {}).get("archetype"):
            return []
        return sorted(shown, key=lambda c: c.type != "ProductSummaryCard")

    @classmethod
    def _solve_on_shown_product(cls, req: TerminalStreamRequest, reading: RequestReading,
                                named: list[str]) -> RequestReading:
        """Résolution lue comme une nouvelle demande alors qu'un seul produit est affiché : elle porte sur ce produit,
        sans nouvelle analyse (spec product-analytics, « Produit affiché »)."""
        solve = reading.product_solve
        shown = cls._shown_product(req, reading, named) if solve is not None else []
        if not shown:
            return reading
        changes = reading.product_params.model_copy(update={"archetype": None})
        edit = CanvasEdit(card_id=shown[0].id, product_solve=solve,
                          product=changes if changes.model_dump(exclude_none=True) else None)
        others = [e for e in reading.edits if e.card_id != shown[0].id]
        return reading.model_copy(update={"edits": [*others, edit], "product_solve": None,
                                          "needs_new_analysis": False})

    @classmethod
    def _details_on_shown_product(cls, req: TerminalStreamRequest, reading: RequestReading,
                                  named: list[str]) -> RequestReading:
        """Détails demandés sans nouveau produit, alors qu'un seul produit est affiché : cartes à ajouter à ce
        produit, sans nouvelle analyse (spec product-structurer, « Détails sur demande »), jointes à sa modification
        s'il y en a une. Les termes d'un nouveau produit, ou l'avis du Financial Analyst, qui demande un spécialiste,
        en font une nouvelle demande."""
        if not reading.details or "analyst" in reading.details:
            return reading
        shown = cls._shown_product(req, reading, named)
        if not shown:
            return reading
        ids = {c.id for c in shown}
        target = next((e for e in reading.edits if e.card_id in ids), None)
        if target is None and reading.product_params.model_copy(update={"archetype": None}).model_dump(
                exclude_none=True):
            return reading
        edit = (target or CanvasEdit(card_id=shown[0].id)).model_copy(update={"show_details": reading.details})
        others = [e for e in reading.edits if e is not target]
        return reading.model_copy(update={"edits": [*others, edit], "details": [], "needs_new_analysis": False})

    def _named_tickers(self, req: TerminalStreamRequest) -> list[str]:
        """Valeurs citées en toutes lettres dans la demande ou apportées par une passerelle."""
        return self.tools.resolve_tickers((req.context.tickers if req.context else []) + self.tools.match_text(req.prompt))

    def _canvas(self, req: TerminalStreamRequest) -> list[TerminalCard]:
        """Cartes du canvas envoyées en entier et conformes au catalogue : les seules modifiables."""
        cards = []
        for state in req.cards:
            if state.content is None:
                continue
            try:
                cards.append(validate_card(state.content))
            except ValueError:
                log.info("Carte %s non modifiable : contenu hors catalogue", state.id)
        return cards

    async def _read_request(self, req: TerminalStreamRequest) -> RequestReading | None:
        """Lecture de la demande face au canvas, en trois appels parallèles au modèle léger (canvas, screening et
        panier, produit structuré), fusionnés. Sans carte affichée, la partie canvas n'est pas demandée. Une partie qui
        échoue garde ses valeurs par défaut ; None si toutes échouent (tour ordinaire)."""
        recent = "\n".join(f"{m.role}: {m.content}" for m in req.history[-4:])
        canvas = json.dumps(describe_canvas(self._canvas(req)), ensure_ascii=False)
        prompt = ((f"RECENT CONVERSATION:\n{recent}\n\n" if recent else "")
                  + f"CANVAS:\n{canvas}\n\nCOLUMNS:\n{json.dumps(COLUMN_LABELS, ensure_ascii=False)}\n\n"
                  + f"REQUEST:\n{req.prompt}")

        async def part(system: str, output: type[BaseModel]) -> Any:
            try:
                return await self.llm.structured("fast", system, prompt, output)
            except Exception as exc:  # noqa: BLE001 — sans cette partie, ses valeurs par défaut
                log.info("Lecture de la demande (%s) indisponible : %r", output.__name__, exc)
                return None

        async def no_canvas() -> CanvasReading:
            return CanvasReading()

        canvas_part, screen, product = await asyncio.gather(
            part(CANVAS_READING_PROMPT, CanvasReading) if req.cards else no_canvas(),
            part(SCREEN_READING_PROMPT, ScreenReading), part(PRODUCT_READING_PROMPT, ProductReading))
        if (canvas_part is None or not req.cards) and screen is None and product is None:
            return None
        return merge_reading(canvas_part or CanvasReading(), screen or ScreenReading(), product or ProductReading())

    def _apply_edits(self, req: TerminalStreamRequest, edits: list[CanvasEdit]) -> list[EditResult]:
        """Applique les modifications aux cartes du canvas (bloquant : lit le cache dans un thread)."""
        canvas = self._canvas(req)
        cards = {c.id: c for c in canvas}
        results = []
        adjusted: set[str] = set()  # produits déjà recalculés : une demande peut viser plusieurs de leurs cartes
        for edit in edits:
            card = cards.get(edit.card_id)
            if card is None:
                results.append(EditResult(edit.card_id, edit.card_id, None,
                                          notes=[f"carte « {edit.card_id} » introuvable sur le canvas"]))
                continue
            if (card.type in PRODUCT_CARD_TYPES and not edit.remove_card
                    and (edit.product is not None or edit.product_solve is not None or edit.show_details)):
                if card.product_id not in adjusted:
                    adjusted.add(card.product_id)
                    results += self._product_edits(canvas, card, edit.product or ProductParams(), edit.product_solve,
                                                   edit.show_details)
                continue
            rebuilt: list[BasketFacts] = []

            def rebuild(tickers: list[str], card=card, rebuilt=rebuilt) -> BasketCard:
                built = self.tools.build_basket(tickers, card.basket_id, card.mode, card.criteria)
                rebuilt.append(built)
                return basket_card(built)

            result = apply_edit(card, edit.model_copy(update={"add_rows": self._resolve_adds(edit.add_rows)}),
                                self.tools.stock_rows, rebuild)
            results.append(result)
            if card.type == "BasketCard" and result.changes:
                built = rebuilt[0] if rebuilt and result.card is not None else None
                results += self._basket_visual_edits(canvas, card.basket_id, built)
                results += self._basket_product_edits(canvas, card.basket_id, built)
        return results

    @staticmethod
    def _carrier(canvas: list[TerminalCard], card: TerminalCard) -> TerminalCard:
        """Carte qui porte les changements d'un produit affiché : « Le produit en clair », à défaut la term sheet."""
        shown = [c for c in canvas if c.type in PRODUCT_CARD_TYPES and c.product_id == card.product_id]
        return next((c for t in ("ProductSummaryCard", "TermSheetCard") for c in shown if c.type == t), card)

    def _rebuilt_product(self, canvas: list[TerminalCard], card: TerminalCard, params: ProductParams,
                         built: BasketFacts | None = None, details: list[DetailKind] | None = None,
                         adjust: bool = True, message: str | None = None) -> list[EditResult]:
        """Produit recalculé sur son panier courant : ses cartes du canvas remplacées sur place (même identifiant),
        la carte « Le produit en clair » (à défaut la term sheet) portant les changements, puis les cartes de détail
        demandées. Sans ajustement, ces dernières seules. Refus : cartes laissées telles quelles, motif en note."""
        if built is None:
            built = self.tools.build_basket(card.subjects, card.basket_id or slug("basket", *card.subjects))
        product = self._product(built, params, card.basket_id, card.product_id)
        shown = [c for c in canvas if c.type in PRODUCT_CARD_TYPES and c.product_id == card.product_id]
        if isinstance(product, str):
            return [EditResult(card.id, card.title, card, notes=[f"produit non recalculé : {product}"])]
        fresh = {c.type: c for c in product_cards(product)}
        out = []
        if adjust:
            changes = (term_changes(card.params, product.result.terms) or ["recalculé"]) + ([message] if message else [])
            carrier = self._carrier(canvas, card).id
            for c in shown:
                if c.type not in fresh:  # analyse devenue incalculable (backtest sur un historique trop court)
                    out.append(EditResult(c.id, c.title, None, changes=[f"retirée, {product.backtest_note}"]))
                    continue
                new = fresh[c.type].model_copy(update={"pinned": c.pinned, "density": c.density,
                                                       "priority": c.priority})
                out.append(EditResult(c.id, c.title, new, changes=changes if c.id == carrier else ["recalculée"],
                                      notes=product.notes if c.id == carrier else []))
        return out + self._detail_results(canvas, card, product, fresh, built, details or [])

    def _detail_results(self, canvas: list[TerminalCard], card: TerminalCard, product: "ProductFacts",
                        fresh: dict[str, TerminalCard], built: BasketFacts,
                        details: list[DetailKind]) -> list[EditResult]:
        """Cartes de détail demandées pour un produit affiché (spec product-structurer, « Détails sur demande ») :
        ajoutées si absentes du canvas ; une carte déjà affichée, sans panier ou incalculable donne son motif."""
        shown = {c.type for c in canvas if c.type in PRODUCT_CARD_TYPES and c.product_id == card.product_id}
        if card.basket_id and any(c.type == "BasketCard" and c.basket_id == card.basket_id for c in canvas):
            shown.add("BasketCard")
        out, notes = [], []
        for kind in dict.fromkeys(details):
            label = DETAIL_LABELS[kind]
            if DETAIL_CARD_TYPES[kind] in shown:
                notes.append(f"{label} déjà à l'écran")
            elif kind == "basket" and card.basket_id is None:
                notes.append(f"{label} : produit sur une seule valeur")
            elif kind != "basket" and DETAIL_CARD_TYPES[kind] not in fresh:
                notes.append(f"{label} : {product.backtest_note}")
            else:
                new = basket_card(built) if kind == "basket" else fresh[DETAIL_CARD_TYPES[kind]]
                out.append(EditResult(new.id, new.title, new, changes=["ajoutée"]))
        if notes:
            carrier = self._carrier(canvas, card)
            out.append(EditResult(carrier.id, carrier.title, carrier, notes=notes))
        return out

    def _product_edits(self, canvas: list[TerminalCard], card: TerminalCard, changes: ProductParams,
                       request: ProductSolve | None = None,
                       details: list[DetailKind] | None = None) -> list[EditResult]:
        """Ajustement d'un produit affiché : paramètres fusionnés, éventuelle résolution, puis recalcul ; cartes de
        détail demandées en plus. Changer de mécanisme remet les défauts du nouveau mécanisme pour les paramètres non
        donnés. Une résolution sans objet ou hors d'atteinte laisse les cartes inchangées, avec son motif."""
        current = explicit_params(card.params)
        given = changes.model_dump(exclude_none=True)
        if changes.archetype and changes.archetype != card.params.archetype:
            current = ProductParams(archetype=changes.archetype, basket_mode=current.basket_mode)
        merged = ProductParams(**{**current.model_dump(exclude_none=True), **given})
        if request is None:
            return self._rebuilt_product(canvas, card, merged, details=details,
                                         adjust=bool(given) or not details)
        built = self.tools.build_basket(card.subjects, card.basket_id or slug("basket", *card.subjects))
        solved, message = self._solved_params(built, merged, request)
        if solved is None:
            carrier = self._carrier(canvas, card)
            return [EditResult(carrier.id, carrier.title, carrier, notes=[message])]
        return self._rebuilt_product(canvas, card, solved, built, details, message=message)

    def _basket_product_edits(self, canvas: list[TerminalCard], basket_id: str,
                              built: BasketFacts | None) -> list[EditResult]:
        """Produits du canvas posés sur ce panier : recalculés sur le panier modifié, ou retirés avec lui."""
        terms = next((c for c in canvas if c.type in PRODUCT_CARD_TYPES and c.basket_id == basket_id), None)
        if terms is None:
            return []
        if built is None:
            return [EditResult(c.id, c.title, None, changes=["produit retiré avec son panier"])
                    for c in canvas if c.type in PRODUCT_CARD_TYPES and c.basket_id == basket_id]
        subjects = [r.ticker for r in built.analysis.rows]
        card = terms.model_copy(update={"subjects": subjects})
        return self._rebuilt_product(canvas, card, explicit_params(terms.params), built)

    def _resolve_adds(self, names: list[str]) -> list[str]:
        """Valeurs à ajouter : ticker ou nom de société, résolu dans l'univers ; sinon gardé tel quel et signalé."""
        return [next(iter(self.tools.resolve_tickers([n] + self.tools.match_text(n))), n) for n in names]

    def _edit_fetch_plan(self, req: TerminalStreamRequest, edits: list[CanvasEdit]) -> list:
        baskets = {c.id for c in self._canvas(req) if c.type == "BasketCard"}
        added = [t for e in edits if e.card_id in baskets for t in self._resolve_adds(e.add_rows)]
        return self.tools.basket_fetch_plan(self.tools.resolve_tickers(added, limit=MAX_BASKET))

    def _basket_visual_edits(self, canvas: list[TerminalCard], basket_id: str,
                             built: BasketFacts | None) -> list[EditResult]:
        """Visuels du canvas qui lisent ce panier : résolus de nouveau (même modèle, même identifiant), ou retirés
        s'ils n'ont plus de données ou si le panier l'est."""
        out = []
        facts = None
        if built is not None:
            tickers = [r.ticker for r in built.analysis.rows]
            stocks = [r.model_dump(mode="json", by_alias=True) for r in self.tools.stock_rows(tickers).values()]
            basket, correlation = basket_visual_facts(built, stocks)
            facts = VisualFacts(basket=basket, correlation=correlation, basket_id=basket_id,
                                provenance={"basket": built.provenance, "correlation": built.provenance})
        for c in canvas:
            if not isinstance(c, AgentVisualCard) or c.basket_id != basket_id:
                continue
            template = self.library.get(c.template_id) if facts else None
            card = (self._visual_card(c.agent, template, facts, [r.ticker for r in built.analysis.rows], c.id)
                    if template else None)
            if card is not None:
                card = card.model_copy(update={"pinned": c.pinned, "density": c.density, "priority": c.priority})
            out.append(EditResult(c.id, c.title, card, changes=["visuel recalculé" if card else "visuel retiré"]))
        return out

    @staticmethod
    def _edit_events(results: list[EditResult]) -> list[Event]:
        events: list[Event] = []
        for r in results:
            if not r.changes:
                continue
            if r.card is None:
                events.append({"type": "card_pruned", "cardId": r.card_id})
            else:
                events.append({"type": "card_ready", "card": dump_card(validate_card(dump_card(r.card)))})
        return events

    async def _tickers(self, req: TerminalStreamRequest, intent: str) -> list[str]:
        """Valeurs analysées : contexte de la passerelle, puis valeurs citées, puis extraction par le modèle léger,
        puis sujets du fil (question de suivi)."""
        found = self._named_tickers(req)
        if found or intent not in STOCK_INTENTS:
            return found
        try:
            extracted = await self.llm.structured(
                "fast", "Identify the companies the user refers to. Give their Yahoo Finance tickers "
                        "(e.g. ASML.AS, MC.PA, 7203.T) and their usual names. Empty lists if none.",
                req.prompt, TickerExtraction)
            found = self.tools.resolve_tickers(
                extracted.tickers + self.tools.match_text(" ; ".join(extracted.companies)))
        except Exception as exc:  # noqa: BLE001 — l'extraction est un complément
            log.info("Extraction des valeurs indisponible : %r", exc)
        if found:
            return found
        recent = " ".join(m.content for m in req.history[-4:])
        subjects = [s for c in req.cards for s in c.subjects]
        return self.tools.resolve_tickers(self.tools.match_text(recent) + subjects)

    # --- Panier construit (spec basket-analytics) --------------------------------------

    def _basket_request(self, req: TerminalStreamRequest,
                        reading: RequestReading | None) -> tuple[BasketParams, list[str], list[str]]:
        """Paramètres du panier, valeurs citées résolues dans l'univers (ordre de citation, 10 au plus) et notes.
        Au moins deux valeurs citées : panier de ces valeurs ; sinon, panier par critères autour des citées."""
        params = reading.basket_params if reading else BasketParams()
        found_in_text = (req.context.tickers if req.context else []) + self.tools.match_text(req.prompt)
        in_text = self.tools.resolve_tickers(found_in_text, limit=len(found_in_text))
        notes, cited = [], []
        for name in params.include:
            found = self.tools.resolve_tickers([name] + self.tools.match_text(name), limit=1)
            if found:
                cited += [t for t in found if t not in cited]
            else:
                notes.append(f"{name} n'a pas été retenue : valeur hors de l'univers suivi, faute de données.")
        for t in in_text:  # une autre cotation d'une société déjà retenue n'est pas une valeur de plus
            if not any(self.tools.same_company(t, c) for c in cited):
                cited.append(t)
        excluded = [t for n in params.exclude for t in self.tools.resolve_tickers([n] + self.tools.match_text(n), limit=1)]
        if len(cited) > MAX_BASKET:
            notes.append(f"{len(cited)} valeurs citées : le panier retient les {MAX_BASKET} premières.")
        cited = [t for t in cited if t not in excluded][:MAX_BASKET]
        params = params.model_copy(update={"count": min(max(params.count, MIN_BASKET), MAX_BASKET),
                                           "include": cited if len(cited) < MIN_BASKET else [], "exclude": excluded})
        return params, (cited if len(cited) >= MIN_BASKET else []), notes

    @staticmethod
    def _basket_notes(params: BasketParams, basket: BasketFacts | None, named: bool) -> list[str]:
        if basket is None:
            if named:
                return ["Le panier n'a pas pu être composé : moins de deux valeurs avec des données."]
            return [f"Aucun panier : les critères ({', '.join(basket_criteria(params))}) ne retiennent pas deux "
                    f"valeurs de l'univers. Propose d'écarter un critère."]
        notes = []
        n = len(basket.analysis.rows)
        if not named and n < params.count:
            notes.append(f"{params.count} valeurs demandées, mais les critères n'en retiennent que {n} : il n'y en a "
                         f"pas davantage.")
        if basket.missing_history:
            notes.append(f"Historique indisponible pour {', '.join(basket.missing_history)} : volatilités, "
                         f"corrélations et drawdowns inconnus.")
        return notes

    @staticmethod
    def _single_underlying(params: BasketParams, tickers: list[str], product: ProductParams) -> str | None:
        """Valeur seule d'un produit : demandée (`single`), ou une seule valeur citée sans critère de panier."""
        cited = tickers or params.include
        if not cited:
            return None
        if product.basket_mode == "single":
            return cited[0]
        criteria = (params.markets or params.sectors or params.vol30_min is not None or params.vol30_max is not None
                    or params.solid_fundamentals or params.correlation != "any")
        if len(cited) == 1 and product.basket_mode is None and not criteria:
            return cited[0]
        return None

    def _product(self, built: BasketFacts, params: ProductParams, basket_id: str | None,
                 product_id: str) -> "ProductFacts | str":
        """Simulation d'un produit sur un panier construit (bloquant : appelé dans un thread) ; le motif d'un refus."""
        terms, notes = resolve_terms(params, len(built.analysis.rows))
        market = self.tools.product_market(built, terms.maturity_months)
        if isinstance(market, str):
            return market
        if market.rate.note:
            notes.append(market.rate.note)
        result = structure(terms, market.inputs)
        # Analyses (spec product-analytics) : mêmes trajectoires que la term sheet, coupon de référence de la term sheet.
        stats = result.stats
        reference = (stats.fair_participation_pct if terms.archetype == "capital_protected_note"
                     else stats.reference_coupon_pct) or 0.0
        rates = self.tools.product_rates(market.rate.currency, ANALYSIS_MONTHS)
        found = self.tools.product_closes(built)
        tested = found if isinstance(found, str) else backtest(terms, *found, reference, stats)
        return ProductFacts(product_id, basket_id, result, market, notes,
                            grid=pricing_grid(terms, market.inputs, rates),
                            sensitivities=sensitivities(terms, market.inputs, reference),
                            backtest=None if isinstance(tested, str) else tested,
                            backtest_note=tested if isinstance(tested, str) else None)

    def _solved_params(self, built: BasketFacts, params: ProductParams,
                       request: ProductSolve) -> tuple[ProductParams | None, str]:
        """Résolution (spec product-analytics) : les paramètres du produit à la valeur trouvée, au coupon cible, et
        la phrase de la réponse ; None et le motif si le paramètre est sans objet ou la cible hors d'atteinte."""
        terms, _ = resolve_terms(params, len(built.analysis.rows))
        parameter = request.parameter or default_parameter(terms)
        refusal = solve_refusal(terms, parameter)
        if refusal:
            return None, refusal
        market = self.tools.product_market(built, terms.maturity_months)
        if isinstance(market, str):
            return None, f"produit non simulé : {market}"
        rates = self.tools.product_rates(market.rate.currency, ANALYSIS_MONTHS)
        found = solve(terms, market.inputs, rates, parameter, request.target_pct)
        label = FIELD_LABELS[parameter]
        measure = "participation au pair" if found.measure == "participation" else "coupon au pair"
        target = f"{request.target_pct:g} %".replace(".", ",")  # la cible telle que donnée
        if found.value is None:
            span = f"{term_value(parameter, found.low)} à {term_value(parameter, found.high)}"
            if found.best_value is None:
                return None, f"cible de {target} hors d'atteinte : aucun {measure} positif, {label} de {span}"
            return None, (f"cible de {target} hors d'atteinte en jouant sur {label} ({span}) : {measure} de "
                          f"{_pct_text(found.best_fair_pct)} au plus, avec {label} à "
                          f"{term_value(parameter, found.best_value)}")
        value = int(found.value) if parameter == "maturity_months" else found.value
        update: dict = {parameter: value}
        if terms.archetype in COUPON_ARCHETYPES:
            update["coupon_rate_annual_pct"] = request.target_pct
        return (params.model_copy(update=update),
                f"{label} : {term_value(parameter, value)}, {measure} de {_pct_text(found.fair_pct)} pour une "
                f"cible de {target}")

    async def _fetch_events(self, plan: list) -> AsyncIterator[Event]:
        for task in plan:
            yield {"type": "data_fetching", "key": task.key, "label": task.label, "status": "started"}
            ok = await asyncio.to_thread(self.tools.run_fetch, task)
            yield {"type": "data_fetching", "key": task.key, "label": task.label, "status": "done" if ok else "failed"}

    def _built_basket_facts(self, facts: dict[str, Any], basket: BasketFacts, agents: list[str]) -> None:
        """Panier construit : historiques lus dans sa série complète (1 an pour le graphique, 2 ans pour les
        indicateurs techniques) et faits transmis aux spécialistes (bloquant : appelé dans un thread)."""
        windows = {r.ticker: self.tools.basket_history(r.ticker) for r in basket.analysis.rows}
        facts["histories"] = {t: w[0] for t, w in windows.items()}
        if "technical_analyst" in agents:
            facts["technicals"] = [self.tools.technical_snapshot(t, w[1]) for t, w in windows.items()]
            facts["agents"]["technicals"] = [s.model_dump(mode="json", by_alias=True, exclude_none=True)
                                             for s in facts["technicals"]]
        a = basket.analysis
        facts["basket"] = basket
        facts["agents"]["basket"] = [r.model_dump(mode="json", by_alias=True) for r in a.rows]
        facts["agents"]["basketMetrics"] = {**a.aggregates.model_dump(mode="json", by_alias=True),
                                            "criteria": basket.criteria, "missingHistory": basket.missing_history}
        facts["agents"]["correlation"] = a.correlation.model_dump(mode="json", by_alias=True)

    # --- Faits ---------------------------------------------------------------------------

    def _facts(self, tickers: list[str], agents: list[str], intent: str, screen: DropScreen | None = None,
               wants_peers: bool = False, dcf_scope: bool = False) -> dict[str, Any]:
        """Lit les outils (bloquant : appelé dans un thread). `agents` : version JSON transmise aux agents."""
        stocks = self.tools.compare_stocks(tickers)
        peers = None
        if len(stocks) == 1 and stocks[0].row.sector:
            peers = self.tools.run_screener_query(ScreenerQuery(
                criteria=[ListCriterion(kind="list", field="sector", values=[stocks[0].row.sector])], limit=6))
        financials = [f for t in tickers if (f := self.tools.get_financials(t)) is not None]
        risk = [self.tools.compute_risk_metrics(t) for t in tickers]
        histories = {t: self.tools.price_history(t) for t in tickers}
        strategist = "market_strategist" in agents
        macro = (self.tools.get_macro_snapshot()
                 if intent == "macro" or strategist or "structurer" in agents else None)
        breadth = (self.tools.market_breadth(sorted({s.row.sector for s in stocks if s.row.sector}))
                   if strategist else None)
        technicals = [self.tools.technical_snapshot(t) for t in tickers] if "technical_analyst" in agents else []
        news = self.tools.get_relevant_news(tickers or [r.ticker for r in (screen.rows if screen else [])])

        def js(value: Any) -> Any:
            return value.model_dump(mode="json", by_alias=True, exclude_none=True) if isinstance(value, BaseModel) else value

        # Entrées du DCF (spec valuation-models) : une par valeur éligible, ou le motif de l'exclusion.
        inputs, excluded = {}, []
        if dcf_scope:
            by_ticker = {f.ticker: f for f in financials}
            for s in stocks:
                found = dcf_inputs(by_ticker.get(s.row.ticker), s.snapshot, s.row.sector, s.row.beta)
                if isinstance(found, str):
                    excluded.append(f"{s.row.ticker} : {found}")
                else:
                    inputs[s.row.ticker] = found

        return {
            "stocks": stocks, "peers": peers, "financials": financials, "risk": risk, "histories": histories,
            "macro": macro, "news": news, "screen": screen, "breadth": breadth, "technicals": technicals,
            "wants_peers": wants_peers, "dcf_inputs": inputs, "dcf_notes": excluded, "dcf": [], "dcf_refusals": [],
            "agents": {
                "stocks": [js(s.model_copy(update={"history": []})) for s in stocks],
                "peers": [js(p) for p in peers.stocks if p.ticker not in tickers] if peers else [],
                "financials": [js(f) for f in financials],
                "risk": [js(r) for r in risk],
                "macro": js(macro),
                "news": [js(i.model_copy(update={"tickers": []})) for i in news.items],
                "screen": js(screen),
                "breadth": js(breadth),
                "technicals": [js(s) for s in technicals],
                "dcfInputs": [js(i) for i in inputs.values()],
                "dcfExcluded": excluded,
            },
            "screen_rows": self.tools.stock_rows([r.ticker for r in screen.rows]) if screen else {},
        }

    def _basket_history(self, facts: dict[str, Any], basket: list[str], agents: list[str]) -> None:
        """Screening : historiques du panier (graphique de cours, visuels) et, pour le Technical Analyst, ses
        indicateurs (bloquant : appelé dans un thread)."""
        facts["histories"] = {t: self.tools.price_history(t) for t in basket}
        if "technical_analyst" in agents:
            facts["technicals"] = [self.tools.technical_snapshot(t) for t in basket]
            facts["agents"]["technicals"] = [s.model_dump(mode="json", by_alias=True, exclude_none=True)
                                             for s in facts["technicals"]]

    # --- Cartes candidates ----------------------------------------------------------------

    def _candidates(self, facts: dict[str, Any], results: list[AgentResult]) -> list[TerminalCard]:
        stocks: list[StockFacts] = facts["stocks"]
        tickers = [s.row.ticker for s in stocks]
        cards: list[TerminalCard] = []
        if facts.get("product") is not None:
            cards += product_cards(facts["product"])
        screen: DropScreen | None = facts["screen"]
        if screen is not None and screen.rows:
            cards.append(self._screen_card(screen, results, facts["screen_rows"]))
        built: BasketFacts | None = facts.get("basket")
        if built is not None:
            cards.append(basket_card(built))
        for s in stocks[:3]:
            cards.append(self._kpi_card(s))
        if stocks:
            rows = list(stocks)
            peers = facts["peers"]
            extra = ([p for p in (peers.stocks if peers else []) if p.ticker not in tickers][:MAX_PEERS]
                     if facts["wants_peers"] else [])
            cards.append(FundamentalsTableCard(
                id=slug("fundamentals", *tickers), title="Fondamentaux" + (" et pairs" if extra else ""),
                provenance=merge_provenance([s.provenance for s in rows] + ([peers.provenance] if extra else [])),
                subjects=tickers,
                rows=[self._fundamentals_row(s.row) for s in rows] + [self._fundamentals_row(p) for p in extra],
            ))
        chart = self._price_chart(facts["histories"], {s.row.ticker: s.row.currency for s in stocks})
        if chart is not None:
            cards.append(chart)
        for s in stocks[:2]:
            if s.snapshot is not None and (s.snapshot.recommendation_score is not None or s.target_range):
                cards.append(self._consensus_card(s))
        for f in facts["financials"]:
            cards.append(self._statements_card(f))
        if facts["macro"] is not None:
            card = self._macro_card(facts["macro"])
            if card is not None:
                cards.append(card)
        breadth = facts["breadth"]
        if breadth is not None and breadth.markets:
            cards.append(MarketBreadthCard(
                id="market-breadth", title="Largeur de marché", subjects=["macro"], provenance=breadth.provenance,
                markets=[BreadthItem(**m.model_dump()) for m in breadth.markets],
                sectors=[BreadthItem(**s.model_dump()) for s in breadth.sectors]))
        technicals = facts["technicals"]
        if technicals:
            cards.append(TechnicalSnapshotCard(
                id=slug("technicals", *(s.ticker for s in technicals)), title="Indicateurs techniques",
                subjects=[s.ticker for s in technicals],
                period=min((s.period for s in technicals), key=PERIOD_DAYS.get),
                provenance=merge_provenance([s.provenance for s in technicals]),
                rows=[TechnicalRow(**s.model_dump(include=set(TechnicalRow.model_fields))) for s in technicals]))
        risk: list[RiskMetrics] = [r for r in facts["risk"] if r.sessions >= 2][:MAX_CHART_SERIES]
        if risk:
            cards.append(RiskProfileCard(
                id=slug("risk", *tickers), title="Profil de risque", subjects=tickers,
                provenance=merge_provenance([r.provenance for r in risk]),
                rows=[RiskRow(**r.model_dump(exclude={"provenance", "currency"})) for r in risk]))
        news = facts["news"]
        if news.items:
            cards.append(NewsImpactCard(
                id=slug("news", *tickers) or "news", title="Actualités liées" if tickers else "Actualités marché",
                subjects=tickers or ["news"], provenance=news.provenance,
                items=[NewsImpactItem(**i.model_dump(include=set(NewsImpactItem.model_fields))) for i in news.items[:8]]))
        screened = [r.ticker for r in screen.rows] if screen is not None else []
        cards.extend(self._opinion_cards(results, tickers or self._basket(results, screened) or screened[:screen.count if screen else 0],
                                         facts["dcf_refusals"]))
        return cards

    # --- Visuels des spécialistes (spec agent-visuals) -----------------------------------

    def _visual_facts(self, facts: dict[str, Any], results: list[AgentResult]) -> VisualFacts:
        """Faits du tour aplatis pour la grammaire visuelle (bloquant : appelé dans un thread)."""
        def rows(items) -> list[dict]:
            return [i.model_dump(mode="json", by_alias=True) for i in items]

        def merged(items: list[Provenance], extra: list[str] | None = None) -> Provenance | None:
            return merge_provenance(items, extra) if items else None

        screen: DropScreen | None = facts["screen"]
        basket, basket_prov = [], []
        if screen is not None:
            screened = [r.ticker for r in screen.rows]
            chosen = (self._basket(results, screened) or screened)[:screen.count]
            basket = rows(facts["screen_rows"][t] for t in chosen if t in facts["screen_rows"])
            basket_prov = [screen.provenance]
        stocks = rows(s.row for s in facts["stocks"])
        built: BasketFacts | None = facts.get("basket")
        correlation: dict = {}
        if built is not None:
            basket, correlation = basket_visual_facts(built, stocks)
            basket_prov = [built.provenance]
        histories = {t: (period, points, prov) for t, (period, points, prov) in facts["histories"].items() if points}
        breadth, breadth_prov = {}, None
        if facts["breadth"] is not None:  # Market Strategist actif : tous les secteurs, pour la rotation
            full = self.tools.market_breadth()
            breadth = {"markets": rows(full.markets), "sectors": rows(full.sectors)}
            breadth_prov = full.provenance
        macro = facts["macro"]
        financial_prov = [f.provenance for f in facts["financials"]]
        stock_prov = merged([s.provenance for s in facts["stocks"]] or basket_prov)
        provenance = {
            "stocks": stock_prov, "basket": merged(basket_prov),
            "peers": facts["peers"].provenance if facts["peers"] else None,
            "history": merged([p for _, _, p in histories.values()]),
            "rsi": merged([p for _, _, p in histories.values()]),
            "technicals": merged([t.provenance for t in facts["technicals"]]),
            "breadth": breadth_prov, "macro": macro.provenance if macro else None,
            "financials": merged(financial_prov),
            "dcf": merged(financial_prov, ["ia:financial_analyst"]),
            "correlation": built.provenance if built else None,
        }
        return VisualFacts(
            stocks=stocks or basket, basket=basket,
            peers=rows(p for p in facts["peers"].stocks) if facts["peers"] else [],
            history={t: [(p.date, p.close) for p in points] for t, (_, points, _) in histories.items()},
            technicals=rows(facts["technicals"]), breadth=breadth,
            macro=rows(macro.markets) if macro else [], financials=list(facts["financials"]), dcf=list(facts["dcf"]),
            provenance={k: v for k, v in provenance.items() if v is not None},
            basket_id=built.basket_id if built else None, correlation=correlation,
        )

    async def _visual_choice(self, prompt: str, result: AgentResult,
                             facts: VisualFacts) -> tuple[list[tuple[VisualTemplate, float]], float]:
        """Décision System One du spécialiste : ses modèles classés (avec leur probabilité), et le besoin d'un
        modèle nouveau."""
        spec, out = AGENTS[result.name], result.output
        available = available_datasets(facts)
        if not available:
            return [], 0.0
        templates = [t for t in self.library.templates(result.name) if t.spec.dataset in available]
        questions: dict = {
            f"show_{t.id}": Noul(instructions=f"Should the {spec.label} show the visual '{t.title}' to support its "
                                              f"answer to the request? The visual shows: {t.purpose}")
            for t in templates
        }
        questions["new_visual"] = Noul(
            instructions=f"Does the {spec.label} need a chart that none of its visuals "
                         f"({'; '.join(t.title for t in templates) or 'none'}) provides, to answer the request? "
                         f"Say yes only if a specific chart would clearly help the user.")
        state = json.dumps({"request": prompt, "specialist": spec.label, "role": spec.role,
                            "analysis": {"headline": out.headline, "stance": out.stance},
                            "availableData": available}, ensure_ascii=False)
        answers = await self.jev.decide(state, questions)
        # Classement, sans filtre : probabilité décroissante, à égalité dans l'ordre de la bibliothèque.
        scored = sorted((-answers.nouls.get(f"show_{t.id}", 0.0), i) for i, t in enumerate(templates))
        return [(templates[i], -p) for p, i in scored], answers.nouls.get("new_visual", 0.0)

    def _visual_card(self, agent: str, template: VisualTemplate, facts: VisualFacts, subjects: list[str],
                     card_id: str | None = None) -> AgentVisualCard | None:
        resolved = resolve(template.spec, facts)
        if resolved is None:
            return None
        kind = epistemic_kind(template.spec)
        provenance = facts.provenance.get(template.spec.dataset) or Provenance(sources=[], as_of=self.clock())
        title = f"{template.title} · {facts.dcf[0].ticker}" if template.spec.dataset == "dcf" else template.title
        return AgentVisualCard(
            id=card_id or slug("visual", template.id, *subjects), title=title, agent=agent, epistemic_kind=kind,
            template_id=template.id, template_status=template.status, visual=resolved, subjects=subjects,
            provenance=provenance,
            basket_id=facts.basket_id if template.spec.dataset in ("basket", "correlation") else None)

    def _visual_cards(self, done: list[AgentResult], choices: list, facts: VisualFacts,
                      subjects: list[str]) -> tuple[list[AgentVisualCard], tuple[AgentResult, str] | None]:
        """Visuels retenus par chaque spécialiste, et la création à faire (au plus une : la plus probable)."""
        cards: list[AgentVisualCard] = []
        best: tuple[float, AgentResult] | None = None
        for result, choice in zip(done, choices):
            if isinstance(choice, BaseException):
                log.warning("Choix des visuels de %s indisponible : %r", result.name, choice)
                continue
            ranked, new_visual = choice
            if result.name == "financial_analyst" and facts.basket_id:
                # Panier construit : la matrice de corrélation d'abord, quel que soit son classement ; sans paire
                # connue, elle n'a pas de données et la règle habituelle s'applique (spec agent-visuals).
                ranked = sorted(ranked, key=lambda tp: tp[0].id != BASKET_CORRELATION)
            # Le mieux classé qui a des données est toujours montré.
            made: list[AgentVisualCard] = []
            for template, _p in ranked:
                if len(made) == MAX_VISUALS:
                    break
                if (card := self._visual_card(result.name, template, facts, subjects)) is not None:
                    made.append(card)
            cards += made
            if (new_visual >= NEW_VISUAL_THRESHOLD and len(made) < MAX_VISUALS
                    and (best is None or new_visual > best[0])):
                best = (new_visual, result)
        if best is None:
            return cards, None
        out = best[1].output
        summary = "\n".join([out.headline, *out.points])
        return cards, (best[1], summary)

    async def _build_visual(self, prompt: str, result: AgentResult, summary: str, facts: VisualFacts,
                            card_id: str, subjects: list[str]) -> AgentVisualCard | str:
        """Création d'un modèle à la volée : deux essais au plus ; le modèle valide entre en `draft`."""
        available = available_datasets(facts)
        error = None
        for _ in range(2):
            try:
                draft = await build_visual(AGENTS[result.name], self.llm, prompt, summary, available, error)
            except Exception as exc:  # noqa: BLE001 — spécification refusée : motif renvoyé au second essai
                error = describe_errors(exc)
                continue
            if draft.spec.dataset not in available:
                error = f"jeu de données {draft.spec.dataset} indisponible dans ce tour"
                continue
            pending = VisualTemplate(id="pending", agent=result.name, status="draft", title=draft.spec.title,
                                     purpose=draft.purpose, spec=draft.spec)
            if self._visual_card(result.name, pending, facts, subjects, card_id) is None:
                error = "aucune donnée pour ce visuel"
                continue
            template = self.library.add_draft(result.name, draft.spec.title, draft.purpose, draft.spec)
            return self._visual_card(result.name, template, facts, subjects, card_id)
        return f"spécification refusée deux fois ({error})"

    @staticmethod
    def _dcf(inputs: dict, results: list[AgentResult]) -> tuple[list[DcfResult], list[str]]:
        """DCF de chaque valeur dont le Financial Analyst a donné les hypothèses ; motifs des refus."""
        out = next((r.output for r in results if isinstance(r.output, AnalystOutput)), None)
        done: list[DcfResult] = []
        refused: list[str] = []
        for a in out.dcf if out else []:
            ticker = next((t for t in inputs if a.ticker in (t, t.split(".")[0])), None)
            if ticker is None or any(d.ticker == ticker for d in done):
                continue
            result = dcf(inputs[ticker], a.model_copy(update={"ticker": ticker}))
            if isinstance(result, list):
                refused.append(f"Hypothèses hors bornes : {' ; '.join(result)} ({ticker})")
            else:
                done.append(result)
        return done, refused

    @staticmethod
    def _basket(results: list[AgentResult], screened: list[str]) -> list[str]:
        """Panier du Financial Analyst, réduit aux valeurs réellement issues du screening."""
        basket = next((r.output.basket for r in results if isinstance(r.output, AnalystOutput)), [])
        return [t for t in dict.fromkeys(basket) if t in screened]

    def _screen_card(self, screen: DropScreen, results: list[AgentResult],
                     metrics: dict[str, ScreenerStock]) -> DropScreenCard:
        """Les valeurs retenues seulement : le panier du Financial Analyst, ramené au nombre demandé ; sans panier
        (agent en échec ou réponse vide), les premières candidates du screening, sans pastille « Panier IA »."""
        basket = self._basket(results, [r.ticker for r in screen.rows])[:screen.count]
        by_ticker = {r.ticker: r for r in screen.rows}
        rows = [by_ticker[t] for t in basket] if basket else screen.rows[:screen.count]
        fields = set(DropScreenRowOut.model_fields) - {"in_basket"}
        return DropScreenCard(
            id="screen-drops", title="Baisses à fondamentaux intacts", subjects=[r.ticker for r in rows],
            provenance=screen.provenance, period=screen.period, criteria=screen.criteria,
            scope_count=screen.scope_count, match_count=screen.match_count, selected_count=len(rows),
            rows=[DropScreenRowOut(**((metrics[r.ticker].model_dump(include=fields) if r.ticker in metrics else {})
                                      | r.model_dump(include=fields)),
                                   in_basket=r.ticker in basket) for r in rows])

    def _kpi_card(self, s: StockFacts) -> KpiStripCard:
        r, snap, cur = s.row, s.snapshot, s.row.currency
        items = [
            Kpi(label="Cours", value=snap.last_close if snap else None, format="money", currency=cur),
            Kpi(label="Jour", value=r.day_change_pct, format="signedPct"),
            Kpi(label="P/E", value=r.pe, format="multiple"),
            Kpi(label="PEG", value=r.peg, format="multiple"),
            Kpi(label="Rendement", value=r.dividend_yield, format="pct"),
            Kpi(label="Upside", value=r.upside_pct, format="signedPct"),
            Kpi(label="Vol 30 j", value=r.vol30, format="pct"),
            Kpi(label="Capi.", value=r.market_cap_eur, format="compactMoney", currency="EUR"),
        ]
        return KpiStripCard(id=slug("kpi", r.ticker), title=f"{r.name} ({r.ticker})", ticker=r.ticker,
                            subjects=[r.ticker], provenance=s.provenance, items=items)

    @staticmethod
    def _fundamentals_row(row: ScreenerStock) -> FundamentalsRow:
        return FundamentalsRow(**row.model_dump(include=set(FundamentalsRow.model_fields)))

    @staticmethod
    def _price_chart(histories: dict, currencies: dict[str, str | None]) -> PriceChartCard | None:
        # Un panier construit peut compter 10 valeurs : le graphique montre les 5 premières.
        usable = dict(list((t, h) for t, h in histories.items() if len(h[1]) >= 2)[:MAX_CHART_SERIES])
        if not usable:
            return None
        # Période commune : la plus courte disponible, chaque série coupée à cette fenêtre.
        period = min((h[0] for h in usable.values()), key=PERIOD_DAYS.get)
        series = []
        for t, (_, points, _) in usable.items():
            start = points[-1].date - timedelta(days=PERIOD_DAYS[period])
            kept = [p for p in points if p.date >= start]
            if len(kept) >= 2:
                series.append(PriceSeries(ticker=t, currency=currencies.get(t), points=kept))
        if not series:
            return None
        tickers = [s.ticker for s in series]
        return PriceChartCard(id=slug("chart", *tickers), title="Historique de cours", period=period,
                              subjects=tickers, series=series,
                              provenance=merge_provenance([usable[t][2] for t in tickers]))

    @staticmethod
    def _consensus_card(s: StockFacts) -> ConsensusCard:
        snap = s.snapshot
        return ConsensusCard(
            id=slug("consensus", snap.ticker), title=f"Consensus {snap.ticker}", ticker=snap.ticker,
            subjects=[snap.ticker], provenance=s.provenance, currency=snap.currency,
            recommendation_label=snap.recommendation_label, recommendation_score=snap.recommendation_score,
            analyst_count=snap.analyst_count, breakdown=snap.recommendation_breakdown, last_close=snap.last_close,
            target_range=s.target_range, upside_pct=snap.upside_pct)

    @staticmethod
    def _statements_card(f: FinancialStatements) -> FinancialStatementsCard:
        return FinancialStatementsCard(
            id=slug("statements", f.ticker), title=f"États financiers {f.ticker}", ticker=f.ticker,
            subjects=[f.ticker], provenance=f.provenance, currency=f.currency, periods=f.periods,
            # Le nombre d'actions (lu pour le DCF) n'est pas un montant : il n'apparaît pas dans les états.
            lines=[StatementLine(**line.model_dump()) for line in f.lines if line.line != "Ordinary Shares Number"])

    @staticmethod
    def _macro_card(macro) -> MacroContextCard | None:
        items = [MacroItem(id=m.id, label=m.label, kind="market", unit=m.unit, last=m.last, change=m.change_1m,
                           period=m.last_date) for m in macro.markets if m.last is not None]
        items += [MacroItem(id=e.id, label=e.label, kind="economy", unit=e.unit, last=e.last, change=e.change,
                            period=e.period, frequency=e.frequency) for e in macro.economy if e.last is not None]
        if not items:
            return None
        return MacroContextCard(id="macro-context", title="Contexte macro", subjects=["macro"],
                                provenance=macro.provenance, items=items)

    def _opinion_cards(self, results: list[AgentResult], tickers: list[str],
                       dcf_refusals: list[str] = ()) -> list[TerminalCard]:
        """Une `ThesisSynthesisCard` succincte par spécialiste : titre, position, points et deux risques au plus (deux
        points et un risque pour le Structureur, spec product-structurer « Avis du Structureur en clair »). Un DCF
        refusé est nommé dans une rubrique « DCF » du Financial Analyst."""
        now = self.clock()
        cards: list[TerminalCard] = []
        for r in results:
            out = r.output
            if not isinstance(out, Opinion):
                continue
            subject = tickers or ["macro"]
            sections = ([OpinionSection(label="DCF", items=list(dcf_refusals)[:8])]
                        if isinstance(out, AnalystOutput) and dcf_refusals else [])
            points, risks = (2, 1) if r.name == "structurer" else (6, 2)
            cards.append(ThesisSynthesisCard(
                id=slug(r.name, *subject), title=f"Synthèse {AGENTS[r.name].label}", agent=r.name,
                subjects=subject, provenance=Provenance(sources=[f"ia:{r.name}"], as_of=now),
                headline=out.headline, stance=out.stance, sections=sections,
                points=out.points[:points] or [out.headline], risks=out.risks[:risks]))
        return cards

    # --- Réponse --------------------------------------------------------------------------

    async def _reply(self, req: TerminalStreamRequest, intent: str, results: list[AgentResult],
                     cards: list[TerminalCard], notes: list[str] | None = None) -> AsyncIterator[Event]:
        """Réponse courte de l'Orchestrator (modèle léger, en flux) qui renvoie aux cartes affichées."""
        summary = {
            "intent": intent,
            "cards": [c.title for c in cards],
            "agents": {r.name: r.output.model_dump() if r.output else {"error": r.error} for r in results},
            **({"notes": notes} if notes else {}),
        }
        system = ("Tu es l'Orchestrator d'un terminal d'analyse. En 2 à 4 phrases, en français et sans markdown, "
                  "réponds à la demande en t'appuyant sur les synthèses des agents et renvoie aux cartes affichées. "
                  "Ne cite aucun chiffre : les chiffres vérifiés sont dans les cartes, sauf ceux des notes. "
                  "Si TRAVAIL contient des notes, mentionne-les.")
        try:
            async for text in self.llm.stream_text("fast", system, f"DEMANDE :\n{req.prompt}\n\nTRAVAIL :\n"
                                                   f"{json.dumps(summary, ensure_ascii=False, default=str)}"):
                yield {"type": "message_delta", "text": text}
        except Exception as exc:  # noqa: BLE001 — les cartes sont déjà là
            log.warning("Réponse de l'Orchestrator indisponible : %r", exc)
            yield {"type": "message_delta", "text": f"Cartes prêtes : {', '.join(c.title for c in cards)}."}
