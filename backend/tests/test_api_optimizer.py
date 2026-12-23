"""POST /api/products/optimize (spec product-optimizer)."""
import json

import pytest
from fastapi.testclient import TestClient

from app.ai_clients import ReplayLLMClient
from app.main import create_app
from tests.test_api_products import NOW, UNIVERSE, diagnosis, make_client

BASKET = ["ASML.AS", "SAP.DE", "MC.PA"]
SPEC = {"objective": {"metric": "fair", "direction": "max"},
        "free": [{"param": "protection_barrier_pct", "min": 50, "max": 70}],
        "constraints": [{"metric": "loss_probability", "op": "max", "value": 100}],
        "understood": "Maximiser le coupon au pair, protection de 50 à 70 %.", "unsupported": []}


def client_with(tmp_path, llm):
    client, _, _ = make_client(tmp_path)
    return client, TestClient(create_app(UNIVERSE, client.cache, clock=lambda: NOW, products=client.products, llm=llm))


def ask(client, objective, status=200, tickers=BASKET, **params):
    response = client.post("/api/products/optimize", json={"tickers": tickers, "params": params, "objective": objective})
    assert response.status_code == status, response.text
    return response.json()


def test_proposition_et_produit_actuel(tmp_path):
    # Scénarios « Proposition » et « Même chiffre que le Diagnostic ».
    llm = ReplayLLMClient({"OptimizerSpec": SPEC})
    base, client = client_with(tmp_path, llm)
    out = ask(client, "maximiser le coupon avec une protection entre 50 et 70 %")
    assert out["available"] and out["error"] is None and out["metric"] == "fair"
    assert out["axes"] == {"protection_barrier_pct": [50, 55, 60, 65, 70]}
    result = out["result"]
    assert result["met"] and result["tried"] == 5 and result["best"]["params"] == {"protection_barrier_pct": 70}
    stats = diagnosis(base, BASKET)["stats"]
    assert result["current"]["fairPct"] == stats["fairCouponPct"]
    assert result["current"]["lossProbability"] == stats["lossProbability"]
    system_prompt_input = json.loads(llm.calls[0][2])
    assert system_prompt_input == {"objectif": "maximiser le coupon avec une protection entre 50 et 70 %"}


def test_objectif_refuse_parametre_sans_objet(tmp_path):
    # Scénario « Paramètre sans objet ».
    spec = {**SPEC, "free": [{"param": "coupon_barrier_pct", "min": 50, "max": 80}]}
    _, client = client_with(tmp_path, ReplayLLMClient({"OptimizerSpec": spec}))
    out = ask(client, "faire varier la barrière de coupon", archetype="barrier_reverse_convertible")
    assert out["result"] is None and "aucun paramètre libre" in out["error"]
    assert out["unsupported"] == ["barrière de coupon"]


def test_indisponible_sans_cle(tmp_path):
    # Scénario « Clé absente ».
    client, _, _ = make_client(tmp_path)
    assert ask(client, "maximiser le coupon") == {
        "available": False, "reason": "clé API Anthropic absente", "understood": None, "unsupported": [],
        "metric": None, "direction": None, "axes": {}, "constraints": [], "error": None, "result": None}


def test_produit_incalculable(tmp_path):
    _, client = client_with(tmp_path, ReplayLLMClient({"OptimizerSpec": SPEC}))
    out = ask(client, "maximiser le coupon", tickers=[])
    assert out["result"] is None and out["error"] == "aucun sous-jacent"


@pytest.mark.parametrize("objective", ["", "x" * 501])
def test_objectif_vide_ou_trop_long(tmp_path, objective):
    # Scénario « Objectif vide ».
    client, _, _ = make_client(tmp_path)
    ask(client, objective, status=422)
