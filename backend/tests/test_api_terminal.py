"""Endpoints du Terminal : statut, flux SSE et vues sauvegardées (spec ai-terminal).

Clients IA rejoués : aucun appel réseau, aucune clé nécessaire."""
import json
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.ai_clients import AISettings, ReplayJevClient, ReplayLLMClient
from app.cache import Cache
from app.main import create_app
from app.refresh import Refresher
from app.terminal_service import TerminalService
from app.models import Provenance
from app.terminal_tools import DropScreen, DropScreenParams, DropScreenRow, TerminalTools, drop_criteria
from app.terminal_ui import FundamentalsRow, FundamentalsTableCard, dump_card
from app.visual_grammar import parse_spec
from app.visual_library import VisualLibrary
from tests.conftest import FakeFetch, make_universe
from app.source_yahoo import normalize_financials
from tests.test_terminal_tools import FINANCIALS, FakeYahoo

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
ANALYST = {"headline": "Lecture équilibrée", "stance": "neutral", "points": ["NVDA : prime face aux pairs"],
           "risks": ["Valorisation"]}
STRATEGIST = {"headline": "Désinflation lente", "stance": "neutral", "points": ["Ralentissement", "Surpondérer Europe"],
              "risks": ["Inflation"]}
TECHNICAL = {"headline": "Tendance haussière", "stance": "bullish", "points": ["Support 120,50", "Invalidation 112"],
             "risks": ["RSI élevé", "Volatilité", "Résultats"]}
OUTPUTS = {"AnalystOutput": ANALYST, "StrategistOutput": STRATEGIST, "TechnicalOutput": TECHNICAL}


def parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append({"type": lines["event"], **json.loads(lines["data"])})
    return events


# Appels de lecture de la demande face à un canvas : canvas, screening et panier, produit structuré.
READING_CALLS = ["CanvasReading", "ScreenReading", "ProductReading"]


def reading_parts(reading: dict) -> dict:
    """Sorties rejouées des trois lectures, à partir de la lecture fusionnée (`RequestReading`) que décrit un test :
    la modification d'un produit affiché passe dans la partie produit."""
    edits = reading.get("edits", [])
    product_edits = [e for e in edits if e.get("product") or e.get("product_solve")]
    canvas = {"edits": [e for e in edits if e not in product_edits]}
    if "needs_new_analysis" in reading:
        canvas["needs_new_analysis"] = reading["needs_new_analysis"]
    product = {k: reading[k] for k in ("product_params", "product_solve", "details") if k in reading}
    if product_edits:
        product["product_edit"] = product_edits[0]
    return {"CanvasReading": canvas, "ProductReading": product,
            "ScreenReading": {k: reading[k] for k in ("wants_screen", "params", "basket_params") if k in reading}}


@pytest.fixture
def make_client(tmp_path, base_quote):
    def build(jev=None, llm=None, settings=None, refresh=True, terminal=True, tickers=None):
        universe = make_universe(tickers or ["AAPL", "MSFT", "NVDA", "AMD", "ASML"])
        cache = Cache(tmp_path / "c.sqlite3")
        fetch = FakeFetch(base_quote)
        refresher = Refresher(universe, cache, fetch=fetch, sleep=lambda _: None, clock=lambda: NOW)
        if refresh:
            refresher.refresh_now("us")
        yahoo = FakeYahoo()
        tools = TerminalTools(universe, cache, refresher, fetch_financials=yahoo.financials,
                              fetch_history=yahoo.history, sleep=lambda _: None, clock=lambda: NOW)
        llm = llm or ReplayLLMClient({**OUTPUTS, "TickerExtraction": {"tickers": [], "companies": []}},
                                     reply=["Voici ", "l'analyse."])
        service = TerminalService(tools, jev or ReplayJevClient({"include_*": 0.9}), llm, clock=lambda: NOW)
        app = create_app(universe, cache, refresher=refresher, clock=lambda: NOW, ai_settings=settings or AISettings(),
                         terminal=service if terminal else None)
        client = TestClient(app)
        client.yahoo, client.fetch, client.llm, client.cache = yahoo, fetch, llm, cache
        return client

    return build


def stream(client, prompt, **body):
    r = client.post("/api/terminal/stream", json={"prompt": prompt, **body})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    return parse_sse(r.text)


def types(events):
    return [e["type"] for e in events]


def ready_cards(events):
    return [e["card"] for e in events if e["type"] == "card_ready"]


# --- Statut ---------------------------------------------------------------------------------

def test_status_with_keys_does_not_leak_secrets(make_client):
    # Scénario « Clés configurées dans .env ».
    settings = AISettings(anthropic_api_key="sk-ant-secret", typesafe_api_key="ts-secret", system_one="jev")
    client = make_client(settings=settings, terminal=False)
    r = client.get("/api/terminal/status")
    body = r.json()
    assert body["anthropicConfigured"] is True and body["jevConfigured"] is True and body["ready"] is True
    assert body["reasoningModel"] == "claude-sonnet-5-5" and body["fastModel"] == "claude-haiku-5-5"
    assert "secret" not in r.text


def test_status_without_keys(make_client):
    body = make_client(settings=AISettings(system_one="jev"), terminal=False).get("/api/terminal/status").json()
    assert (body["anthropicConfigured"], body["jevConfigured"], body["ready"]) == (False, False, False)


def test_missing_key_returns_explicit_error_event(make_client):
    # Scénario « Clé manquante au lancement d'une requête ».
    events = stream(make_client(settings=AISettings(typesafe_api_key="ts"), terminal=False), "Analyse AAPL")
    assert types(events) == ["error"]
    assert events[0]["variable"] == "ANTHROPIC_API_KEY" and "ANTHROPIC_API_KEY" in events[0]["message"]


# --- Flux ------------------------------------------------------------------------------------

def test_multi_agent_request(make_client):
    # Scénario « Requête multi-agents » et « Retour progressif avant la fin de l'analyse ».
    jev = ReplayJevClient({"intent": "comparison", "needs_financial_analyst": 0.9, "needs_market_strategist": 0.8,
                           "needs_technical_analyst": 0.85, "include_*": 0.9, "priority_*": 2})
    client = make_client(jev=jev)
    events = stream(client, "Compare NVDA et AMD compte tenu des taux US actuels, et dis-moi où en sont leurs graphiques")
    t = types(events)
    assert t[:2] == ["routing", "routing"] and t[-1] == "done"
    decided = events[1]
    assert decided["intent"] == "comparison" and decided["tickers"] == ["NVDA", "AMD"]
    assert sorted(decided["agents"]) == ["financial_analyst", "market_strategist", "technical_analyst"]
    # Télémétrie avant les cartes : agents lancés, terminés, sélection, puis cartes, puis réponse.
    assert t.count("agent_started") == 3 and t.count("agent_completed") == 3
    assert t.index("agent_completed") < t.index("ui_selecting") < t.index("card_ready") < t.index("message_delta")
    cards = ready_cards(events)
    kinds = {c["type"]: c["epistemicKind"] for c in cards}
    assert kinds["ThesisSynthesisCard"] == "opinion" and "MentorCritiqueCard" not in kinds
    assert kinds["FundamentalsTableCard"] == kinds["MarketBreadthCard"] == kinds["TechnicalSnapshotCard"] == "facts"
    opinions = {c["agent"]: c for c in cards if c["type"] == "ThesisSynthesisCard"}
    assert set(opinions) == {"market_strategist", "financial_analyst", "technical_analyst"}
    # Synthèses succinctes : des points, deux risques au plus, aucune rubrique hors DCF.
    assert all(o["sections"] == [] for o in opinions.values())
    assert opinions["market_strategist"]["points"] == ["Ralentissement", "Surpondérer Europe"]
    assert opinions["technical_analyst"]["risks"] == ["RSI élevé", "Volatilité"]
    # Tableaux limités aux valeurs citées : ni pair ni valeur de plus.
    assert [r["ticker"] for r in next(c for c in cards if c["type"] == "FundamentalsTableCard")["rows"]] == ["NVDA", "AMD"]
    assert [r["ticker"] for r in next(c for c in cards if c["type"] == "TechnicalSnapshotCard")["rows"]] == ["NVDA", "AMD"]
    # Le Technical Analyst demande l'historique 2 ans de chaque valeur.
    assert decided["fetch"] is True
    # Historiques 2 ans pour le Technical Analyst, états financiers pour le DCF du Financial Analyst.
    assert sorted(client.yahoo.calls) == ["financials:AMD", "financials:NVDA", "history:AMD:2y", "history:NVDA:2y"]
    assert "".join(e["text"] for e in events if e["type"] == "message_delta") == "Voici l'analyse."
    assert events[-1]["cardIds"] == [c["id"] for c in cards]


def test_single_agent_request(make_client):
    # Scénario « Requête ciblée mono-agent ».
    jev = ReplayJevClient({"intent": "macro", "needs_market_strategist": 0.92, "needs_financial_analyst": 0.1,
                           "needs_technical_analyst": 0.05, "include_*": 0.9})
    client = make_client(jev=jev)
    events = stream(client, "Résume l'inflation US et la pente des taux")
    assert [e["agent"] for e in events if e["type"] == "agent_started"] == ["market_strategist"]
    assert [c[1] for c in client.llm.calls if c[0] == "reasoning"] == ["StrategistOutput"]
    strategist_prompt = next(p for tier, name, p in client.llm.calls if name == "StrategistOutput")
    assert '"breadth"' in strategist_prompt and '"macro"' in strategist_prompt
    cards = ready_cards(events)
    thesis = next(c for c in cards if c["type"] == "ThesisSynthesisCard")
    assert thesis["agent"] == "market_strategist" and thesis["subjects"] == ["macro"]
    breadth = next(c for c in cards if c["type"] == "MarketBreadthCard")
    assert [m["key"] for m in breadth["markets"]] == ["us"]


def test_metrics_are_traceable_to_tools(make_client, base_quote):
    # Scénario « Traçabilité d'une métrique » : le P/E affiché est celui de l'outil, avec sa provenance.
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9, "include_*": 0.9}))
    kpi = next(c for c in ready_cards(stream(client, "Valorisation de MSFT ?")) if c["type"] == "KpiStripCard")
    pe = next(i for i in kpi["items"] if i["label"] == "P/E")
    assert pe["value"] == base_quote.pe
    assert kpi["provenance"]["asOf"].startswith("2026-11-27T12:00") and kpi["provenance"]["sources"]
    assert kpi["provenance"]["stale"] is False


def test_cached_data_triggers_no_fetch(make_client):
    # Scénario « Données déjà en cache ».
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9}))
    # États financiers d'AAPL déjà en cache (le Financial Analyst les lit pour le DCF).
    client.cache.write_on_demand("financials:AAPL", "financials", normalize_financials(FINANCIALS), NOW)
    before = sum(client.fetch.calls.values())
    events = stream(client, "Analyse AAPL")
    assert "data_fetching" not in types(events)
    assert sum(client.fetch.calls.values()) == before and client.yahoo.calls == []


def test_on_demand_fetch_feeds_statements_card(make_client):
    # Scénario « Fetch à la demande déclenché ».
    jev = ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9, "needs_financial_statements": 0.9,
                           "include_*": 0.9})
    client = make_client(jev=jev)
    events = stream(client, "Évolution de la marge et du bilan d'AAPL sur 4 ans")
    fetching = [e for e in events if e["type"] == "data_fetching"]
    assert [(e["key"], e["status"]) for e in fetching] == [("financials:AAPL", "started"), ("financials:AAPL", "done")]
    card = next(c for c in ready_cards(events) if c["type"] == "FinancialStatementsCard")
    assert card["provenance"]["asOf"].startswith("2026-11-27") and len(card["periods"]) == 4
    assert client.yahoo.calls == ["financials:AAPL"]


def test_unpinned_off_topic_cards_are_pruned(make_client):
    # Scénario « Élagage automatique sur changement de sujet ».
    jev = ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9, "keep_card_*": 0.1, "include_*": 0.9})
    client = make_client(jev=jev)
    cards = [
        {"id": "macro-context", "type": "MacroContextCard", "title": "Contexte macro", "pinned": True,
         "subjects": ["macro"]},
        {"id": "fundamentals-aapl", "type": "FundamentalsTableCard", "title": "Fondamentaux", "pinned": False,
         "subjects": ["AAPL"]},
    ]
    events = stream(client, "Analyse maintenant ASML et sa croissance", cards=cards,
                    history=[{"role": "user", "content": "Analyse AAPL"}])
    assert [e["cardId"] for e in events if e["type"] == "card_pruned"] == ["fundamentals-aapl"]
    # Jev n'est pas interrogé sur la carte épinglée.
    assert "keep_card_macro-context" not in jev.calls[0][1]
    assert all("ASML" in c["subjects"] for c in ready_cards(events) if c["type"] != "NewsImpactCard")


def test_routing_knows_the_structurer_and_the_basket_intent(make_client):
    # Scénarios « Panier plutôt que comparaison » : le profil structureur est dans l'état, `basket` est proposé.
    jev = ReplayJevClient({"intent": "comparison", "needs_financial_analyst": 0.9, "include_*": 0.9,
                           "keep_card_*": 0.9})
    cards = [{"id": "basket-1", "type": "BasketCard", "title": "Panier", "subjects": ["ASML", "SAP.DE"]},
             {"id": "visual-corr", "type": "AgentVisualCard", "title": "Corrélations du panier",
              "subjects": ["ASML", "SAP.DE"], "content": {"basketId": "basket-1"}},
             {"id": "fundamentals-aapl", "type": "FundamentalsTableCard", "title": "Fondamentaux", "subjects": ["AAPL"]}]
    stream(make_client(jev=jev), "Compare NVDA et AMD sur la valorisation", cards=cards)
    state, questions = jev.calls[0]
    assert json.loads(state)["userProfile"].startswith("Structurer")
    criteria = questions["intent"].criteria
    assert "basket" in criteria and "without building a basket" in criteria["comparison"]
    assert "as long as the conversation is about this basket" in questions["keep_card_basket-1"].instructions
    assert "about this basket" in questions["keep_card_visual-corr"].instructions
    assert "about this basket" not in questions["keep_card_fundamentals-aapl"].instructions
    selection = next(s for s, q in jev.calls if any(k.startswith("include_") for k in q))
    assert "userProfile" in json.loads(selection)


def test_context_from_gateway_preloads_ticker(make_client):
    # Scénario « Ouverture depuis une fiche valeur » : le ticker vient du contexte, pas du prompt.
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9}))
    events = stream(client, "Analyse cette valeur", context={"source": "stock", "tickers": ["NVDA"]})
    assert events[1]["tickers"] == ["NVDA"]


def test_agent_failure_does_not_stop_the_turn(make_client):
    # Scénario « Échec d'un spécialiste ».
    llm = ReplayLLMClient({"AnalystOutput": RuntimeError("panne"), "TechnicalOutput": TECHNICAL})
    client = make_client(jev=ReplayJevClient({"needs_financial_analyst": 0.9, "needs_technical_analyst": 0.9,
                                              "include_*": 0.9}), llm=llm)
    events = stream(client, "Je pense acheter NVDA, bonne idée ?")
    done = {e["agent"]: e for e in events if e["type"] == "agent_completed"}
    assert done["financial_analyst"]["ok"] is False and done["financial_analyst"]["error"] == "Erreur inattendue du Terminal."
    assert done["technical_analyst"]["ok"] is True and types(events)[-1] == "done"
    assert [c["agent"] for c in ready_cards(events) if c["type"] == "ThesisSynthesisCard"] == ["technical_analyst"]


# --- Vues sauvegardées ------------------------------------------------------------------------

def test_views_crud(make_client):
    # Scénario « Sauvegarde et réouverture d'une vue ».
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9, "include_*": 0.9}))
    events = stream(client, "Analyse ASML")
    cards = ready_cards(events)
    cards[0]["pinned"] = True
    messages = [{"role": "user", "content": "Analyse ASML"}, {"role": "assistant", "content": "Voici l'analyse."}]

    r = client.post("/api/terminal/views", json={"title": "Thèse Semis EU", "messages": messages, "cards": cards})
    assert r.status_code == 201
    view = r.json()
    assert client.get("/api/terminal/views").json() == [
        {k: view[k] for k in ("id", "title", "createdAt", "updatedAt")}]

    reopened = client.get(f"/api/terminal/views/{view['id']}").json()
    assert reopened["messages"] == messages and reopened["cards"] == cards
    assert reopened["cards"][0]["pinned"] is True

    renamed = client.patch(f"/api/terminal/views/{view['id']}", json={"title": "Semis Europe"}).json()
    assert renamed["title"] == "Semis Europe" and renamed["cards"] == cards

    assert client.delete(f"/api/terminal/views/{view['id']}").status_code == 204
    assert client.get(f"/api/terminal/views/{view['id']}").status_code == 404
    assert client.delete(f"/api/terminal/views/{view['id']}").status_code == 404


def test_views_reject_cards_outside_catalogue(make_client):
    client = make_client()
    bad = {"title": "x", "cards": [{"type": "HtmlCard", "id": "x", "title": "x", "html": "<b>"}]}
    assert client.post("/api/terminal/views", json=bad).status_code == 422


# --- Laya (System One local) -----------------------------------------------------------------

def _laya(handler):
    import httpx

    from app.ai_clients import LayaClient
    return LayaClient("http://127.0.0.1:8001", transport=httpx.MockTransport(handler))


def test_status_reports_laya_and_whether_it_answers(make_client):
    import httpx

    settings = AISettings(anthropic_api_key="sk-ant", system_one="laya")
    up = make_client(settings=settings, jev=_laya(lambda r: httpx.Response(200, json=[]))).get("/api/terminal/status").json()
    assert (up["systemOne"], up["jevModel"], up["layaUrl"]) == ("laya", "multilingual", "http://127.0.0.1:8001")
    assert up["jevConfigured"] is True and up["ready"] is True

    def refused(_):
        raise httpx.ConnectError("refused")
    down = make_client(settings=settings, jev=_laya(refused)).get("/api/terminal/status").json()
    assert down["jevConfigured"] is False and down["ready"] is False


def test_laya_down_gives_a_readable_error_event(make_client):
    import httpx

    def refused(_):
        raise httpx.ConnectError("refused")
    events = stream(make_client(jev=_laya(refused)), "Résume l'inflation US")
    assert types(events) == ["routing", "error"]
    assert "laya-serve" in events[-1]["message"] and "variable" not in events[-1]


# --- Screening des baisses ---------------------------------------------------------------------

def _screen(params: DropScreenParams) -> DropScreen:
    rows = [DropScreenRow(ticker=t, name=f"{t} Corp", market="us", sector="Technology", perf=p, sector_median=-8.0,
                          market_median=-2.0, revenue_growth=10.0, earnings_growth=15.0, operating_margin=30.0,
                          pe=30.0, forward_pe=24.0, upside_pct=35.0, recommendation_label="buy")
            for t, p in (("AMD", -31.0), ("NVDA", -24.0), ("MSFT", -12.0))]
    return DropScreen(period=params.period, criteria=drop_criteria(params), scope_count=5, match_count=3,
                      count=params.count, rows=rows, provenance=Provenance(sources=["yahoo:cotation"], as_of=NOW))


def test_drop_screen_request_screens_the_universe(make_client, monkeypatch):
    seen: list[DropScreenParams] = []
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: seen.append(params) or _screen(params))
    llm = ReplayLLMClient({
        "AnalystOutput": {**ANALYST, "basket": ["MSFT", "AMD", "INVENTÉ"]}, "StrategistOutput": STRATEGIST,
        **reading_parts({"wants_screen": True, "params": {"period": "1m", "minDrop": 15, "markets": ["us"]}}),
    })
    # Laya hésite (intention « comparison ») : la lecture du modèle léger décide du screening.
    jev = ReplayJevClient({"intent": "comparison", "needs_market_strategist": 0.8, "include_*": 0.9})
    client = make_client(jev=jev, llm=llm)
    events = stream(client, "Give me a basket of stocks that went down in price without any economic justification")

    decided = events[1]
    assert decided["intent"] == "drop_screen" and decided["tickers"] == []
    assert decided["agents"] == ["financial_analyst", "market_strategist"]  # le Financial Analyst est toujours là
    fetching = [(e["key"], e["status"]) for e in events if e["type"] == "data_fetching"]
    # Screening, puis 1 an de clôtures des valeurs du panier, une fois celui-ci retenu.
    assert fetching == [("screen", "started"), ("screen", "done"),
                        ("history_long:MSFT:1y", "started"), ("history_long:MSFT:1y", "done"),
                        ("history_long:AMD:1y", "started"), ("history_long:AMD:1y", "done")]
    assert sorted(client.yahoo.calls) == ["history:AMD:1y", "history:MSFT:1y"]
    assert seen == [DropScreenParams(period="1m", min_drop=15, markets=["us"])]
    # Le Financial Analyst reçoit le screening, et le nombre demandé, dans ses FAITS.
    analyst_prompt = next(p for tier, name, p in client.llm.calls if name == "AnalystOutput" and '"screen"' in p)
    assert '"sectorMedian": -8.0' in analyst_prompt and '"count": 5' in analyst_prompt

    cards = ready_cards(events)
    table = next(c for c in cards if c["type"] == "DropScreenCard")
    # Seul le panier du Financial Analyst est affiché, tickers inventés ignorés.
    assert [(r["ticker"], r["inBasket"]) for r in table["rows"]] == [("MSFT", True), ("AMD", True)]
    assert table["selectedCount"] == 2
    assert table["criteria"][0] == "Baisse d'au moins 15\u00a0% sur 1 mois" and table["matchCount"] == 3
    assert table["density"] == "expanded"  # le tableau est la réponse, quelle que soit la densité choisie
    assert table["columns"][:2] == ["sector", "marketCapEur"]  # capitalisation des valeurs recommandées
    assert decided["fetch"] is False
    thesis = next(c for c in cards if c["type"] == "ThesisSynthesisCard" and c["agent"] == "financial_analyst")
    assert thesis["subjects"] == ["MSFT", "AMD"]


def test_drop_screen_uses_default_parameters(make_client, monkeypatch):
    seen: list[DropScreenParams] = []
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: seen.append(params) or _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": ANALYST, **reading_parts({"wants_screen": True})})
    client = make_client(jev=ReplayJevClient({"intent": "general", "include_*": 0.9}), llm=llm)
    events = stream(client, "Actions en baisse sans raison ?")
    assert events[1]["intent"] == "drop_screen" and seen == [DropScreenParams()]
    assert any(c["type"] == "DropScreenCard" for c in ready_cards(events))


def test_other_requests_are_not_screened(make_client, monkeypatch):
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: pytest.fail("pas de screening"))
    llm = ReplayLLMClient({"AnalystOutput": ANALYST, **reading_parts({"wants_screen": False})})
    client = make_client(jev=ReplayJevClient({"intent": "macro", "include_*": 0.9}), llm=llm)
    events = stream(client, "Quel est l'impact de la hausse des taux sur les marchés ?")
    assert events[1]["intent"] == "macro"
    assert [name for _, name, _ in llm.calls].count("ScreenReading") == 1


def test_named_stock_is_analysed_not_screened(make_client, monkeypatch):
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: pytest.fail("pas de screening"))
    llm = ReplayLLMClient({"AnalystOutput": ANALYST, **reading_parts({"wants_screen": True})})
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "include_*": 0.9}), llm=llm)
    events = stream(client, "Pourquoi NVDA a-t-elle baissé sans raison ?")
    assert events[1]["intent"] == "stock_analysis" and events[1]["tickers"] == ["NVDA"]
    # Une valeur citée : le modèle léger n'est même pas interrogé sur le screening.
    assert not any(name.endswith("Reading") for _, name, _ in llm.calls)
    assert not any(c["type"] == "DropScreenCard" for c in ready_cards(events))


# --- Modification du canvas ----------------------------------------------------------------------

def _canvas_table():
    card = FundamentalsTableCard(
        id="fundamentals-aapl-msft", title="Fondamentaux", subjects=["AAPL", "MSFT"],
        provenance=Provenance(sources=["yahoo:fiche"], as_of=NOW),
        rows=[FundamentalsRow(ticker="AAPL", name="AAPL Corp", pe=30.0), FundamentalsRow(ticker="MSFT", name="MSFT Corp")])
    content = dump_card(card)
    return {"id": card.id, "type": card.type, "title": card.title, "pinned": False, "subjects": card.subjects,
            "content": content}


def test_edit_request_changes_the_table_in_place(make_client):
    reading = {"edits": [{"card_id": "fundamentals-aapl-msft", "remove_rows": ["MSFT"], "add_rows": ["Nvda Corp"],
                          "add_columns": ["beta"]}], "needs_new_analysis": False}
    llm = ReplayLLMClient({**reading_parts(reading)})
    # Laya voudrait élaguer les cartes : un tour de modification n'élague rien.
    client = make_client(jev=ReplayJevClient({"intent": "general", "keep_card_*": 0.1}), llm=llm)
    other = {"id": "macro-context", "type": "MacroContextCard", "title": "Contexte macro", "subjects": ["macro"]}
    events = stream(client, "Retire MSFT du tableau, ajoute Nvidia et la colonne bêta",
                    cards=[_canvas_table(), other])

    assert types(events) == ["routing", "routing", "card_ready", "message_delta", "done"]
    assert events[1]["intent"] == "canvas_edit" and events[1]["agents"] == []
    card = events[2]["card"]
    assert card["id"] == "fundamentals-aapl-msft"  # même identifiant : remplacée sur place
    assert [r["ticker"] for r in card["rows"]] == ["AAPL", "NVDA"] and card["columns"][-1] == "beta"
    assert events[3]["text"] == "« Fondamentaux » : MSFT retiré, NVDA ajouté, colonne « Bêta » ajoutée."
    assert events[4]["cardIds"] == ["fundamentals-aapl-msft"]
    assert [name for _, name, _ in llm.calls] == READING_CALLS  # ni agent, ni réponse rédigée


def test_edit_and_new_analysis_in_one_request(make_client):
    reading = {"edits": [{"card_id": "fundamentals-aapl-msft", "remove_card": True}], "needs_new_analysis": True}
    llm = ReplayLLMClient({**reading_parts(reading), "AnalystOutput": ANALYST})
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9, "include_*": 0.9}),
                         llm=llm)
    events = stream(client, "Supprime ce tableau et analyse AMD", cards=[_canvas_table()])
    assert events[1]["intent"] == "stock_analysis" and events[1]["tickers"] == ["AMD"]
    assert {"type": "card_pruned", "cardId": "fundamentals-aapl-msft"} in events
    assert "agent_started" in types(events)


def test_drop_screen_shows_exactly_the_requested_count(make_client, monkeypatch):
    # Scénario « Panier de baisses injustifiées » : 2 demandées, le panier en propose 3, 2 sont affichées.
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": {**ANALYST, "basket": ["NVDA", "MSFT", "AMD"]},
                           **reading_parts({"wants_screen": True, "params": {"count": 2}})})
    client = make_client(jev=ReplayJevClient({"intent": "general", "include_*": 0.9}), llm=llm)
    events = stream(client, "2 valeurs qui ont baissé sans raison")
    table = next(c for c in ready_cards(events) if c["type"] == "DropScreenCard")
    assert [r["ticker"] for r in table["rows"]] == ["NVDA", "MSFT"]
    assert (table["selectedCount"], table["matchCount"]) == (2, 3)


def test_drop_screen_without_selection_shows_first_candidates(make_client, monkeypatch):
    # Scénario « Sélection indisponible ».
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": RuntimeError("panne"),
                           **reading_parts({"wants_screen": True, "params": {"count": 2}})})
    client = make_client(jev=ReplayJevClient({"intent": "general", "include_*": 0.9}), llm=llm)
    table = next(c for c in ready_cards(stream(client, "2 baisses injustifiées")) if c["type"] == "DropScreenCard")
    assert [(r["ticker"], r["inBasket"]) for r in table["rows"]] == [("AMD", False), ("NVDA", False)]


def test_drop_screen_with_fewer_candidates_than_requested(make_client, monkeypatch):
    # Scénario « Moins de candidates que demandé » : la réponse le dit.
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": {**ANALYST, "basket": ["AMD", "NVDA", "MSFT"]},
                           **reading_parts({"wants_screen": True, "params": {"count": 5}})})
    client = make_client(jev=ReplayJevClient({"intent": "general", "include_*": 0.9}), llm=llm)
    events = stream(client, "5 valeurs qui ont baissé sans raison")
    table = next(c for c in ready_cards(events) if c["type"] == "DropScreenCard")
    assert len(table["rows"]) == 3
    reply_prompt = llm.calls[-1][2]
    assert "5 valeurs demandées, mais les critères n'en retiennent que 3" in reply_prompt


# --- Spécialistes et tableaux limités (spec terminal-specialists) -------------------------------

def test_technical_intent_falls_back_to_technical_analyst(make_client):
    # Scénario « Aucun spécialiste au-dessus du seuil » et « Historique absent du cache ».
    client = make_client(jev=ReplayJevClient({"intent": "technical_analysis", "include_*": 0.9}))
    events = stream(client, "Où sont les supports de NVDA ?")
    assert events[1]["agents"] == ["technical_analyst"] and events[1]["tickers"] == ["NVDA"]
    fetching = [(e["key"], e["status"]) for e in events if e["type"] == "data_fetching"]
    assert fetching == [("history_long:NVDA:2y", "started"), ("history_long:NVDA:2y", "done")]
    t = types(events)
    assert t.index("data_fetching") < t.index("card_ready")
    tech = next(c for c in ready_cards(events) if c["type"] == "TechnicalSnapshotCard")
    assert tech["period"] == "2y" and tech["rows"][0]["sma200"] is not None


def test_single_stock_table_has_no_peers_unless_asked(make_client):
    # Scénarios « Une valeur sans demande de pairs » et « Comparaison aux pairs demandée ».
    plain = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "include_*": 0.9}))
    table = next(c for c in ready_cards(stream(plain, "Analyse les fondamentaux d'AAPL"))
                 if c["type"] == "FundamentalsTableCard")
    assert [r["ticker"] for r in table["rows"]] == ["AAPL"]

    peers = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "wants_peers": 0.9, "include_*": 0.9}))
    table = next(c for c in ready_cards(stream(peers, "AAPL face à ses pairs")) if c["type"] == "FundamentalsTableCard")
    assert table["rows"][0]["ticker"] == "AAPL" and 2 <= len(table["rows"]) <= 4


def test_five_cited_stocks_give_five_rows(make_client):
    # Scénario « Cinq valeurs citées ».
    client = make_client(jev=ReplayJevClient({"intent": "comparison", "wants_peers": 0.1, "include_*": 0.9}))
    events = stream(client, "Compare AAPL, MSFT, NVDA, AMD et ASML")
    tables = [c for c in ready_cards(events) if c["type"] == "FundamentalsTableCard"]
    assert tables and all([r["ticker"] for r in c["rows"]] == ["AAPL", "MSFT", "NVDA", "AMD", "ASML"] for c in tables)


def _agent_prompt(llm, output_name):
    return next(p for _tier, name, p in llm.calls if name == output_name)


def test_screening_runs_the_analyst_first_and_shares_the_basket(make_client, monkeypatch):
    # Scénarios « Panier transmis au Strategist » et « Strategist et screening ».
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": {**ANALYST, "basket": ["NVDA", "MSFT"]}, "StrategistOutput": STRATEGIST,
                           **reading_parts({"wants_screen": True, "params": {"count": 2}})})
    jev = ReplayJevClient({"intent": "general", "needs_market_strategist": 0.9, "include_*": 0.9})
    client = make_client(jev=jev, llm=llm)
    events = stream(client, "2 valeurs qui ont baissé sans raison")
    order = [(e["type"], e["agent"]) for e in events if e["type"] in ("agent_started", "agent_completed")]
    assert order == [("agent_started", "financial_analyst"), ("agent_completed", "financial_analyst"),
                     ("agent_started", "market_strategist"), ("agent_completed", "market_strategist")]
    strategist = _agent_prompt(llm, "StrategistOutput")
    basket = json.loads(strategist.split("FAITS :\n", 1)[1])["basket"]
    assert [r["ticker"] for r in basket] == ["NVDA", "MSFT"]
    assert "Financial Analyst : comptes, valorisation" in strategist
    assert "Market Strategist : vision descendante" in _agent_prompt(llm, "AnalystOutput")


def test_technical_analyst_reads_the_basket_history(make_client, monkeypatch):
    # Scénario « Historique du panier ».
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": {**ANALYST, "basket": ["NVDA", "MSFT"]}, "TechnicalOutput": TECHNICAL,
                           **reading_parts({"wants_screen": True, "params": {"count": 2}})})
    jev = ReplayJevClient({"intent": "general", "needs_technical_analyst": 0.9, "include_*": 0.9})
    events = stream(make_client(jev=jev, llm=llm), "2 valeurs qui ont baissé sans raison")
    technicals = json.loads(_agent_prompt(llm, "TechnicalOutput").split("FAITS :\n", 1)[1])["technicals"]
    assert [t["ticker"] for t in technicals] == ["NVDA", "MSFT"] and all(t["period"] == "1y" for t in technicals)
    snapshot = next(c for c in ready_cards(events) if c["type"] == "TechnicalSnapshotCard")
    assert snapshot["subjects"] == ["NVDA", "MSFT"] and snapshot["period"] == "1y"


def test_failed_analyst_hands_the_first_candidates_to_the_others(make_client, monkeypatch):
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": RuntimeError("panne"), "StrategistOutput": STRATEGIST,
                           **reading_parts({"wants_screen": True, "params": {"count": 2}})})
    jev = ReplayJevClient({"intent": "general", "needs_market_strategist": 0.9, "include_*": 0.9})
    stream(make_client(jev=jev, llm=llm), "2 baisses injustifiées")
    basket = json.loads(_agent_prompt(llm, "StrategistOutput").split("FAITS :\n", 1)[1])["basket"]
    assert [r["ticker"] for r in basket] == ["AMD", "NVDA"]


def test_specialists_run_in_parallel_outside_screening(make_client):
    # Scénario « Hors screening » : tous démarrent avant le premier résultat, et personne ne reçoit de panier.
    llm = ReplayLLMClient(OUTPUTS)
    jev = ReplayJevClient({"intent": "stock_analysis", "tickers": ["SAP"], "needs_market_strategist": 0.9,
                           "needs_financial_analyst": 0.9, "include_*": 0.9})
    events = stream(make_client(jev=jev, llm=llm), "Analyse SAP")
    kinds = [e["type"] for e in events if e["type"] in ("agent_started", "agent_completed")]
    assert kinds.index("agent_completed") == kinds.count("agent_started") >= 2
    assert all('"basket"' not in p for _t, name, p in llm.calls if name.endswith("Output") and name != "RequestReading")


# --- DCF (spec valuation-models) -------------------------------------------------------------

DCF_OK = {"ticker": "AAPL", "revenue_growth": [6, 6, 5, 5, 4], "growth_reason": "Historique", "fcf_margin": 25,
          "margin_reason": "Marge stable", "wacc": 9, "wacc_reason": "Bêta proche de 1", "terminal_growth": 2.5,
          "terminal_reason": "Croissance nominale"}


def test_analyst_receives_dcf_inputs_for_one_stock(make_client):
    # Scénario « Analyse d'une valeur ».
    llm = ReplayLLMClient({**OUTPUTS, "TickerExtraction": {"tickers": [], "companies": []}})
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9}), llm=llm)
    stream(client, "Analyse AAPL")
    assert client.yahoo.calls == ["financials:AAPL"]
    facts = json.loads(_agent_prompt(llm, "AnalystOutput").split("FAITS :\n", 1)[1])
    inputs = facts["dcfInputs"][0]
    assert inputs["ticker"] == "AAPL" and len(inputs["revenue"]) >= 2 and inputs["shares"] > 0


def test_no_dcf_inputs_beyond_three_stocks(make_client):
    # Scénario « Plus de 3 valeurs ».
    llm = ReplayLLMClient({**OUTPUTS, "TickerExtraction": {"tickers": [], "companies": []}})
    jev = ReplayJevClient({"intent": "comparison", "needs_financial_analyst": 0.9})
    client = make_client(jev=jev, llm=llm)
    stream(client, "Compare AAPL, MSFT, NVDA, AMD et ASML")
    assert not any(c.startswith("financials:") for c in client.yahoo.calls)
    assert '"dcfInputs"' not in _agent_prompt(llm, "AnalystOutput")


def test_out_of_bounds_assumptions_are_named(make_client):
    # Scénario « WACC trop proche de la croissance terminale ».
    bad = {**DCF_OK, "wacc": 5, "terminal_growth": 3.5}
    llm = ReplayLLMClient({**OUTPUTS, "AnalystOutput": {**ANALYST, "dcf": [bad]},
                           "TickerExtraction": {"tickers": [], "companies": []}})
    jev = ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9, "include_*": 0.9})
    events = stream(make_client(jev=jev, llm=llm), "Valeur intrinsèque d'AAPL ?")
    note = "Hypothèses hors bornes : WACC − croissance terminale < 2 points (AAPL)"
    assert note in llm.calls[-1][2]
    analyst = next(c for c in ready_cards(events) if c.get("agent") == "financial_analyst")
    assert {"label": "DCF", "items": [note]} in analyst["sections"]


# --- Visuels des spécialistes (spec agent-visuals) -------------------------------------------

PE_BARS = {"purpose": "Trailing P/E of the stocks discussed.",
           "spec": {"kind": "bar", "title": "P/E des valeurs", "dataset": "stocks", "series": [{"field": "pe"}]}}


@pytest.fixture
def priced(monkeypatch):
    """Lignes avec un P/E prévisionnel (absent de la cotation de test), pour le quadrant croissance / valorisation."""
    compare = TerminalTools.compare_stocks
    monkeypatch.setattr(TerminalTools, "compare_stocks", lambda self, tickers: [
        s.model_copy(update={"row": s.row.model_copy(update={"forward_pe": 20.0 + i})})
        for i, s in enumerate(compare(self, tickers))])


def visuals(events):
    return [c for c in ready_cards(events) if c["type"] == "AgentVisualCard"]


def visual_questions(jev):
    return [set(q) for _state, q in jev.calls if "new_visual" in q]


def test_dcf_request_shows_one_opinion_visual(make_client):
    # Scénarios « DCF demandé » et « DCF » (carte d'opinion).
    llm = ReplayLLMClient({**OUTPUTS, "AnalystOutput": {**ANALYST, "dcf": [DCF_OK]},
                           "TickerExtraction": {"tickers": [], "companies": []}})
    jev = ReplayJevClient({"intent": "stock_analysis", "needs_financial_analyst": 0.9, "include_*": 0.9,
                           "show_fa-dcf-bridge": 0.9, "show_fa-dcf-sensitivity": 0.8})
    events = stream(make_client(jev=jev, llm=llm), "Quelle valeur intrinsèque pour AAPL ?")
    shown = visuals(events)
    assert [c["templateId"] for c in shown] == ["fa-dcf-bridge"]  # un seul visuel par spécialiste
    assert all(c["epistemicKind"] == "opinion" and c["agent"] == "financial_analyst" for c in shown)
    assert shown[0]["title"] == "Pont de valorisation DCF · AAPL" and shown[0]["visual"]["spec"]["kind"] == "waterfall"
    assert "visual_building" not in types(events) and "VisualTemplateDraft" not in [c[1] for c in llm.calls]


def test_strategist_quadrant_is_a_facts_visual(make_client, priced):
    # Scénario « Quadrant de faits ».
    jev = ReplayJevClient({"intent": "comparison", "needs_market_strategist": 0.9, "needs_financial_analyst": 0.1,
                           "include_*": 0.9, "show_ms-growth-value": 0.9})
    events = stream(make_client(jev=jev), "Compare AAPL, MSFT et NVDA")
    card = next(c for c in visuals(events) if c["templateId"] == "ms-growth-value")
    assert card["epistemicKind"] == "facts" and card["agent"] == "market_strategist"
    assert card["templateStatus"] == "builtin" and len(card["visual"]["points"]) == 3
    # Après les tableaux de valeurs.
    ids = [c["id"] for c in ready_cards(events)]
    table = next(c["id"] for c in ready_cards(events) if c["type"] == "FundamentalsTableCard")
    assert ids.index(table) < ids.index(card["id"])


def test_drafts_are_never_asked_about(make_client):
    # Scénario « Brouillons ignorés ».
    jev = ReplayJevClient({"intent": "macro", "needs_market_strategist": 0.9, "include_*": 0.9})
    client = make_client(jev=jev)
    draft = VisualLibrary(client.cache, lambda: NOW).add_draft(
        "market_strategist", "Brouillon", "Draft.", parse_spec(PE_BARS["spec"]))
    stream(client, "Europe ou US, quels secteurs ?")
    [questions] = visual_questions(jev)
    assert f"show_{draft.id}" not in questions and "show_ms-sector-rotation" in questions


def test_new_visual_is_built_and_stored_as_draft(make_client):
    # Scénarios « Visuel nouveau » et « Visuel lent » : la carte de chargement précède le visuel, de même identifiant.
    llm = ReplayLLMClient({**OUTPUTS, "VisualTemplateDraft": PE_BARS,
                           "TickerExtraction": {"tickers": [], "companies": []}})
    jev = ReplayJevClient({"intent": "comparison", "needs_market_strategist": 0.9, "needs_financial_analyst": 0.1,
                           "include_*": 0.9, "new_visual": 0.9})
    client = make_client(jev=jev, llm=llm)
    events = stream(client, "Montre le P/E d'AAPL, MSFT et NVDA")
    building = next(e for e in events if e["type"] == "visual_building")
    assert building["agent"] == "market_strategist" and building["label"] == "Market Strategist"
    t = types(events)
    first_card, built = t.index("card_ready"), ready_cards(events)[-1]
    assert first_card > t.index("visual_building") and built["id"] == building["buildId"]
    assert built["templateStatus"] == "draft" and built["epistemicKind"] == "facts"
    stored = VisualLibrary(client.cache, lambda: NOW).get(built["templateId"])
    assert stored.status == "draft" and stored.title == "P/E des valeurs"
    assert t[-1] == "done" and building["buildId"] in events[-1]["cardIds"]


def test_best_ranked_visual_is_shown_without_being_asked(make_client, priced):
    # Scénario « Demande sans graphique » : aucun modèle n'atteint 0,5, le mieux classé qui a des données est
    # montré quand même (les performances de marché manquent dans les données de test : la rotation n'en a pas).
    jev = ReplayJevClient({"intent": "comparison", "needs_market_strategist": 0.9, "needs_financial_analyst": 0.1,
                           "include_*": 0.9, "show_ms-sector-rotation": 0.4, "show_ms-growth-value": 0.3})
    events = stream(make_client(jev=jev), "Compare AAPL, MSFT et NVDA")
    assert [c["templateId"] for c in visuals(events)] == ["ms-growth-value"]


def test_one_visual_per_specialist(make_client, priced):
    def shown(script):
        jev = ReplayJevClient({"intent": "comparison", "needs_financial_analyst": 0.9, "include_*": 0.9, **script})
        return [c["templateId"] for c in visuals(stream(make_client(jev=jev), "Compare AAPL, MSFT et NVDA"))]

    assert shown({"show_fa-margins": 0.4, "show_fa-valuation-multiples": 0.3}) == ["fa-margins"]
    assert shown({"show_fa-margins": 0.6, "show_fa-valuation-multiples": 0.7}) == ["fa-valuation-multiples"]


def test_twice_refused_visual_ends_the_turn_normally(make_client):
    # Scénario « Deuxième échec ».
    prompts = []

    def refused(_system, prompt):
        prompts.append(prompt)
        return {"purpose": "x", "spec": {**PE_BARS["spec"], "kind": "pie"}}

    llm = ReplayLLMClient({**OUTPUTS, "VisualTemplateDraft": refused,
                           "TickerExtraction": {"tickers": [], "companies": []}})
    jev = ReplayJevClient({"intent": "macro", "needs_market_strategist": 0.9, "include_*": 0.9, "new_visual": 0.9})
    client = make_client(jev=jev, llm=llm)
    events = stream(client, "Montre la dispersion des performances par secteur")
    assert len(prompts) == 2 and "kind" in prompts[1]  # le second essai reçoit le motif du refus
    failed = next(e for e in events if e["type"] == "visual_failed")
    assert failed["agent"] == "market_strategist" and "refusée deux fois" in failed["message"]
    assert types(events)[-1] == "done" and not visuals(events)
    assert "n'a pas pu construire le visuel" in llm.calls[-1][2]
    assert client.cache.read_visual_templates() == []


def test_failed_specialist_has_no_visual(make_client, priced):
    llm = ReplayLLMClient({**OUTPUTS, "AnalystOutput": RuntimeError("panne"),
                           "TickerExtraction": {"tickers": [], "companies": []}})
    jev = ReplayJevClient({"intent": "comparison", "needs_financial_analyst": 0.9, "needs_market_strategist": 0.9,
                           "include_*": 0.9, "show_*": 0.9})
    events = stream(make_client(jev=jev, llm=llm), "Compare AAPL, MSFT et NVDA")
    assert {c["agent"] for c in visuals(events)} == {"market_strategist"}
    assert all(not any(q.startswith("show_fa-") for q in qs) for qs in visual_questions(jev))


def test_at_most_one_visual_is_built_per_turn(make_client):
    llm = ReplayLLMClient({**OUTPUTS, "VisualTemplateDraft": PE_BARS,
                           "TickerExtraction": {"tickers": [], "companies": []}})
    jev = ReplayJevClient({"intent": "comparison", "needs_market_strategist": 0.9, "needs_technical_analyst": 0.9,
                           "needs_financial_analyst": 0.1, "include_*": 0.9, "new_visual": 0.9})
    events = stream(make_client(jev=jev, llm=llm), "Compare NVDA et AMD")
    assert len(visual_questions(jev)) == 2
    assert types(events).count("visual_building") == 1
    assert [c[1] for c in llm.calls].count("VisualTemplateDraft") == 1


# --- Bibliothèque (endpoints) ----------------------------------------------------------------

def test_library_lists_builtin_and_kept_templates_by_specialist(make_client):
    client = make_client()
    library = VisualLibrary(client.cache, lambda: NOW)
    draft = library.add_draft("market_strategist", "P/E des valeurs", "P/E.", parse_spec(PE_BARS["spec"]))
    listed = client.get("/api/terminal/visuals/templates").json()
    assert [t["agent"] for t in listed].count("financial_analyst") == 8
    assert draft.id not in [t["id"] for t in listed]  # un brouillon n'est pas dans la bibliothèque
    r = client.post(f"/api/terminal/visuals/templates/{draft.id}/keep")
    assert r.status_code == 200 and r.json()["status"] == "kept"
    kept = next(t for t in client.get("/api/terminal/visuals/templates").json() if t["id"] == draft.id)
    assert kept["agent"] == "market_strategist" and kept["spec"]["kind"] == "bar"


def test_library_removes_kept_templates_only(make_client):
    # Scénarios « Retrait » et « Modèle intégré ».
    client = make_client()
    library = VisualLibrary(client.cache, lambda: NOW)
    draft = library.add_draft("market_strategist", "P/E des valeurs", "P/E.", parse_spec(PE_BARS["spec"]))
    library.keep(draft.id)
    assert client.delete(f"/api/terminal/visuals/templates/{draft.id}").status_code == 204
    assert draft.id not in [t["id"] for t in client.get("/api/terminal/visuals/templates").json()]
    assert client.delete("/api/terminal/visuals/templates/ta-rsi").status_code == 409
    assert client.delete("/api/terminal/visuals/templates/inconnu").status_code == 404
    assert client.post("/api/terminal/visuals/templates/inconnu/keep").status_code == 404


# --- Panier construit (spec basket-analytics) ---------------------------------------------------

def basket_llm(**params):
    return ReplayLLMClient({**OUTPUTS, **reading_parts({"basket_params": params}),
                            "TickerExtraction": {"tickers": [], "companies": []}}, reply=["Voici ", "le panier."])


def seed_caps(client, caps):
    from app.models import FxOut, UniverseQuote
    client.cache.write_universe([UniverseQuote(ticker=t, name=f"{t} Corp", market="us", indices=["sp100"],
                                               currency="USD", market_cap_eur=c, data_status="ok", as_of=NOW)
                                 for t, c in caps.items()], FxOut(date=None, rates={}))


def reply_prompt(llm):
    return next(p for _, name, p in llm.calls if name == "stream")


def test_named_basket_is_composed_before_the_specialists(make_client):
    # Scénarios « Panier de valeurs citées », « Valeur hors univers », « Financial Analyst non choisi par le moteur »
    # et « Panier toujours affiché ».
    jev = ReplayJevClient({"intent": "basket", "needs_market_strategist": 0.9, "include_basket-*": 0.1,
                           "include_*": 0.9, "show_fa-basket-correlation": 0.1, "show_fa-margins": 0.9})
    llm = basket_llm(include=["NVDA", "AMD", "Tesla"])
    client = make_client(jev=jev, llm=llm)
    events = stream(client, "Fais-moi un panier NVDA, AMD et Tesla")
    decided = events[1]
    assert decided["intent"] == "basket" and decided["tickers"] == ["NVDA", "AMD"]
    assert sorted(decided["agents"]) == ["financial_analyst", "market_strategist"]
    fetched = [e["key"] for e in events if e["type"] == "data_fetching" and e["status"] == "started"]
    assert fetched[:2] == ["history_long:NVDA:max", "history_long:AMD:max"]
    assert types(events).index("data_fetching") < types(events).index("agent_started")
    cards = ready_cards(events)
    basket = cards[0]
    assert basket["type"] == "BasketCard" and basket["mode"] == "named" and basket["density"] == "expanded"
    assert [r["ticker"] for r in basket["rows"]] == ["NVDA", "AMD"] and basket["id"] == basket["basketId"]
    # Faits du panier transmis aux spécialistes.
    strategist = next(p for _, name, p in llm.calls if name == "StrategistOutput")
    assert '"basketMetrics"' in strategist and '"correlation"' in strategist
    # Visuel imposé malgré un classement bas, seul visuel du spécialiste.
    shown = [c for c in visuals(events) if c["agent"] == "financial_analyst"]
    assert [c["templateId"] for c in shown] == ["fa-basket-correlation"]
    assert shown[0]["basketId"] == basket["basketId"]
    assert shown[0]["visual"]["matrix"]["rowLabels"] == ["NVDA", "AMD"]
    assert "Tesla n'a pas été retenue" in reply_prompt(llm)


def test_second_basket_visual_needs_the_threshold(make_client):
    jev = ReplayJevClient({"intent": "basket", "needs_financial_analyst": 0.9, "include_*": 0.9,
                           "show_fa-margins": 0.4})
    events = stream(make_client(jev=jev, llm=basket_llm(include=["NVDA", "AMD"])), "Panier NVDA AMD")
    assert [c["templateId"] for c in visuals(events) if c["agent"] == "financial_analyst"] == ["fa-basket-correlation"]


def test_basket_without_known_correlation_has_no_forced_visual(make_client):
    # Scénario « Matrice vide » : sans historique, la règle habituelle s'applique.
    jev = ReplayJevClient({"intent": "basket", "needs_financial_analyst": 0.9, "include_*": 0.9,
                           "show_fa-basket-correlation": 0.9, "show_fa-margins": 0.4})
    client = make_client(jev=jev, llm=basket_llm(include=["NVDA", "AMD"]))
    client.yahoo.fail = True
    events = stream(client, "Panier NVDA AMD")
    basket = next(c for c in ready_cards(events) if c["type"] == "BasketCard")
    assert basket["missingHistory"] == ["NVDA", "AMD"]
    assert "fa-basket-correlation" not in [c["templateId"] for c in visuals(events)]


def test_more_than_ten_cited_stocks_are_truncated(make_client):
    names = ["AAPL", "MSFT", "NVDA", "AMD", "ASML", "INTC", "ORCL", "CSCO", "IBM", "QCOM", "TXN", "ADBE"]
    jev = ReplayJevClient({"intent": "basket", "needs_financial_analyst": 0.9, "include_*": 0.9})
    llm = basket_llm(include=names)
    events = stream(make_client(jev=jev, llm=llm, tickers=names), "Panier " + ", ".join(names))
    basket = next(c for c in ready_cards(events) if c["type"] == "BasketCard")
    assert [r["ticker"] for r in basket["rows"]] == names[:10]
    assert "12 valeurs citées : le panier retient les 10 premières" in reply_prompt(llm)


def test_basket_by_criteria(make_client):
    # Scénarios « Panier proposé par critères » et « Pas assez de candidates ».
    jev = ReplayJevClient({"intent": "basket", "needs_financial_analyst": 0.9, "include_*": 0.9})
    llm = basket_llm(count=4, markets=["us"], correlation="low")
    client = make_client(jev=jev, llm=llm)
    seed_caps(client, {"AAPL": 3e12, "MSFT": 2.8e12})
    events = stream(client, "Propose-moi un panier de 4 valeurs américaines peu corrélées")
    assert events[1]["intent"] == "basket" and events[1]["tickers"] == []
    basket = next(c for c in ready_cards(events) if c["type"] == "BasketCard")
    assert basket["mode"] == "criteria" and [r["ticker"] for r in basket["rows"]] == ["AAPL", "MSFT"]
    assert basket["criteria"][:2] == ["4 valeurs", "États-Unis"] and "Peu corrélées" in basket["criteria"]
    assert "4 valeurs demandées, mais les critères n'en retiennent que 2" in reply_prompt(llm)


def test_basket_without_candidate(make_client):
    # Scénario « Aucune candidate ».
    jev = ReplayJevClient({"intent": "basket", "needs_financial_analyst": 0.9, "include_*": 0.9})
    llm = basket_llm(markets=["asia"])
    events = stream(make_client(jev=jev, llm=llm), "Un panier de valeurs japonaises")
    assert not any(c["type"] == "BasketCard" for c in ready_cards(events))
    assert "Aucun panier : les critères (4 valeurs, Asie)" in reply_prompt(llm) and types(events)[-1] == "done"


def test_drop_screen_keeps_priority_over_basket(make_client, monkeypatch):
    # Scénarios « Panier de baisses injustifiées » et « Screening des baisses » (aucun visuel de panier imposé).
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: _screen(params))
    llm = ReplayLLMClient({"AnalystOutput": ANALYST, **reading_parts({"wants_screen": True,
                                                                         "basket_params": {"count": 3}})})
    jev = ReplayJevClient({"intent": "basket", "include_*": 0.9})
    events = stream(make_client(jev=jev, llm=llm), "Un panier de valeurs qui ont baissé sans raison")
    cards = ready_cards(events)
    assert events[1]["intent"] == "drop_screen"
    assert any(c["type"] == "DropScreenCard" for c in cards) and not any(c["type"] == "BasketCard" for c in cards)
    assert "fa-basket-correlation" not in [c["templateId"] for c in visuals(events)]


def test_technical_analyst_reads_the_basket_full_history(make_client):
    # Scénario « Technical Analyst activé » : indicateurs des valeurs du panier, sans historique de 2 ans à part.
    jev = ReplayJevClient({"intent": "basket", "needs_technical_analyst": 0.9, "include_*": 0.9})
    llm = basket_llm(include=["NVDA", "AMD", "MSFT"])
    events = stream(make_client(jev=jev, llm=llm), "Panier NVDA, AMD, MSFT : où en sont les graphiques ?")
    fetched = [e["key"] for e in events if e["type"] == "data_fetching" and e["status"] == "started"]
    assert all(k.endswith(":max") for k in fetched if k.startswith("history_long"))
    technical = next(p for _, name, p in llm.calls if name == "TechnicalOutput")
    facts = json.loads(technical.split("FAITS :\n", 1)[1])
    assert [t["ticker"] for t in facts["technicals"]] == ["NVDA", "AMD", "MSFT"]
    assert all(t["sessions"] > 252 for t in facts["technicals"])


def basket_canvas(make_client, tickers=("NVDA", "AMD", "MSFT")):
    """Un premier tour compose le panier et son visuel de corrélation ; renvoie les cartes, au format du canvas."""
    jev = ReplayJevClient({"intent": "basket", "needs_financial_analyst": 0.9, "include_*": 0.9})
    events = stream(make_client(jev=jev, llm=basket_llm(include=list(tickers))), "Panier " + ", ".join(tickers))
    cards = [c for c in ready_cards(events) if c["type"] == "BasketCard" or c.get("basketId")]
    return [{"id": c["id"], "type": c["type"], "title": c["title"], "subjects": c["subjects"], "content": c}
            for c in cards]


def edit_client(make_client, edit):
    llm = ReplayLLMClient({**reading_parts({"edits": [edit], "needs_new_analysis": False})})
    return make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), llm


def test_basket_replacement_recomputes_its_visual(make_client):
    # Scénarios « Remplacer une valeur » et « Valeur ajoutée sans historique en cache ».
    canvas = basket_canvas(make_client)
    basket_id = canvas[0]["id"]
    visual_id = next(c["id"] for c in canvas if c["type"] == "AgentVisualCard")
    client, llm = edit_client(make_client, {"card_id": basket_id, "remove_rows": ["AMD"], "add_rows": ["AAPL"]})
    events = stream(client, "Remplace AMD par Apple", cards=canvas)
    t = types(events)
    assert events[t.index("routing", 1)]["intent"] == "canvas_edit"
    fetch = next(e for e in events if e["type"] == "data_fetching")
    assert fetch["key"] == "history_long:AAPL:max" and t.index("data_fetching") < t.index("card_ready")
    cards = {c["id"]: c for c in ready_cards(events)}
    assert [r["ticker"] for r in cards[basket_id]["rows"]] == ["NVDA", "AAPL", "MSFT"]
    assert cards[visual_id]["visual"]["matrix"]["rowLabels"] == ["NVDA", "AAPL", "MSFT"]
    assert cards[visual_id]["basketId"] == basket_id
    assert "AMD retiré, AAPL ajouté" in events[-2]["text"] and set(events[-1]["cardIds"]) == {basket_id, visual_id}
    assert [name for _, name, _ in llm.calls] == READING_CALLS  # aucun agent


def test_basket_reduced_to_one_stock_is_removed_with_its_visuals(make_client):
    # Scénario « Panier réduit à une valeur ».
    canvas = basket_canvas(make_client)
    client, _ = edit_client(make_client, {"card_id": canvas[0]["id"], "remove_rows": ["AMD", "MSFT"]})
    events = stream(client, "Retire AMD et MSFT du panier", cards=canvas)
    assert sorted(e["cardId"] for e in events if e["type"] == "card_pruned") == sorted(c["id"] for c in canvas)
    assert not ready_cards(events)


def test_basket_addition_beyond_ten_is_refused(make_client):
    names = ["AAPL", "MSFT", "NVDA", "AMD", "ASML", "INTC", "ORCL", "CSCO", "IBM", "QCOM", "TXN"]
    jev = ReplayJevClient({"intent": "basket", "needs_financial_analyst": 0.9, "include_*": 0.9})
    events = stream(make_client(jev=jev, llm=basket_llm(include=names[:10]), tickers=names), "Panier")
    basket = next(c for c in ready_cards(events) if c["type"] == "BasketCard")
    canvas = [{"id": basket["id"], "type": "BasketCard", "title": basket["title"], "content": basket}]
    llm = ReplayLLMClient({**reading_parts({"edits": [{"card_id": basket["id"], "add_rows": ["TXN"]}],
                                              "needs_new_analysis": False})})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm, tickers=names),
                    "Ajoute TXN au panier", cards=canvas)
    assert not ready_cards(events) and "10 valeurs au plus : TXN non ajoutée" in events[-2]["text"]


def test_reading_schemas_stay_within_the_api_grammar():
    # Les tests rejouent les lectures sans l'API : ce garde-fou borne la taille de chaque schéma envoyé. Un schéma
    # unique de 46 propriétés était refusé (« compiled grammar is too large », 7 décembre 2026) ; le plus gros des
    # trois validés contre l'API en compte 21 (`ProductReading` avec `details`, 9 décembre 2026). La fréquence de la
    # dégressivité (add-product-builder, 11 décembre 2026) le porte à 22, non revalidé contre l'API : Terminal en pause.
    from anthropic.lib._parse._transform import transform_schema

    from app.terminal_service import CanvasReading, ProductReading, ScreenReading
    for model in (CanvasReading, ScreenReading, ProductReading):
        schema = transform_schema(model)
        count = len(schema["properties"]) + sum(len(d.get("properties", {})) for d in schema.get("$defs", {}).values())
        assert count <= 22, (model.__name__, count)
