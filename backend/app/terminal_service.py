"""Pipeline d'un tour du Terminal (spec ai-terminal), émis en événements SSE.

1. Routage Jev (un appel parallèle) : intention, agents, besoins de données, maintien des cartes non épinglées.
   En même temps, le modèle léger lit la demande face au canvas : modifications de cartes existantes (lignes,
   colonnes, tri), besoin d'une nouvelle analyse, screening des baisses. Une demande qui ne fait que modifier
   le canvas s'arrête là : cartes remplacées sur place, sans agent ni nouvelle carte.
2. Élagage des cartes non épinglées hors sujet, extraction des valeurs, récupération à la demande, outils
   (ou, sans valeur citée, screening de l'univers : baisses sans justification visible).
3. Agents spécialisés en parallèle (modèle de raisonnement).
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
from app.terminal_agents import AGENTS, AgentResult, MentorOutput, ThesisOutput, run_agent
from app.terminal_edit import COLUMN_LABELS, CanvasEdit, EditResult, apply_edit, describe_canvas, edit_reply
from app.terminal_tools import (
    SECTORS, DropScreen, DropScreenParams, FinancialStatements, RiskMetrics, StockFacts, TerminalTools,
)
from app.terminal_ui import (
    ConsensusCard, DropScreenCard, DropScreenRowOut, FinancialStatementsCard, FundamentalsRow, FundamentalsTableCard,
    JevUISelector, Kpi, KpiStripCard, MacroContextCard, MacroItem, MentorCritiqueCard, NewsImpactCard,
    NewsImpactItem, PriceChartCard, PriceSeries, RiskProfileCard, RiskRow, StatementLine, TerminalCard,
    ThesisSynthesisCard, dump_card, validate_card,
)

log = logging.getLogger(__name__)

PRUNE_THRESHOLD = 0.45  # carte non épinglée retirée sous ce seuil
AGENT_THRESHOLD = 0.55  # agent activé à partir de ce seuil
FETCH_THRESHOLD = 0.5  # récupération à la demande déclenchée à partir de ce seuil
MAX_SCREEN_CARD_ROWS = 12
STOCK_INTENTS = {"stock_analysis", "comparison", "thesis_critique"}
INTENTS = {
    "stock_analysis": "Analysis of one stock: valuation, fundamentals, consensus, outlook",
    "comparison": "Comparison of several stocks",
    "macro": "Macroeconomic context: rates, inflation, central banks, growth, FX, commodities",
    "news": "What is happening in markets: news flow and its impact",
    "thesis_critique": "The user presents a trade idea, a position or a thesis to challenge",
    "general": "Any other question",
}
PERIOD_DAYS = {"6mo": 183, "2y": 731, "5y": 1827}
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
    "list: " + ", ".join(SECTORS) + "; otherwise empty."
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


class TerminalService:
    def __init__(self, tools: TerminalTools, jev: JevDecisionClient, llm: LLMProvider,
                 clock: Callable[[], datetime] = utcnow):
        self.tools, self.jev, self.llm, self.clock = tools, jev, llm, clock
        self.selector = JevUISelector(jev)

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
            agents = agents if "analyst" in agents else ["analyst", *agents]
            tickers: list[str] = []
        else:
            tickers = await self._tickers(req, intent)
        needs_financials = answers.nouls.get("needs_financial_statements", 0.0) >= FETCH_THRESHOLD
        long_history = "2y" if answers.nouls.get("needs_long_history", 0.0) >= FETCH_THRESHOLD else None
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
        facts = await asyncio.to_thread(self._facts, tickers, agents, intent, screen)

        # 3. Agents en parallèle
        for name in agents:
            yield {"type": "agent_started", "agent": name, "label": AGENTS[name].label}
        tasks = [asyncio.create_task(run_agent(AGENTS[n], self.llm, req.prompt, history, facts["agents"]))
                 for n in agents]
        results: list[AgentResult] = []
        for done in asyncio.as_completed(tasks):
            result = await done
            results.append(result)
            yield {"type": "agent_completed", "agent": result.name, "label": AGENTS[result.name].label,
                   "ok": result.error is None, "error": result.error, "seconds": round(result.seconds, 2)}

        # 4. Sélection GenUI par Jev
        candidates = self._candidates(facts, results)
        yield {"type": "ui_selecting", "candidates": len(candidates)}
        try:
            cards = await self.selector.select(req.prompt, intent, candidates)
        except Exception as exc:  # noqa: BLE001 — les faits sont prêts : on les montre dans l'ordre par défaut
            log.warning("Sélection Jev indisponible, cartes par défaut : %r", exc)
            cards = candidates
        # Le tableau du screening est la réponse : réduit, il perdrait la moitié de ses colonnes.
        cards = [c.model_copy(update={"density": "expanded"}) if isinstance(c, DropScreenCard) else c for c in cards]
        # 5. Validation stricte (depuis le JSON : une copie modifiée n'échappe pas au schéma) et envoi
        for card in cards:
            yield {"type": "card_ready", "card": dump_card(validate_card(dump_card(card)))}

        async for event in self._reply(req, intent, results, cards):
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
        }
        for name, spec in AGENTS.items():
            questions[f"needs_{name}"] = Noul(instructions=spec.routing)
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
        fallback = {"macro": "economist", "news": "economist", "thesis_critique": "trader_mentor"}
        return [fallback.get(intent, "analyst")]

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

    def _facts(self, tickers: list[str], agents: list[str], intent: str,
               screen: DropScreen | None = None) -> dict[str, Any]:
        """Lit les outils (bloquant : appelé dans un thread). `agents` : version JSON transmise aux agents."""
        stocks = self.tools.compare_stocks(tickers)
        peers = None
        if len(stocks) == 1 and stocks[0].row.sector:
            peers = self.tools.run_screener_query(ScreenerQuery(
                criteria=[ListCriterion(kind="list", field="sector", values=[stocks[0].row.sector])], limit=6))
        financials = [f for t in tickers if (f := self.tools.get_financials(t)) is not None]
        risk = [self.tools.compute_risk_metrics(t) for t in tickers]
        histories = {t: self.tools.price_history(t) for t in tickers}
        want_macro = intent == "macro" or "economist" in agents or "trader_mentor" in agents
        macro = self.tools.get_macro_snapshot() if want_macro else None
        news = self.tools.get_relevant_news(tickers or [r.ticker for r in (screen.rows if screen else [])])

        def js(value: Any) -> Any:
            return value.model_dump(mode="json", by_alias=True, exclude_none=True) if isinstance(value, BaseModel) else value

        return {
            "stocks": stocks, "peers": peers, "financials": financials, "risk": risk, "histories": histories,
            "macro": macro, "news": news, "screen": screen,
            "agents": {
                "stocks": [js(s.model_copy(update={"history": []})) for s in stocks],
                "peers": [js(p) for p in peers.stocks if p.ticker not in tickers] if peers else [],
                "financials": [js(f) for f in financials],
                "risk": [js(r) for r in risk],
                "macro": js(macro),
                "news": [js(i.model_copy(update={"tickers": []})) for i in news.items],
                "screen": js(screen),
            },
            "screen_rows": self.tools.stock_rows([r.ticker for r in screen.rows]) if screen else {},
        }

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
            extra = [p for p in (peers.stocks if peers else []) if p.ticker not in tickers][:3]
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
        cards.extend(self._opinion_cards(results, tickers or self._basket(results, screened) or screened[:5]))
        return cards

    @staticmethod
    def _basket(results: list[AgentResult], screened: list[str]) -> list[str]:
        """Panier de l'Analyst, réduit aux valeurs réellement issues du screening."""
        basket = next((r.output.basket for r in results if r.name == "analyst" and isinstance(r.output, ThesisOutput)), [])
        return [t for t in dict.fromkeys(basket) if t in screened]

    def _screen_card(self, screen: DropScreen, results: list[AgentResult],
                     metrics: dict[str, ScreenerStock]) -> DropScreenCard:
        """Résultats du screening, panier de l'Analyst en tête."""
        basket = self._basket(results, [r.ticker for r in screen.rows])
        rows = sorted(screen.rows, key=lambda r: basket.index(r.ticker) if r.ticker in basket else len(basket))
        rows = rows[:MAX_SCREEN_CARD_ROWS]
        fields = set(DropScreenRowOut.model_fields) - {"in_basket"}
        return DropScreenCard(
            id="screen-drops", title="Baisses à fondamentaux intacts", subjects=[r.ticker for r in rows],
            provenance=screen.provenance, period=screen.period, criteria=screen.criteria,
            scope_count=screen.scope_count, match_count=screen.match_count,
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
            lines=[StatementLine(**line.model_dump()) for line in f.lines])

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

    def _opinion_cards(self, results: list[AgentResult], tickers: list[str]) -> list[TerminalCard]:
        now = self.clock()
        cards: list[TerminalCard] = []
        for r in results:
            if r.output is None:
                continue
            prov = Provenance(sources=[f"ia:{r.name}"], as_of=now)
            subject = tickers or ["macro"]
            if isinstance(r.output, ThesisOutput):
                cards.append(ThesisSynthesisCard(
                    id=slug(r.name, *subject), title=f"Synthèse {AGENTS[r.name].label}", agent=r.name,
                    subjects=subject, provenance=prov, headline=r.output.headline, stance=r.output.stance,
                    points=r.output.points[:6] or [r.output.headline], risks=r.output.risks[:5]))
            elif isinstance(r.output, MentorOutput):
                cards.append(MentorCritiqueCard(
                    id=slug("mentor", *subject), title="Critique du Trader Mentor", subjects=subject, provenance=prov,
                    headline=r.output.headline, strengths=r.output.strengths[:5], biases=r.output.biases[:5],
                    invalidation_criteria=r.output.invalidation_criteria[:5] or ["Non précisé par l'agent"],
                    risk_reward=r.output.risk_reward))
        return cards

    # --- Réponse --------------------------------------------------------------------------

    async def _reply(self, req: TerminalStreamRequest, intent: str, results: list[AgentResult],
                     cards: list[TerminalCard]) -> AsyncIterator[Event]:
        """Réponse courte de l'Orchestrator (modèle léger, en flux) qui renvoie aux cartes affichées."""
        summary = {
            "intent": intent,
            "cards": [c.title for c in cards],
            "agents": {r.name: r.output.model_dump() if r.output else {"error": r.error} for r in results},
        }
        system = ("Tu es l'Orchestrator d'un terminal d'analyse. En 2 à 4 phrases, en français et sans markdown, "
                  "réponds à la demande en t'appuyant sur les synthèses des agents et renvoie aux cartes affichées. "
                  "Ne cite aucun chiffre : les chiffres vérifiés sont dans les cartes.")
        try:
            async for text in self.llm.stream_text("fast", system, f"DEMANDE :\n{req.prompt}\n\nTRAVAIL :\n"
                                                   f"{json.dumps(summary, ensure_ascii=False, default=str)}"):
                yield {"type": "message_delta", "text": text}
        except Exception as exc:  # noqa: BLE001 — les cartes sont déjà là
            log.warning("Réponse de l'Orchestrator indisponible : %r", exc)
            yield {"type": "message_delta", "text": f"Cartes prêtes : {', '.join(c.title for c in cards)}."}
