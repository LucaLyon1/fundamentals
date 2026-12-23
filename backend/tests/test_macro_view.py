"""Vue macro composée (spec macro-composer) : cartes vérifiées contre le catalogue, endpoint."""
import json

from fastapi.testclient import TestClient

from app.ai_clients import ReplayLLMClient
from app.macro import ECONOMY_SERIES, MARKET_SERIES, VALUATION_SERIES
from app.macro_view import CATALOG, system_prompt
from app.main import create_app
from tests.test_api_products import NOW, UNIVERSE, make_client


def test_catalogue_complet():
    ids = [i for i, _, _ in CATALOG]
    assert len(ids) == len(set(ids)) == len(VALUATION_SERIES) + len(MARKET_SERIES) + len(ECONOMY_SERIES) + 1
    assert all(f"- {i} :" in system_prompt() for i in ids)


def test_vue_inflation(tmp_path):
    # Scénarios « Vue inflation » et « Carte inconnue ».
    llm = ReplayLLMClient({"MacroViewOutput": {
        "cards": ["us-cpi", "us-core-pce", "us10y-breakeven", "us-cpi", "pmi-chine"],
        "understood": "Inflation américaine.", "unsupported": ["sondages d'entreprises"]}})
    client, _, _ = make_client(tmp_path)
    app = TestClient(create_app(UNIVERSE, client.cache, clock=lambda: NOW, products=client.products, llm=llm))
    out = app.post("/api/macro/view", json={"text": "suivre l'inflation"}).json()
    assert out == {"available": True, "reason": None, "understood": "Inflation américaine.",
                   "cards": ["us-cpi", "us-core-pce", "us10y-breakeven"],
                   "unsupported": ["sondages d'entreprises", "pmi-chine"]}
    assert json.loads(llm.calls[0][2]) == {"demande": "suivre l'inflation"}


def test_sans_cle_et_texte_invalide(tmp_path):
    client, _, _ = make_client(tmp_path)
    assert client.post("/api/macro/view", json={"text": "taux"}).json()["reason"] == "clé API Anthropic absente"
    assert client.post("/api/macro/view", json={"text": ""}).status_code == 422
