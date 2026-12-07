"""Produit structuré dans le Terminal (spec product-structurer) : tour de structuration, cartes, ajustement."""
import json

from app.ai_clients import ReplayJevClient, ReplayLLMClient
from tests.test_api_terminal import OUTPUTS, make_client, ready_cards, reply_prompt, stream, types  # noqa: F401

STRUCTURER = {"headline": "Coupon généreux pour un risque worst-of réel", "stance": "neutral",
              "points": ["Équilibre correct", "Sensible au choc initial", "Tester une barrière à 55 %"],
              "risks": ["Dispersion du panier"]}
PRODUCT_TYPES = ["TermSheetCard", "PayoffDiagramCard", "ScenarioStressCard"]


def structuring_llm(product: dict, include: list[str]):
    return ReplayLLMClient({**OUTPUTS, "StructurerOutput": STRUCTURER,
                            "RequestReading": {"basket_params": {"include": include}, "product_params": product},
                            "TickerExtraction": {"tickers": [], "companies": []}}, reply=["Voici ", "le produit."])


def structuring_jev(**extra):
    return ReplayJevClient({"intent": "structuring", "include_*": 0.9, **extra})


def by_type(events):
    return {c["type"]: c for c in ready_cards(events)}


def product_turn(make_client, product=None, include=("NVDA", "AMD", "MSFT"), prompt="Structure-moi un Phoenix"):
    llm = structuring_llm(product or {"archetype": "autocall_phoenix"}, list(include))
    jev = structuring_jev(**{"include_product-*": 0.1, "include_basket-*": 0.1})
    client = make_client(jev=jev, llm=llm)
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
            for c in ready_cards(events) if c["type"] in PRODUCT_TYPES + ["BasketCard"] or c.get("basketId")]


def test_adjusting_the_product_replaces_its_cards_in_place(make_client):
    # Scénario « Barrière et fréquence ».
    canvas = canvas_of(product_turn(make_client)[0])
    terms_id = next(c["id"] for c in canvas if c["type"] == "TermSheetCard")
    llm = ReplayLLMClient({"RequestReading": {"edits": [
        {"card_id": terms_id, "product": {"protection_barrier_pct": 50, "observation_frequency": "monthly"}},
        {"card_id": terms_id.replace("-terms", "-payoff"), "product": {"protection_barrier_pct": 50}},
    ], "needs_new_analysis": False}})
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
    assert [name for _, name, _ in llm.calls] == ["RequestReading"]  # aucun agent


def test_changing_the_mechanism_resets_its_defaults(make_client):
    canvas = canvas_of(product_turn(make_client, {"archetype": "autocall_phoenix", "protection_barrier_pct": 55})[0])
    terms_id = next(c["id"] for c in canvas if c["type"] == "TermSheetCard")
    llm = ReplayLLMClient({"RequestReading": {"edits": [{"card_id": terms_id, "product": {"archetype": "athena"}}],
                                              "needs_new_analysis": False}})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), "Passe en Athena", cards=canvas)
    params = next(c for c in ready_cards(events) if c["type"] == "TermSheetCard")["params"]
    assert params["archetype"] == "athena" and params["observationFrequency"] == "annual"
    assert params["protectionBarrierPct"] == 60 and params.get("couponBarrierPct") is None


def test_basket_replacement_recomputes_the_product(make_client):
    # Scénario « Valeur remplacée dans le panier ».
    canvas = canvas_of(product_turn(make_client)[0])
    basket_id = next(c["id"] for c in canvas if c["type"] == "BasketCard")
    llm = ReplayLLMClient({"RequestReading": {"edits": [{"card_id": basket_id, "remove_rows": ["AMD"],
                                                         "add_rows": ["AAPL"]}], "needs_new_analysis": False}})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), "Remplace AMD par Apple",
                    cards=canvas)
    found = by_type(events)
    assert all(t in found for t in PRODUCT_TYPES + ["BasketCard"])
    assert [u["ticker"] for u in found["TermSheetCard"]["underlyings"]] == ["NVDA", "AAPL", "MSFT"]
    assert found["PayoffDiagramCard"]["subjects"] == ["NVDA", "AAPL", "MSFT"]


def test_removed_basket_removes_the_product(make_client):
    canvas = canvas_of(product_turn(make_client)[0])
    basket_id = next(c["id"] for c in canvas if c["type"] == "BasketCard")
    llm = ReplayLLMClient({"RequestReading": {"edits": [{"card_id": basket_id, "remove_rows": ["AMD", "MSFT"]}],
                                              "needs_new_analysis": False}})
    events = stream(make_client(jev=ReplayJevClient({"intent": "general"}), llm=llm), "Retire AMD et MSFT",
                    cards=canvas)
    pruned = {e["cardId"] for e in events if e["type"] == "card_pruned"}
    assert {c["id"] for c in canvas if c["type"] in PRODUCT_TYPES} <= pruned
