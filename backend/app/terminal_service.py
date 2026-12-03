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
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel
from typesafe_sdk import Choice, Noul

from app.ai_clients import AIConfigError, JevAnswers, JevDecisionClient, LLMProvider, describe_error
from app.models import ListCriterion, Provenance, ScreenerQuery, ScreenerStock, TerminalStreamRequest
from app.refresh import utcnow
from app.terminal_agents import (
    AGENTS, AgentResult, AnalystOutput, StrategistOutput, TechnicalOutput, build_visual, run_agent,
)
from app.terminal_edit import COLUMN_LABELS, CanvasEdit, EditResult, apply_edit, describe_canvas, edit_reply
from app.terminal_tools import (
    SECTORS, DropScreen, DropScreenParams, FinancialStatements, RiskMetrics, StockFacts, TerminalTools,
)
from app.valuation import DcfResult, dcf, dcf_inputs
from app.visual_grammar import VisualFacts, available_datasets, describe_errors, epistemic_kind, resolve
from app.visual_library import VisualLibrary, VisualTemplate
from app.terminal_ui import (
    AgentVisualCard, BreadthItem, ConsensusCard, DropScreenCard, DropScreenRowOut, FinancialStatementsCard, FundamentalsRow,
    FundamentalsTableCard, JevUISelector, Kpi, KpiStripCard, MacroContextCard, MacroItem, MarketBreadthCard,
    NewsImpactCard, NewsImpactItem, OpinionSection, PriceChartCard, PriceSeries, RiskProfileCard, RiskRow,
    StatementLine, TechnicalRow, TechnicalSnapshotCard, TerminalCard, ThesisSynthesisCard, dump_card, validate_card,
)

log = logging.getLogger(__name__)

PRUNE_THRESHOLD = 0.45  # carte non épinglée retirée sous ce seuil
AGENT_THRESHOLD = 0.55  # agent activé à partir de ce seuil
FETCH_THRESHOLD = 0.5  # récupération à la demande déclenchée à partir de ce seuil
VISUAL_THRESHOLD = 0.5  # second visuel montré à partir de ce seuil ; le mieux classé l'est toujours (spec agent-visuals)
NEW_VISUAL_THRESHOLD = 0.6  # création d'un modèle à la volée à partir de ce seuil
MAX_VISUALS = 2  # visuels par spécialiste et par tour
BASKET_HISTORY = "1y"  # historique récupéré pour le panier d'un screening
PEERS_THRESHOLD = 0.5  # pairs ajoutés au tableau à partir de ce seuil
MAX_PEERS = 3
STOCK_INTENTS = {"stock_analysis", "comparison", "technical_analysis"}
DCF_INTENTS = {"stock_analysis", "comparison"}
MAX_DCF = 3  # valeurs au plus pour lesquelles un DCF est proposé (spec valuation-models)
INTENTS = {
    "stock_analysis": "Analysis of one stock: valuation, fundamentals, consensus, outlook",
    "comparison": "Comparison of several stocks",
    "technical_analysis": "Chart reading of one or more stocks: trend, levels, momentum, timing",
    "macro": "Macroeconomic context: rates, inflation, central banks, growth, FX, commodities",
    "news": "What is happening in markets: news flow and its impact",
    "general": "Any other question",
}
# Spécialiste lancé quand le moteur n'en active aucun ; par défaut, le Financial Analyst.
FALLBACK_AGENT = {"macro": "market_strategist", "news": "market_strategist", "technical_analysis": "technical_analyst"}
PERIOD_DAYS = {"6mo": 183, "1y": 366, "2y": 731, "5y": 1827}
READING_PROMPT = (
    "You read the user's latest request to a stock-analysis terminal, with the recent conversation and the cards "
    "shown on its canvas (CANVAS). Fill four fields.\n"
    "edits: when the request asks to change cards already on the canvas, one entry per card, card_id taken from "
    "CANVAS: remove_rows or keep_rows (row keys from CANVAS), add_rows (tickers or company names to add to a "
    "table of stocks), add_columns or remove_columns (ids from COLUMNS), sort_by (an id from COLUMNS) with "
    "sort_descending, or remove_card. 'The table' means the only table of stocks on the canvas. Empty when the "
    "request does not change existing cards.\n"
    "needs_new_analysis: false when the request only changes existing cards; true when it asks for new "
    "information, a new analysis, a new question or a screen.\n"
    "wants_screen: true when the request asks to find "
    "stocks across the market whose price fell although their fundamentals or the economy do not justify it: "
    "oversold or mispriced quality stocks, rebound candidates, a basket of fallen stocks. wants_screen is false "
    "for a question about the macro context, the news, a named company or anything else. When true, fill params. "
    "period: '1m' if the user speaks of the last month or the last few weeks, otherwise '3m'. minDrop: the "
    "minimum price fall in percent, as a positive number, if the user states one, otherwise 10. markets: only if "
    "the user restricts the geography, a subset of 'us' (United States), 'europe' (Europe, UK) and 'asia' "
    "(Japan); otherwise empty. sectors: only if the user restricts the sectors, names taken exactly from this "
    "list: " + ", ".join(SECTORS) + "; otherwise empty. count: the number of stocks the user wants, from 1 to 10, "
    "if stated ('5 valeurs', 'top 3'), otherwise 5."
)

Event = dict[str, Any]


class RequestReading(BaseModel):
    """Lecture de la demande par le modèle léger, face au canvas : modifications de cartes existantes, besoin d'une
    nouvelle analyse, screening des baisses et ses paramètres."""
    edits: list[CanvasEdit] = []
    needs_new_analysis: bool = True
    wants_screen: bool = False
    params: DropScreenParams = DropScreenParams()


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


TILT_LABELS = {"overweight": "Surpondérer", "neutral": "Neutre", "underweight": "Sous-pondérer"}
VERDICT_LABELS = {"discount": "Décote", "inline": "En ligne", "premium": "Prime"}


def opinion_sections(out: BaseModel) -> list[tuple[str, list[str]]]:
    """Rubriques propres à chaque spécialiste, rédigées depuis sa sortie structurée."""
    if isinstance(out, StrategistOutput):
        return [("Régime", [out.regime] if out.regime else []),
                ("Inclinaisons", [f"{TILT_LABELS[t.position]} {t.target} : {t.reason}" for t in out.tilts])]
    if isinstance(out, AnalystOutput):
        return [("Valorisation", [f"{v.ticker} : {VERDICT_LABELS[v.verdict]}, {v.reason}" for v in out.valuations]),
                ("Catalyseurs", out.catalysts)]
    if isinstance(out, TechnicalOutput):
        return [("Tendance", [f"{v.ticker} : {v.trend}" for v in out.views]),
                ("Niveaux clés", [f"{v.ticker} : {', '.join(v.levels)}" for v in out.views if v.levels]),
                ("Invalidation", [f"{v.ticker} : {v.invalidation}" for v in out.views if v.invalidation])]
    return []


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
        if named and not req.cards:
            answers, reading = await routing, None
        else:
            answers, reading = await asyncio.gather(routing, self._read_request(req))
        edits = await asyncio.to_thread(self._apply_edits, req, reading.edits) if reading and reading.edits else []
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
        else:
            tickers = await self._tickers(req, intent)
        needs_financials = answers.nouls.get("needs_financial_statements", 0.0) >= FETCH_THRESHOLD
        long_history = "2y" if answers.nouls.get("needs_long_history", 0.0) >= FETCH_THRESHOLD else None
        if "technical_analyst" in agents:  # les indicateurs techniques portent sur 2 ans de clôtures
            long_history = long_history or "2y"
        wants_peers = answers.nouls.get("wants_peers", 0.0) >= PEERS_THRESHOLD
        # DCF possible : le Financial Analyst reçoit les entrées, donc les états financiers sont récupérés.
        dcf_scope = "financial_analyst" in agents and intent in DCF_INTENTS and 1 <= len(tickers) <= MAX_DCF
        needs_financials = needs_financials or dcf_scope
        yield {"type": "routing", "stage": "decided", "intent": intent, "agents": agents, "tickers": tickers,
               "fetch": bool(tickers) and (needs_financials or long_history is not None)}

        # 2. Élagage des cartes non épinglées hors sujet, puis données
        for card in req.cards:
            if (not card.pinned and card.id not in edited
                    and answers.nouls.get(f"keep_card_{card.id}", 1.0) < PRUNE_THRESHOLD):
                yield {"type": "card_pruned", "cardId": card.id}
        for event in self._edit_events(edits):
            yield event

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
        yield {"type": "ui_selecting", "candidates": len(candidates)}
        visual_facts = await asyncio.to_thread(self._visual_facts, facts, results)
        done = [r for r in results if r.output is not None]
        selection, *choices = await asyncio.gather(
            self.selector.select(req.prompt, intent, candidates),
            *(self._visual_choice(req.prompt, r, visual_facts) for r in done), return_exceptions=True)
        if isinstance(selection, BaseException):  # les faits sont prêts : on les montre dans l'ordre par défaut
            log.warning("Sélection Jev indisponible, cartes par défaut : %r", selection)
            selection = candidates
        cards = list(selection)
        # Le tableau du screening est la réponse : réduit, il perdrait la moitié de ses colonnes.
        cards = [c.model_copy(update={"density": "expanded"}) if isinstance(c, DropScreenCard) else c for c in cards]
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

        notes = list(facts["dcf_notes"]) + list(facts["dcf_refusals"])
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

    def _routing_state(self, req: TerminalStreamRequest) -> str:
        return json.dumps({
            "request": req.prompt,
            "recentConversation": [m.model_dump() for m in req.history[-6:]],
            "context": req.context.model_dump() if req.context else None,
            "canvas": [{"id": c.id, "type": c.type, "title": c.title, "subjects": c.subjects, "pinned": c.pinned}
                       for c in req.cards],
        }, ensure_ascii=False)

    def _routing_questions(self, req: TerminalStreamRequest) -> dict:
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
            questions[f"needs_{name}"] = Noul(instructions=spec.profile)
        for card in req.cards:
            if not card.pinned:
                questions[f"keep_card_{card.id}"] = Noul(
                    instructions=f"The canvas shows the card '{card.title}' about {', '.join(card.subjects) or 'n/a'}. "
                                 f"Is it still relevant to the user's latest request?")
        return questions

    def _active_agents(self, answers: JevAnswers, intent: str) -> list[str]:
        active = [n for n in AGENTS if answers.nouls.get(f"needs_{n}", 0.0) >= AGENT_THRESHOLD]
        if active:
            return active
        return [FALLBACK_AGENT.get(intent, "financial_analyst")]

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
        """Lecture de la demande face au canvas ; None si le modèle léger échoue (tour ordinaire)."""
        recent = "\n".join(f"{m.role}: {m.content}" for m in req.history[-4:])
        canvas = json.dumps(describe_canvas(self._canvas(req)), ensure_ascii=False)
        prompt = ((f"RECENT CONVERSATION:\n{recent}\n\n" if recent else "")
                  + f"CANVAS:\n{canvas}\n\nCOLUMNS:\n{json.dumps(COLUMN_LABELS, ensure_ascii=False)}\n\n"
                  + f"REQUEST:\n{req.prompt}")
        try:
            return await self.llm.structured("fast", READING_PROMPT, prompt, RequestReading)
        except Exception as exc:  # noqa: BLE001 — sans lecture, le tour suit le routage ordinaire
            log.info("Lecture de la demande indisponible : %r", exc)
            return None

    def _apply_edits(self, req: TerminalStreamRequest, edits: list[CanvasEdit]) -> list[EditResult]:
        """Applique les modifications aux cartes du canvas (bloquant : lit le cache dans un thread)."""
        cards = {c.id: c for c in self._canvas(req)}
        results = []
        for edit in edits:
            card = cards.get(edit.card_id)
            if card is None:
                results.append(EditResult(edit.card_id, edit.card_id, None,
                                          notes=[f"carte « {edit.card_id} » introuvable sur le canvas"]))
                continue
            # Valeurs à ajouter : ticker ou nom de société, résolu dans l'univers ; sinon gardé tel quel et signalé.
            add = [next(iter(self.tools.resolve_tickers([n] + self.tools.match_text(n))), n) for n in edit.add_rows]
            results.append(apply_edit(card, edit.model_copy(update={"add_rows": add}), self.tools.stock_rows))
        return results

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
        macro = self.tools.get_macro_snapshot() if intent == "macro" or strategist else None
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
        screen: DropScreen | None = facts["screen"]
        if screen is not None and screen.rows:
            cards.append(self._screen_card(screen, results, facts["screen_rows"]))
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
        risk: list[RiskMetrics] = [r for r in facts["risk"] if r.sessions >= 2]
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
        }
        return VisualFacts(
            stocks=stocks or basket, basket=basket,
            peers=rows(p for p in facts["peers"].stocks) if facts["peers"] else [],
            history={t: [(p.date, p.close) for p in points] for t, (_, points, _) in histories.items()},
            technicals=rows(facts["technicals"]), breadth=breadth,
            macro=rows(macro.markets) if macro else [], financials=list(facts["financials"]), dcf=list(facts["dcf"]),
            provenance={k: v for k, v in provenance.items() if v is not None},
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
            provenance=provenance)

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
            # Le mieux classé qui a des données est toujours montré ; le suivant seulement à partir du seuil.
            made: list[AgentVisualCard] = []
            for template, p in ranked:
                if len(made) == MAX_VISUALS or (made and p < VISUAL_THRESHOLD):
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
        usable = {t: h for t, h in histories.items() if len(h[1]) >= 2}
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
        """Une `ThesisSynthesisCard` par spécialiste, avec ses rubriques ; rubriques vides omises. Un DCF refusé est
        nommé dans une rubrique « DCF » du Financial Analyst."""
        now = self.clock()
        cards: list[TerminalCard] = []
        for r in results:
            out = r.output
            if not isinstance(out, (StrategistOutput, AnalystOutput, TechnicalOutput)):
                continue
            subject = tickers or ["macro"]
            sections = [OpinionSection(label=label, items=items[:8]) for label, items in opinion_sections(out) if items]
            if isinstance(out, AnalystOutput) and dcf_refusals:
                sections.append(OpinionSection(label="DCF", items=list(dcf_refusals)[:8]))
            cards.append(ThesisSynthesisCard(
                id=slug(r.name, *subject), title=f"Synthèse {AGENTS[r.name].label}", agent=r.name,
                subjects=subject, provenance=Provenance(sources=[f"ia:{r.name}"], as_of=now),
                headline=out.headline, stance=out.stance, sections=sections[:4],
                points=out.points[:6] or [out.headline], risks=out.risks[:5]))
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
