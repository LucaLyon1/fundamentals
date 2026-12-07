"""Produit structuré dans le Terminal (spec product-structurer) : tour de structuration, cartes, ajustement."""
import json
from datetime import timedelta

import numpy as np

from app.ai_clients import ReplayJevClient, ReplayLLMClient
from tests.test_api_terminal import (  # noqa: F401
    NOW, OUTPUTS, READING_CALLS, make_client, ready_cards, reading_parts, reply_prompt, stream, types,
)

STRUCTURER = {"headline": "Coupon généreux pour un risque worst-of réel", "stance": "neutral",
              "points": ["Équilibre correct", "Sensible au choc initial", "Tester une barrière à 55 %"],
              "risks": ["Dispersion du panier"]}
# Cartes toujours émises avec un produit ; la BacktestCard s'y ajoute quand l'historique commun suffit.
PRODUCT_TYPES = ["TermSheetCard", "PayoffDiagramCard", "ScenarioStressCard", "PricingGridCard", "SensitivityCard"]
ALL_PRODUCT_TYPES = ["TermSheetCard", "PayoffDiagramCard", "ScenarioStressCard", "BacktestCard", "PricingGridCard",
                     "SensitivityCard"]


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


def structuring_llm(product: dict, include: list[str], solve: dict | None = None):
    reading = {"basket_params": {"include": include}, "product_params": product,
               **({"product_solve": solve} if solve else {})}
    return ReplayLLMClient({**OUTPUTS, "StructurerOutput": STRUCTURER, **reading_parts(reading),
                            "TickerExtraction": {"tickers": [], "companies": []}}, reply=["Voici ", "le produit."])


def structuring_jev(**extra):
    return ReplayJevClient({"intent": "structuring", "include_*": 0.9, **extra})


def by_type(events):
    return {c["type"]: c for c in ready_cards(events)}


def product_turn(make_client, product=None, include=("NVDA", "AMD", "MSFT"), prompt="Structure-moi un Phoenix",
                 long=False, solve=None):
    llm = structuring_llm(product or {"archetype": "autocall_phoenix"}, list(include), solve)
    jev = structuring_jev(**{"include_product-*": 0.1, "include_basket-*": 0.1})
    client = make_client(jev=jev, llm=llm)
    if long:
        long_history(client)
    return stream(client, prompt), llm, jev


def test_phoenix_on_three_named_stocks(make_client):
    # Scénarios « Phoenix sur trois valeurs citées », « Phoenix sans autre précision », « Ordre du canvas » et
    # « Carte du Structureur ».
    events, llm, jev = product_turn(make_client)
    decided = events[1]
    assert decided["intent"] == "structuring" and decided["tickers"] == ["NVDA", "AMD", "MSFT"]
    assert decided["agents"][:2] == ["structurer", "financial_analyst"]
    assert not any(k == "needs_structurer" for call in jev.calls for k in call[1])
    simulation = [e["status"] for e in events if e["type"] == "data_fetching" and e["key"] == "product"]
    assert simulation == ["started", "done"]
    cards = ready_cards(events)
    assert [c["type"] for c in cards[:2]] == ["TermSheetCard", "BasketCard"]  # forcées malgré Jev, term sheet en tête
    found = by_type(events)
    assert all(t in found for t in PRODUCT_TYPES)
    terms = found["TermSheetCard"]
    assert terms["title"] == "Autocall Phoenix worst-of · 3 ans"
    assert terms["params"]["protectionBarrierPct"] == 60 and "protection_barrier_pct" in terms["params"]["defaults"]
    assert [u["ticker"] for u in terms["underlyings"]] == ["NVDA", "AMD", "MSFT"]
    assert terms["stats"]["fairCouponPct"] > 0 and len(terms["stats"]["observations"]) == 12
    assert terms["basketId"] == found["BasketCard"]["basketId"]
    assert all(found[t]["productId"] == terms["productId"] and "Simulation indicative" in found[t]["disclaimer"]
               for t in PRODUCT_TYPES)
    assert [r["id"] for r in found["ScenarioStressCard"]["rows"]] == ["central", "vol", "correlation", "shock", "rate"]
    # Le Structureur lit le produit, signe sa carte et n'a pas de visuel.
    prompt = next(p for _, name, p in llm.calls if name == "StructurerOutput")
    facts = json.loads(prompt.split("FAITS :\n", 1)[1])
    assert facts["product"]["stats"]["fairCouponPct"] > 0 and "basketMetrics" in facts
    opinion = next(c for c in cards if c["type"] == "ThesisSynthesisCard" and c["agent"] == "structurer")
    assert opinion["title"] == "Synthèse Structureur"
    assert not any(c["type"] == "AgentVisualCard" and c["agent"] == "structurer" for c in cards)


def test_reverse_convertible_on_one_stock(make_client):
    # Scénario « Reverse convertible sur une seule valeur ».
    events, _, _ = product_turn(make_client, {"archetype": "barrier_reverse_convertible", "maturity_months": 12},
                                include=["NVDA"], prompt="Price-moi une reverse convertible 1 an sur NVDA")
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
    assert not any(c["type"] in PRODUCT_TYPES for c in ready_cards(events))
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
    canvas = canvas_of(product_turn(make_client)[0])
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
    canvas = canvas_of(product_turn(make_client, {"archetype": "autocall_phoenix", "protection_barrier_pct": 55})[0])
    terms_id = next(c["id"] for c in canvas if c["type"] == "TermSheetCard")
    llm = ReplayLLMClient({**reading_parts({"edits": [{"card_id": terms_id, "product": {"archetype": "athena"}}],
                                              "needs_new_analysis": False})})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), "Passe en Athena", cards=canvas)
    params = next(c for c in ready_cards(events) if c["type"] == "TermSheetCard")["params"]
    assert params["archetype"] == "athena" and params["observationFrequency"] == "annual"
    assert params["protectionBarrierPct"] == 60 and params.get("couponBarrierPct") is None


def test_basket_replacement_recomputes_the_product(make_client):
    # Scénario « Valeur remplacée dans le panier ».
    canvas = canvas_of(product_turn(make_client)[0])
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
    canvas = canvas_of(product_turn(make_client)[0])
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
    # Scénarios « Tour complet », « Cohérence avec la term sheet » et faits du Structureur.
    events, llm, _ = product_turn(make_client, long=True)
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
    events, llm, _ = product_turn(make_client)  # deux ans d'historique pour un produit à 3 ans
    found = by_type(events)
    assert "BacktestCard" not in found and all(t in found for t in PRODUCT_TYPES)
    assert "Backtest absent : historique commun trop court pour le backtest" in reply_prompt(llm)
    facts = json.loads(next(p for _, n, p in llm.calls if n == "StructurerOutput").split("FAITS :\n", 1)[1])
    assert facts["product"]["backtest"]["unavailable"].startswith("historique commun trop court")


def test_solving_the_barrier_of_a_shown_product(make_client):
    # Scénarios « Produit affiché » et « Barrière trouvée » : cible = coupon au pair de la ligne 55 % de la grille.
    events = product_turn(make_client, long=True)[0]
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
    events = product_turn(make_client)[0]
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
                                  prompt="Phoenix worst-of, trouve la maturité la plus courte qui paie 0,5 %")
    terms = by_type(events)["TermSheetCard"]
    assert terms["params"]["maturityMonths"] == 12 and terms["params"]["couponRateAnnualPct"] == 0.5
    assert "Résolution : maturité : 12 mois, coupon au pair de" in reply_prompt(llm)


def test_longer_maturity_removes_the_backtest_card(make_client):
    # Scénario « Maturité allongée » : 4,5 ans d'historique ne donnent aucun lancement à 5 ans.
    canvas = canvas_of(product_turn(make_client, long=True)[0])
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
    canvas = canvas_of(product_turn(make_client, long=True)[0])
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
    events = product_turn(make_client)[0]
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
