"""Produit structuré dans le Terminal (spec product-structurer) : tour de structuration, cartes, ajustement."""
import json
from datetime import timedelta

import numpy as np
import pytest

from app.ai_clients import ReplayJevClient, ReplayLLMClient
from app.terminal_ui import validate_card
from tests.test_api_terminal import (  # noqa: F401
    NOW, OUTPUTS, READING_CALLS, make_client, ready_cards, reading_parts, reply_prompt, stream, types,
)

STRUCTURER = {"headline": "Coupon généreux pour un risque worst-of réel", "stance": "neutral",
              "points": ["Équilibre correct", "Sensible au choc initial", "Tester une barrière à 55 %"],
              "risks": ["Dispersion du panier"]}
# Cartes calculées avec tout produit ; la BacktestCard s'y ajoute quand l'historique commun suffit.
PRODUCT_TYPES = ["ProductSummaryCard", "PayoffDiagramCard", "TermSheetCard", "ScenarioStressCard", "PricingGridCard",
                 "SensitivityCard"]
ALL_PRODUCT_TYPES = ["ProductSummaryCard", "PayoffDiagramCard", "TermSheetCard", "ScenarioStressCard",
                     "BacktestCard", "PricingGridCard", "SensitivityCard"]
# Affichage par défaut d'un tour de structuration, et tous les détails qu'on peut demander.
DEFAULT_TYPES = ["ProductSummaryCard", "PayoffDiagramCard", "ThesisSynthesisCard"]
DETAILS = ["terms", "basket", "stress", "backtest", "grid", "sensitivities"]


def long_history(client, tickers=("NVDA", "AMD", "MSFT"), years=4.5):
    """Historique complet synthétique (séances de semaine, marche aléatoire à 30 % de volatilité) écrit dans le cache :
    4,5 ans donnent assez de lancements pour un produit à 3 ans, aucun pour un produit à 5 ans."""
    days = [NOW.date() - timedelta(days=i) for i in range(int(years * 365.25), -1, -1)]
    days = [d for d in days if d.weekday() < 5]
    for i, t in enumerate(tickers):
        steps = np.random.default_rng(i).normal(0.0002, 0.3 / np.sqrt(252), len(days))
        closes = 100 * np.exp(np.cumsum(steps))
        client.cache.write_on_demand(f"history_long:{t}:max", "history_long",
                                     [[d.isoformat(), round(float(c), 4)] for d, c in zip(days, closes)], NOW)


def structuring_llm(product: dict, include: list[str], solve: dict | None = None, details: list[str] | None = None):
    reading = {"basket_params": {"include": include}, "product_params": product,
               **({"product_solve": solve} if solve else {}), **({"details": details} if details else {})}
    return ReplayLLMClient({**OUTPUTS, "StructurerOutput": STRUCTURER, **reading_parts(reading),
                            "TickerExtraction": {"tickers": [], "companies": []}}, reply=["Voici ", "le produit."])


def structuring_jev(**extra):
    return ReplayJevClient({"intent": "structuring", "include_*": 0.9, **extra})


def by_type(events):
    return {c["type"]: c for c in ready_cards(events)}


def product_turn(make_client, product=None, include=("NVDA", "AMD", "MSFT"), prompt="Structure-moi un Phoenix",
                 long=False, solve=None, details=None):
    llm = structuring_llm(product or {"archetype": "autocall_phoenix"}, list(include), solve, details)
    jev = structuring_jev(**{"include_product-*": 0.1, "include_basket-*": 0.1})
    client = make_client(jev=jev, llm=llm)
    if long:
        long_history(client)
    return stream(client, prompt), llm, jev


def test_phoenix_on_three_named_stocks(make_client):
    # Scénarios « Phoenix sur trois valeurs citées » (trois cartes, rien d'autre), « Ordre du canvas », « Cartes de
    # valeurs écartées », « Tour sans demande de détail » et « Carte du Structureur ».
    events, llm, jev = product_turn(make_client, long=True)
    decided = events[1]
    assert decided["intent"] == "structuring" and decided["tickers"] == ["NVDA", "AMD", "MSFT"]
    assert decided["agents"][:2] == ["structurer", "financial_analyst"]
    assert not any(k == "needs_structurer" for call in jev.calls for k in call[1])
    simulation = [e["status"] for e in events if e["type"] == "data_fetching" and e["key"] == "product"]
    assert simulation == ["started", "done"]
    cards = ready_cards(events)
    assert [c["type"] for c in cards] == DEFAULT_TYPES  # forcées malgré Jev, dans cet ordre
    opinion = cards[2]
    assert opinion["agent"] == "structurer" and opinion["title"] == "Synthèse Structureur"
    assert cards[0]["productId"] == cards[1]["productId"] and cards[0]["backtest"]["launches"] > 0
    # Le Structureur lit tout le produit, détails compris, même non affichés.
    product = structurer_facts(llm)["product"]
    assert product["stats"]["fairCouponPct"] > 0 and product["grid"]["cells"] and product["sensitivities"]["rows"]
    assert product["backtest"]["launches"] > 0 and "basketMetrics" in structurer_facts(llm)


def test_backtest_asked_upfront(make_client):
    # Scénario « Détail demandé d'emblée » : « … avec le backtest ».
    events, _, _ = product_turn(make_client, long=True, details=["backtest"])
    assert [c["type"] for c in ready_cards(events)] == DEFAULT_TYPES + ["BacktestCard"]


def test_details_asked_upfront(make_client):
    # Scénario « Détail demandé d'emblée », étendu à tous les détails : ordre propre à la structuration.
    events, llm, _ = product_turn(make_client, long=True, details=DETAILS + ["analyst"])
    cards = ready_cards(events)
    assert [c["type"] for c in cards][:9] == DEFAULT_TYPES + [
        "TermSheetCard", "BasketCard", "ScenarioStressCard", "BacktestCard", "PricingGridCard", "SensitivityCard"]
    assert any(c["type"] == "ThesisSynthesisCard" and c["agent"] == "financial_analyst" for c in cards[9:])
    found = by_type(events)
    terms = found["TermSheetCard"]
    assert terms["title"] == "Autocall Phoenix worst-of · 3 ans"
    assert terms["params"]["protectionBarrierPct"] == 60 and "protection_barrier_pct" in terms["params"]["defaults"]
    assert [u["ticker"] for u in terms["underlyings"]] == ["NVDA", "AMD", "MSFT"]
    assert terms["stats"]["fairCouponPct"] > 0 and len(terms["stats"]["observations"]) == 12
    assert terms["basketId"] == found["BasketCard"]["basketId"]
    assert all(found[t]["productId"] == terms["productId"] and "Simulation indicative" in found[t]["disclaimer"]
               for t in PRODUCT_TYPES)
    assert [r["id"] for r in found["ScenarioStressCard"]["rows"]] == ["central", "vol", "correlation", "shock", "rate"]
    assert not any(c["type"] == "AgentVisualCard" and c["agent"] == "structurer" for c in cards)


def structurer_facts(llm):
    return json.loads(next(p for _, n, p in llm.calls if n == "StructurerOutput").split("FAITS :\n", 1)[1])


def test_summary_card_facts(make_client):
    # Carte « Le produit en clair » : faits du produit, exemple de perte et résumé du backtest.
    events, llm, _ = product_turn(make_client, long=True)
    summary = by_type(events)["ProductSummaryCard"]
    assert validate_card(summary).type == "ProductSummaryCard"  # validation stricte du catalogue
    assert summary["title"] == "Le produit en clair" and "Simulation indicative" in summary["disclaimer"]
    assert [u["ticker"] for u in summary["underlyings"]] == ["NVDA", "AMD", "MSFT"]
    assert summary["stats"]["observations"] == [] and summary["stats"]["fairCouponPct"] > 0
    # Spec « Protection à 60 % » : 10 points sous la protection, sans coupon sous la barrière de coupon à 70 %.
    assert summary["lossExample"] == {"performance": -50, "redemption": 50, "american": False}
    backtest = structurer_facts(llm)["product"]["backtest"]
    assert summary["backtest"] == {k: backtest[k] for k in ("launches", "firstLaunch", "lastLaunch")} | {
        k: pytest.approx(backtest[k], abs=0.01) for k in ("lossFrequency", "earlyRecallFrequency")}  # faits arrondis
    assert summary["backtestNote"] is None


def test_summary_card_without_backtest_and_for_a_note(make_client):
    # Spec « Historique trop court » et « Note protégée » : motif du backtest absent, pas d'exemple de perte.
    events, llm, _ = product_turn(make_client, {"archetype": "capital_protected_note", "maturity_months": 60})
    summary = by_type(events)["ProductSummaryCard"]
    assert summary["backtest"] is None and summary["backtestNote"]
    assert summary["backtestNote"] == structurer_facts(llm)["product"]["backtest"]["unavailable"]
    assert summary["lossExample"] is None


def test_reverse_convertible_on_one_stock(make_client):
    # Scénario « Reverse convertible sur une seule valeur ».
    events, _, _ = product_turn(make_client, {"archetype": "barrier_reverse_convertible", "maturity_months": 12},
                                include=["NVDA"], prompt="Price-moi une reverse convertible 1 an sur NVDA",
                                details=["terms", "basket"])
    found = by_type(events)
    assert "BasketCard" not in found
    terms = found["TermSheetCard"]
    assert terms["title"] == "Reverse convertible à barrière sur NVDA · 1 an"
    assert terms["basketId"] is None and terms["params"]["basketMode"] == "single"
    assert terms["stats"]["fairCouponPct"] > 0 and terms["stats"]["earlyRecallProbability"] is None


def test_unknown_volatility_gives_no_product(make_client):
    # Scénario « Corrélation inconnue » : sans historique, ni volatilité ni corrélation ; motif dans la réponse.
    llm = structuring_llm({"archetype": "autocall_phoenix"}, ["NVDA", "AMD"])
    client = make_client(jev=structuring_jev(), llm=llm)
    client.yahoo.fail = True
    events = stream(client, "Un Phoenix sur NVDA et AMD")
    cards = ready_cards(events)
    assert not any(c["type"] in ALL_PRODUCT_TYPES for c in cards)
    # Repli sans produit : l'avis du Structureur, qui donne la raison, et le panier sur lequel le produit a échoué.
    assert [c.get("agent") for c in cards if c["type"] == "ThesisSynthesisCard"] == ["structurer"]
    assert {c["type"] for c in cards} <= {"ThesisSynthesisCard", "BasketCard"}
    assert "Produit non simulé : volatilité sur 1 an inconnue pour NVDA, AMD" in reply_prompt(llm)
    facts = json.loads(next(p for _, n, p in llm.calls if n == "StructurerOutput").split("FAITS :\n", 1)[1])
    assert "volatilité" in facts["product"]["error"]
    assert types(events)[-1] == "done"


def test_basket_intent_does_not_run_the_structurer(make_client):
    # Scénarios « Question sur le panier seulement » et « Structureur hors structuration ».
    llm = structuring_llm({}, ["NVDA", "AMD"])
    events = stream(make_client(jev=ReplayJevClient({"intent": "basket", "include_*": 0.9}), llm=llm),
                    "Analyse le panier NVDA, AMD pour un autocall")
    assert "structurer" not in events[1]["agents"]
    assert not any(c["type"] in PRODUCT_TYPES for c in ready_cards(events))


def canvas_of(events):
    return [{"id": c["id"], "type": c["type"], "title": c["title"], "subjects": c["subjects"], "content": c}
            for c in ready_cards(events) if c["type"] in ALL_PRODUCT_TYPES + ["BasketCard"] or c.get("basketId")]


def test_adjusting_the_product_replaces_its_cards_in_place(make_client):
    # Scénario « Barrière et fréquence ».
    canvas = canvas_of(product_turn(make_client, details=DETAILS)[0])
    terms_id = next(c["id"] for c in canvas if c["type"] == "TermSheetCard")
    llm = ReplayLLMClient({**reading_parts({"edits": [
        {"card_id": terms_id, "product": {"protection_barrier_pct": 50, "observation_frequency": "monthly"}},
        {"card_id": terms_id.replace("-terms", "-payoff"), "product": {"protection_barrier_pct": 50}},
    ], "needs_new_analysis": False})})
    client = make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm)
    events = stream(client, "Baisse la barrière de protection à 50 % et passe en mensuel", cards=canvas)
    assert events[types(events).index("routing", 1)]["intent"] == "canvas_edit"
    cards = ready_cards(events)
    assert sorted(c["type"] for c in cards) == sorted(PRODUCT_TYPES)  # une seule fois chacune
    terms = next(c for c in cards if c["type"] == "TermSheetCard")
    assert terms["id"] == terms_id and terms["params"]["protectionBarrierPct"] == 50
    assert terms["params"]["observationFrequency"] == "monthly" and len(terms["stats"]["observations"]) == 36
    assert "protection_barrier_pct" not in terms["params"]["defaults"]
    assert "coupon_barrier_pct" in terms["params"]["defaults"]  # les défauts restent des défauts
    reply = events[-2]["text"]
    assert "barrière de protection : 60 % → 50 %" in reply and "fréquence d'observation : trimestrielle → mensuelle" in reply
    assert [name for _, name, _ in llm.calls] == READING_CALLS  # aucun agent


def test_changing_the_mechanism_resets_its_defaults(make_client):
    canvas = canvas_of(product_turn(make_client, {"archetype": "autocall_phoenix", "protection_barrier_pct": 55},
                                    details=["terms"])[0])
    terms_id = next(c["id"] for c in canvas if c["type"] == "TermSheetCard")
    llm = ReplayLLMClient({**reading_parts({"edits": [{"card_id": terms_id, "product": {"archetype": "athena"}}],
                                              "needs_new_analysis": False})})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), "Passe en Athena", cards=canvas)
    params = next(c for c in ready_cards(events) if c["type"] == "TermSheetCard")["params"]
    assert params["archetype"] == "athena" and params["observationFrequency"] == "annual"
    assert params["protectionBarrierPct"] == 60 and params.get("couponBarrierPct") is None


def test_basket_replacement_recomputes_the_product(make_client):
    # Scénario « Valeur remplacée dans le panier ».
    canvas = canvas_of(product_turn(make_client, details=DETAILS)[0])
    basket_id = next(c["id"] for c in canvas if c["type"] == "BasketCard")
    llm = ReplayLLMClient({**reading_parts({"edits": [{"card_id": basket_id, "remove_rows": ["AMD"],
                                                         "add_rows": ["AAPL"]}], "needs_new_analysis": False})})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), "Remplace AMD par Apple",
                    cards=canvas)
    found = by_type(events)
    assert all(t in found for t in PRODUCT_TYPES + ["BasketCard"])
    assert [u["ticker"] for u in found["TermSheetCard"]["underlyings"]] == ["NVDA", "AAPL", "MSFT"]
    assert found["PayoffDiagramCard"]["subjects"] == ["NVDA", "AAPL", "MSFT"]


def test_removed_basket_removes_the_product(make_client):
    canvas = canvas_of(product_turn(make_client, details=DETAILS)[0])
    basket_id = next(c["id"] for c in canvas if c["type"] == "BasketCard")
    llm = ReplayLLMClient({**reading_parts({"edits": [{"card_id": basket_id, "remove_rows": ["AMD", "MSFT"]}],
                                              "needs_new_analysis": False})})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), "Retire AMD et MSFT",
                    cards=canvas)
    pruned = {e["cardId"] for e in events if e["type"] == "card_pruned"}
    assert {c["id"] for c in canvas if c["type"] in PRODUCT_TYPES} <= pruned


# --- Analyses du produit (spec product-analytics) ---------------------------------------------------------------

def edit_turn(make_client, canvas, edits, prompt, long=True, tickers=("NVDA", "AMD", "MSFT")):
    llm = ReplayLLMClient({**reading_parts({"edits": edits, "needs_new_analysis": False})})
    client = make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm)
    if long:
        long_history(client, tickers)
    return stream(client, prompt, cards=canvas), llm


def test_full_turn_shows_the_three_analysis_cards_after_the_stress(make_client):
    # Scénarios « Tour complet », « Cohérence avec la term sheet » et faits du Structureur, détails demandés.
    events, llm, _ = product_turn(make_client, long=True, details=DETAILS)
    cards = ready_cards(events)
    assert [c["type"] for c in cards if c["type"] in ALL_PRODUCT_TYPES] == ALL_PRODUCT_TYPES
    found = by_type(events)
    terms, grid, test = found["TermSheetCard"], found["PricingGridCard"]["grid"], found["BacktestCard"]["backtest"]
    assert all(found[t]["productId"] == terms["productId"] for t in ALL_PRODUCT_TYPES)
    row, col = grid["rows"].index(grid["productRow"]), grid["maturities"].index(grid["productMaturity"])
    assert grid["cells"][row][col]["fairPct"] == terms["stats"]["fairCouponPct"]
    assert test["launches"] >= 52 and test["points"] and found["BacktestCard"]["disclaimer"].startswith("Performances passées")
    assert "Simulation indicative" in found["SensitivityCard"]["disclaimer"]
    facts = json.loads(next(p for _, n, p in llm.calls if n == "StructurerOutput").split("FAITS :\n", 1)[1])
    product = facts["product"]
    assert product["backtest"]["launches"] == test["launches"] and "points" not in product["backtest"]
    assert product["grid"]["cells"] and product["sensitivities"]["rows"]
    assert "Backtest absent" not in reply_prompt(llm)


def test_short_history_gives_no_backtest_card(make_client):
    # Scénario « Historique trop court » : le motif passe dans la réponse et dans les faits du Structureur.
    events, llm, _ = product_turn(make_client, details=DETAILS)  # deux ans d'historique pour un produit à 3 ans
    found = by_type(events)
    assert "BacktestCard" not in found and all(t in found for t in PRODUCT_TYPES)
    assert "Backtest absent : historique commun trop court pour le backtest" in reply_prompt(llm)
    facts = json.loads(next(p for _, n, p in llm.calls if n == "StructurerOutput").split("FAITS :\n", 1)[1])
    assert facts["product"]["backtest"]["unavailable"].startswith("historique commun trop court")


def test_solving_the_barrier_of_a_shown_product(make_client):
    # Scénarios « Produit affiché » et « Barrière trouvée » : cible = coupon au pair de la ligne 55 % de la grille.
    events = product_turn(make_client, long=True, details=DETAILS)[0]
    canvas, found = canvas_of(events), by_type(events)
    grid = found["PricingGridCard"]["grid"]
    target = grid["cells"][grid["rows"].index(55)][grid["maturities"].index(36)]["fairPct"]
    terms_id = found["TermSheetCard"]["id"]
    events, llm = edit_turn(make_client, canvas, [{"card_id": terms_id, "product_solve": {"target_pct": target}}],
                            "Quelle barrière me donne ce coupon ?")
    cards = {c["type"]: c for c in ready_cards(events)}
    assert sorted(cards) == sorted(ALL_PRODUCT_TYPES)
    assert {c["id"] for c in cards.values()} == {c["id"] for c in canvas if c["type"] in ALL_PRODUCT_TYPES}
    params, stats = cards["TermSheetCard"]["params"], cards["TermSheetCard"]["stats"]
    assert params["protectionBarrierPct"] <= 55 and params["couponRateAnnualPct"] == target
    assert stats["fairCouponPct"] >= target
    reply = events[-2]["text"]
    assert f"barrière de protection : {params['protectionBarrierPct']:g} %, coupon au pair de" in reply
    assert [name for _, name, _ in llm.calls] == READING_CALLS


def test_unreachable_target_leaves_the_product_unchanged(make_client):
    # Scénario « Coupon trop élevé ».
    events = product_turn(make_client, details=DETAILS)[0]
    canvas, terms = canvas_of(events), by_type(events)["TermSheetCard"]
    events, _ = edit_turn(make_client, canvas, [{"card_id": terms["id"], "product_solve": {"target_pct": 80}}],
                          "Quelle barrière me donne 80 % ?", long=False)
    shown = [c for c in ready_cards(events) if c["type"] in ALL_PRODUCT_TYPES]
    assert all(c["params"] == terms["params"] for c in shown if c["type"] == "TermSheetCard")
    assert not any(c["type"] != "TermSheetCard" for c in shown)
    assert "cible de 80 % hors d'atteinte en jouant sur barrière de protection" in events[-2]["text"]


def test_solving_the_maturity_of_a_new_product(make_client):
    # Scénario « Nouveau produit » : maturité la plus courte qui paie une cible basse, 12 mois.
    events, llm, _ = product_turn(make_client, solve={"parameter": "maturity_months", "target_pct": 0.5},
                                  prompt="Phoenix worst-of, trouve la maturité la plus courte qui paie 0,5 %",
                                  details=["terms"])
    terms = by_type(events)["TermSheetCard"]
    assert terms["params"]["maturityMonths"] == 12 and terms["params"]["couponRateAnnualPct"] == 0.5
    assert "Résolution : maturité : 12 mois, coupon au pair de" in reply_prompt(llm)


def test_longer_maturity_removes_the_backtest_card(make_client):
    # Scénario « Maturité allongée » : 4,5 ans d'historique ne donnent aucun lancement à 5 ans.
    canvas = canvas_of(product_turn(make_client, long=True, details=DETAILS)[0])
    terms_id = next(c["id"] for c in canvas if c["type"] == "TermSheetCard")
    events, _ = edit_turn(make_client, canvas, [{"card_id": terms_id, "product": {"maturity_months": 60}}],
                          "Passe à 5 ans")
    backtest_id = next(c["id"] for c in canvas if c["type"] == "BacktestCard")
    assert backtest_id in {e["cardId"] for e in events if e["type"] == "card_pruned"}
    cards = by_type(events)
    assert sorted(cards) == sorted(PRODUCT_TYPES)
    assert cards["PricingGridCard"]["id"] == next(c["id"] for c in canvas if c["type"] == "PricingGridCard")
    assert cards["PricingGridCard"]["grid"]["productMaturity"] == 60
    assert "retirée, historique commun trop court pour le backtest" in events[-2]["text"]


def test_basket_replacement_recomputes_the_six_cards(make_client):
    # Scénario « Valeur remplacée dans le panier », avec l'historique long de la nouvelle valeur.
    canvas = canvas_of(product_turn(make_client, long=True, details=DETAILS)[0])
    basket_id = next(c["id"] for c in canvas if c["type"] == "BasketCard")
    events, _ = edit_turn(make_client, canvas, [{"card_id": basket_id, "remove_rows": ["AMD"], "add_rows": ["AAPL"]}],
                          "Remplace AMD par Apple", tickers=("NVDA", "AAPL", "MSFT"))
    found = by_type(events)
    assert all(t in found for t in ALL_PRODUCT_TYPES)
    assert found["SensitivityCard"]["subjects"] == ["NVDA", "AAPL", "MSFT"]
    assert sorted(u["ticker"] for u in found["SensitivityCard"]["sensitivities"]["underlyings"]) == ["AAPL", "MSFT", "NVDA"]


def test_solve_read_as_a_new_request_targets_the_shown_product(make_client):
    # Cas réel : le modèle léger met la résolution au niveau de la demande (nouvelle analyse, aucun panier cité). Un
    # seul produit affiché : la résolution porte sur lui, sans nouveau panier ni agent.
    events = product_turn(make_client, details=DETAILS)[0]
    canvas, terms = canvas_of(events), by_type(events)["TermSheetCard"]
    llm = ReplayLLMClient({**reading_parts({"product_solve": {"target_pct": 8},
                                              "product_params": {"archetype": "autocall_phoenix"}})})
    client = make_client(jev=ReplayJevClient({"intent": "structuring"}), llm=llm)
    events = stream(client, "Quelle barrière me donne 8 % ?", cards=canvas)
    assert events[types(events).index("routing", 1)]["intent"] == "canvas_edit"
    cards = by_type(events)
    assert cards["TermSheetCard"]["id"] == terms["id"]
    assert [u["ticker"] for u in cards["TermSheetCard"]["underlyings"]] == ["NVDA", "AMD", "MSFT"]
    assert "cible de 8 %" in events[-2]["text"]
    assert [name for _, name, _ in llm.calls] == READING_CALLS


# --- Détails sur demande et ajustements depuis l'affichage réduit (simplify-structuring-response) ----------------

def details_turn(make_client, canvas, details, prompt, long=False):
    """Demande de détails lue comme une nouvelle demande par le modèle léger (nouvelle analyse, intention de
    structuration) : un seul produit affiché, elle porte sur lui."""
    llm = ReplayLLMClient({**reading_parts({"details": details})})
    client = make_client(jev=structuring_jev(), llm=llm)
    if long:
        long_history(client)
    return stream(client, prompt, cards=canvas), llm


def test_stress_asked_later(make_client):
    # Scénario « Détail demandé ensuite » : mêmes chiffres qu'au tour initial, aucun spécialiste.
    canvas = canvas_of(product_turn(make_client)[0])
    assert sorted(c["type"] for c in canvas) == ["PayoffDiagramCard", "ProductSummaryCard"]
    events, llm = details_turn(make_client, canvas, ["stress"], "Montre le stress test de ce produit")
    assert events[types(events).index("routing", 1)]["intent"] == "canvas_edit"
    assert "agent_started" not in types(events) and [n for _, n, _ in llm.calls] == READING_CALLS
    added = ready_cards(events)
    upfront = by_type(product_turn(make_client, details=["stress"])[0])["ScenarioStressCard"]
    assert [c["type"] for c in added] == ["ScenarioStressCard"] and added[0]["id"] == upfront["id"]
    assert added[0]["rows"] == upfront["rows"]
    assert events[-2]["text"] == f"« {added[0]['title']} » : ajoutée."


def test_grid_asked_later(make_client):
    # Scénario « Grille demandée » : cellule du produit mise en évidence.
    canvas = canvas_of(product_turn(make_client, long=True)[0])
    events, _ = details_turn(make_client, canvas, ["grid"], "Montre la grille des coupons", long=True)
    added = ready_cards(events)
    assert [c["type"] for c in added] == ["PricingGridCard"]
    grid = added[0]["grid"]
    assert grid["productRow"] == 60 and grid["productMaturity"] == 36


def test_shown_detail_is_not_added_twice(make_client):
    # Scénario « Carte déjà affichée ».
    canvas = canvas_of(product_turn(make_client, details=["terms"])[0])
    events, _ = details_turn(make_client, canvas, ["terms"], "Montre la term sheet")
    assert events[types(events).index("routing", 1)]["intent"] == "canvas_edit"
    assert ready_cards(events) == []
    assert "term sheet déjà à l'écran" in events[-2]["text"]


def test_basket_asked_later(make_client):
    events = product_turn(make_client)[0]
    summary = by_type(events)["ProductSummaryCard"]
    events, _ = details_turn(make_client, canvas_of(events), ["basket"], "Montre le panier de ce produit")
    added = ready_cards(events)
    assert [c["type"] for c in added] == ["BasketCard"] and added[0]["basketId"] == summary["basketId"]
    assert added[0]["subjects"] == ["NVDA", "AMD", "MSFT"]


def test_unavailable_backtest_asked_later_gives_its_reason(make_client):
    canvas = canvas_of(product_turn(make_client)[0])  # deux ans d'historique pour un produit à 3 ans
    events, _ = details_turn(make_client, canvas, ["backtest"], "Montre le backtest de ce produit")
    assert ready_cards(events) == []
    assert "backtest : historique commun trop court pour le backtest" in events[-2]["text"]


def test_adjusting_from_the_reduced_display(make_client):
    # Scénario « Barrière et fréquence » avec le résumé, le payoff et l'avis seuls à l'écran.
    canvas = canvas_of(product_turn(make_client)[0])
    summary_id = next(c["id"] for c in canvas if c["type"] == "ProductSummaryCard")
    events, llm = edit_turn(make_client, canvas, [{"card_id": summary_id, "product": {
        "protection_barrier_pct": 50, "observation_frequency": "monthly"}}],
        "Baisse la barrière de protection à 50 % et passe en mensuel", long=False)
    assert events[types(events).index("routing", 1)]["intent"] == "canvas_edit"
    cards = ready_cards(events)
    assert sorted(c["id"] for c in cards) == sorted(c["id"] for c in canvas)  # mêmes identifiants, rien d'ajouté
    summary = by_type(events)["ProductSummaryCard"]
    assert summary["params"]["protectionBarrierPct"] == 50 and summary["params"]["observationFrequency"] == "monthly"
    assert summary["lossExample"] == {"performance": -60, "redemption": 40, "american": False}
    reply = events[-2]["text"]
    assert reply.startswith("« Le produit en clair » : ") and "barrière de protection : 60 % → 50 %" in reply
    assert "fréquence d'observation : trimestrielle → mensuelle" in reply
    assert [name for _, name, _ in llm.calls] == READING_CALLS


def test_solving_without_a_term_sheet(make_client):
    # « Quelle barrière me donne 8 % ? » sans term sheet affichée : la résolution porte sur le produit affiché.
    events = product_turn(make_client)[0]
    canvas, summary = canvas_of(events), by_type(events)["ProductSummaryCard"]
    llm = ReplayLLMClient({**reading_parts({"product_solve": {"target_pct": 8},
                                              "product_params": {"archetype": "autocall_phoenix"}})})
    events = stream(make_client(jev=structuring_jev(), llm=llm), "Quelle barrière me donne 8 % ?", cards=canvas)
    assert events[types(events).index("routing", 1)]["intent"] == "canvas_edit"
    cards = by_type(events)
    assert cards["ProductSummaryCard"]["id"] == summary["id"] and "TermSheetCard" not in cards
    assert "cible de 8 %" in events[-2]["text"]


def test_basket_replacement_from_the_reduced_display(make_client):
    # Scénario « Valeur remplacée dans le panier », la BasketCard affichée à la demande.
    canvas = canvas_of(product_turn(make_client, details=["basket"])[0])
    basket_id = next(c["id"] for c in canvas if c["type"] == "BasketCard")
    events, _ = edit_turn(make_client, canvas, [{"card_id": basket_id, "remove_rows": ["AMD"], "add_rows": ["AAPL"]}],
                          "Remplace AMD par Apple", long=False)
    found = by_type(events)
    assert sorted(found) == ["BasketCard", "PayoffDiagramCard", "ProductSummaryCard"]
    assert [u["ticker"] for u in found["ProductSummaryCard"]["underlyings"]] == ["NVDA", "AAPL", "MSFT"]
    assert found["PayoffDiagramCard"]["subjects"] == ["NVDA", "AAPL", "MSFT"]


def test_structurer_card_keeps_two_points_and_one_risk(make_client):
    # Scénario « Avis en clair » : une sortie plus longue que la règle est tronquée sur la carte.
    events, llm, _ = product_turn(make_client)
    opinion = by_type(events)["ThesisSynthesisCard"]
    assert len(STRUCTURER["points"]) == 3
    assert opinion["points"] == STRUCTURER["points"][:2] and opinion["risks"] == STRUCTURER["risks"][:1]
    llm2 = structuring_llm({"archetype": "autocall_phoenix"}, ["NVDA", "AMD", "MSFT"])
    llm2.outputs["StructurerOutput"] = {**STRUCTURER, "risks": ["Dispersion du panier", "Choc initial"]}
    events = stream(make_client(jev=structuring_jev(), llm=llm2), "Structure-moi un Phoenix")
    assert by_type(events)["ThesisSynthesisCard"]["risks"] == ["Dispersion du panier"]
