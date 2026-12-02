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
from tests.conftest import FakeFetch, make_universe
from tests.test_terminal_tools import FakeYahoo

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
THESIS = {"headline": "Lecture équilibrée", "stance": "neutral", "points": ["Croissance soutenue"],
          "risks": ["Valorisation"]}
MENTOR = {"headline": "Idée défendable mais concentrée", "strengths": ["Momentum"], "biases": ["Biais de confirmation"],
          "invalidation_criteria": ["Clôture sous la MM200"], "risk_reward": "Asymétrie modeste"}


def parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append({"type": lines["event"], **json.loads(lines["data"])})
    return events


@pytest.fixture
def make_client(tmp_path, base_quote):
    def build(jev=None, llm=None, settings=None, refresh=True, terminal=True):
        universe = make_universe(["AAPL", "MSFT", "NVDA", "AMD", "ASML"])
        cache = Cache(tmp_path / "c.sqlite3")
        fetch = FakeFetch(base_quote)
        refresher = Refresher(universe, cache, fetch=fetch, sleep=lambda _: None, clock=lambda: NOW)
        if refresh:
            refresher.refresh_now("us")
        yahoo = FakeYahoo()
        tools = TerminalTools(universe, cache, refresher, fetch_financials=yahoo.financials,
                              fetch_history=yahoo.history, sleep=lambda _: None, clock=lambda: NOW)
        llm = llm or ReplayLLMClient({"ThesisOutput": THESIS, "MentorOutput": MENTOR,
                                      "TickerExtraction": {"tickers": [], "companies": []}},
                                     reply=["Voici ", "l'analyse."])
        service = TerminalService(tools, jev or ReplayJevClient({"include_*": 0.9}), llm, clock=lambda: NOW)
        app = create_app(universe, cache, refresher=refresher, clock=lambda: NOW, ai_settings=settings or AISettings(),
                         terminal=service if terminal else None)
        client = TestClient(app)
        client.yahoo, client.fetch, client.llm = yahoo, fetch, llm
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
    jev = ReplayJevClient({"intent": "comparison", "needs_analyst": 0.9, "needs_economist": 0.8,
                           "needs_trader_mentor": 0.85, "include_*": 0.9, "priority_*": 2})
    client = make_client(jev=jev)
    events = stream(client, "Compare NVDA et AMD compte tenu des taux US actuels et critique mon idée d'achat sur NVDA")
    t = types(events)
    assert t[:2] == ["routing", "routing"] and t[-1] == "done"
    decided = events[1]
    assert decided["intent"] == "comparison" and decided["tickers"] == ["NVDA", "AMD"]
    assert sorted(decided["agents"]) == ["analyst", "economist", "trader_mentor"]
    # Télémétrie avant les cartes : agents lancés, terminés, sélection, puis cartes, puis réponse.
    assert t.count("agent_started") == 3 and t.count("agent_completed") == 3
    assert t.index("agent_completed") < t.index("ui_selecting") < t.index("card_ready") < t.index("message_delta")
    cards = ready_cards(events)
    kinds = {c["type"]: c["epistemicKind"] for c in cards}
    assert kinds["MentorCritiqueCard"] == "opinion" and kinds["ThesisSynthesisCard"] == "opinion"
    assert kinds["FundamentalsTableCard"] == "facts"
    assert [r["ticker"] for r in next(c for c in cards if c["type"] == "FundamentalsTableCard")["rows"]][:2] == ["NVDA", "AMD"]
    assert "".join(e["text"] for e in events if e["type"] == "message_delta") == "Voici l'analyse."
    assert events[-1]["cardIds"] == [c["id"] for c in cards]


def test_single_agent_request(make_client):
    # Scénario « Requête ciblée mono-agent ».
    jev = ReplayJevClient({"intent": "macro", "needs_economist": 0.92, "needs_analyst": 0.1,
                           "needs_trader_mentor": 0.05, "include_*": 0.9})
    client = make_client(jev=jev)
    events = stream(client, "Résume l'inflation US et la pente des taux")
    assert [e["agent"] for e in events if e["type"] == "agent_started"] == ["economist"]
    assert [c[1] for c in client.llm.calls if c[0] == "reasoning"] == ["ThesisOutput"]
    thesis = next(c for c in ready_cards(events) if c["type"] == "ThesisSynthesisCard")
    assert thesis["agent"] == "economist" and thesis["subjects"] == ["macro"]


def test_metrics_are_traceable_to_tools(make_client, base_quote):
    # Scénario « Traçabilité d'une métrique » : le P/E affiché est celui de l'outil, avec sa provenance.
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_analyst": 0.9, "include_*": 0.9}))
    kpi = next(c for c in ready_cards(stream(client, "Valorisation de MSFT ?")) if c["type"] == "KpiStripCard")
    pe = next(i for i in kpi["items"] if i["label"] == "P/E")
    assert pe["value"] == base_quote.pe
    assert kpi["provenance"]["asOf"].startswith("2026-11-27T12:00") and kpi["provenance"]["sources"]
    assert kpi["provenance"]["stale"] is False


def test_cached_data_triggers_no_fetch(make_client):
    # Scénario « Données déjà en cache ».
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_analyst": 0.9}))
    before = sum(client.fetch.calls.values())
    events = stream(client, "Analyse AAPL")
    assert "data_fetching" not in types(events)
    assert sum(client.fetch.calls.values()) == before and client.yahoo.calls == []


def test_on_demand_fetch_feeds_statements_card(make_client):
    # Scénario « Fetch à la demande déclenché ».
    jev = ReplayJevClient({"intent": "stock_analysis", "needs_analyst": 0.9, "needs_financial_statements": 0.9,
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
    jev = ReplayJevClient({"intent": "stock_analysis", "needs_analyst": 0.9, "keep_card_*": 0.1, "include_*": 0.9})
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


def test_context_from_gateway_preloads_ticker(make_client):
    # Scénario « Ouverture depuis une fiche valeur » : le ticker vient du contexte, pas du prompt.
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_analyst": 0.9}))
    events = stream(client, "Analyse cette valeur", context={"source": "stock", "tickers": ["NVDA"]})
    assert events[1]["tickers"] == ["NVDA"]


def test_agent_failure_does_not_stop_the_turn(make_client):
    llm = ReplayLLMClient({"ThesisOutput": RuntimeError("panne"), "MentorOutput": MENTOR})
    client = make_client(jev=ReplayJevClient({"needs_analyst": 0.9, "needs_trader_mentor": 0.9, "include_*": 0.9}),
                         llm=llm)
    events = stream(client, "Critique mon achat de NVDA")
    done = {e["agent"]: e for e in events if e["type"] == "agent_completed"}
    assert done["analyst"]["ok"] is False and done["analyst"]["error"] == "Erreur inattendue du Terminal."
    assert done["trader_mentor"]["ok"] is True and types(events)[-1] == "done"
    assert "MentorCritiqueCard" in {c["type"] for c in ready_cards(events)}


# --- Vues sauvegardées ------------------------------------------------------------------------

def test_views_crud(make_client):
    # Scénario « Sauvegarde et réouverture d'une vue ».
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_analyst": 0.9, "include_*": 0.9}))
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
    return DropScreen(period=params.period, criteria=drop_criteria(params), scope_count=5, match_count=3, rows=rows,
                      provenance=Provenance(sources=["yahoo:cotation"], as_of=NOW))


def test_drop_screen_request_screens_the_universe(make_client, monkeypatch):
    seen: list[DropScreenParams] = []
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: seen.append(params) or _screen(params))
    llm = ReplayLLMClient({
        "ThesisOutput": {**THESIS, "basket": ["MSFT", "AMD", "INVENTÉ"]},
        "RequestReading": {"wants_screen": True, "params": {"period": "1m", "minDrop": 15, "markets": ["us"]}},
    })
    # Laya hésite (intention « comparison ») : la lecture du modèle léger décide du screening.
    jev = ReplayJevClient({"intent": "comparison", "needs_economist": 0.8, "include_*": 0.9})
    client = make_client(jev=jev, llm=llm)
    events = stream(client, "Give me a basket of stocks that went down in price without any economic justification")

    decided = events[1]
    assert decided["intent"] == "drop_screen" and decided["tickers"] == []
    assert decided["agents"] == ["analyst", "economist"]  # l'Analyst est toujours de la partie
    screening = [e for e in events if e["type"] == "data_fetching"]
    assert [e["status"] for e in screening] == ["started", "done"] and screening[0]["key"] == "screen"
    assert seen == [DropScreenParams(period="1m", min_drop=15, markets=["us"])]
    # L'Analyst reçoit le screening dans ses FAITS.
    analyst_prompt = next(p for tier, name, p in client.llm.calls if name == "ThesisOutput" and '"screen"' in p)
    assert '"sectorMedian": -8.0' in analyst_prompt

    cards = ready_cards(events)
    table = next(c for c in cards if c["type"] == "DropScreenCard")
    # Panier de l'Analyst en tête, tickers inventés ignorés.
    assert [(r["ticker"], r["inBasket"]) for r in table["rows"]] == [("MSFT", True), ("AMD", True), ("NVDA", False)]
    assert table["criteria"][0] == "Baisse d'au moins 15\u00a0% sur 1 mois" and table["matchCount"] == 3
    assert table["density"] == "expanded"  # le tableau est la réponse, quelle que soit la densité choisie
    assert decided["fetch"] is False
    thesis = next(c for c in cards if c["type"] == "ThesisSynthesisCard" and c["agent"] == "analyst")
    assert thesis["subjects"] == ["MSFT", "AMD"]


def test_drop_screen_uses_default_parameters(make_client, monkeypatch):
    seen: list[DropScreenParams] = []
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: seen.append(params) or _screen(params))
    llm = ReplayLLMClient({"ThesisOutput": THESIS, "RequestReading": {"wants_screen": True}})
    client = make_client(jev=ReplayJevClient({"intent": "general", "include_*": 0.9}), llm=llm)
    events = stream(client, "Actions en baisse sans raison ?")
    assert events[1]["intent"] == "drop_screen" and seen == [DropScreenParams()]
    assert any(c["type"] == "DropScreenCard" for c in ready_cards(events))


def test_other_requests_are_not_screened(make_client, monkeypatch):
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: pytest.fail("pas de screening"))
    llm = ReplayLLMClient({"ThesisOutput": THESIS, "RequestReading": {"wants_screen": False}})
    client = make_client(jev=ReplayJevClient({"intent": "macro", "include_*": 0.9}), llm=llm)
    events = stream(client, "Quel est l'impact de la hausse des taux sur les marchés ?")
    assert events[1]["intent"] == "macro"
    assert [name for _, name, _ in llm.calls].count("RequestReading") == 1


def test_named_stock_is_analysed_not_screened(make_client, monkeypatch):
    monkeypatch.setattr(TerminalTools, "screen_drops", lambda self, params: pytest.fail("pas de screening"))
    llm = ReplayLLMClient({"ThesisOutput": THESIS, "RequestReading": {"wants_screen": True}})
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "include_*": 0.9}), llm=llm)
    events = stream(client, "Pourquoi NVDA a-t-elle baissé sans raison ?")
    assert events[1]["intent"] == "stock_analysis" and events[1]["tickers"] == ["NVDA"]
    # Une valeur citée : le modèle léger n'est même pas interrogé sur le screening.
    assert "RequestReading" not in [name for _, name, _ in llm.calls]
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
    llm = ReplayLLMClient({"RequestReading": reading})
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
    assert [name for _, name, _ in llm.calls] == ["RequestReading"]  # ni agent, ni réponse rédigée


def test_edit_and_new_analysis_in_one_request(make_client):
    reading = {"edits": [{"card_id": "fundamentals-aapl-msft", "remove_card": True}], "needs_new_analysis": True}
    llm = ReplayLLMClient({"RequestReading": reading, "ThesisOutput": THESIS})
    client = make_client(jev=ReplayJevClient({"intent": "stock_analysis", "needs_analyst": 0.9, "include_*": 0.9}),
                         llm=llm)
    events = stream(client, "Supprime ce tableau et analyse AMD", cards=[_canvas_table()])
    assert events[1]["intent"] == "stock_analysis" and events[1]["tickers"] == ["AMD"]
    assert {"type": "card_pruned", "cardId": "fundamentals-aapl-msft"} in events
    assert "agent_started" in types(events)
