"""Panier thématique (spec theme-basket) : sélection vérifiée contre l'univers, endpoint."""
import json

from fastapi.testclient import TestClient

from app.ai_clients import ReplayLLMClient
from app.main import create_app
from tests.test_api_products import NOW, UNIVERSE, make_client


def theme_client(tmp_path, llm):
    client, _, _ = make_client(tmp_path)
    return TestClient(create_app(UNIVERSE, client.cache, clock=lambda: NOW, products=client.products, llm=llm))


def test_theme_petrole(tmp_path):
    # Scénarios « Thème pétrole » et « Ticker hors univers ».
    llm = ReplayLLMClient({"ThemeOutput": {"understood": "Majors pétrolières.", "picks": [
        {"ticker": "TTE.PA", "reason": "major intégrée"}, {"ticker": "xom", "reason": "major américaine"},
        {"ticker": "TTE.PA", "reason": "doublon"}, {"ticker": "PETR4.SA", "reason": "hors univers"}]}})
    response = theme_client(tmp_path, llm).post("/api/products/theme", json={"text": "pétrole"})
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["available"] and out["understood"] == "Majors pétrolières."
    assert [(p["ticker"], p["reason"]) for p in out["picks"]] == [("TTE.PA", "major intégrée"), ("XOM", "major américaine")]
    assert out["picks"][0]["name"]
    tier, _, prompt = llm.calls[0]
    assert tier == "fast" and json.loads(prompt) == {"theme": "pétrole"}


def test_univers_dans_le_prompt():
    from app.theme_basket import system_prompt
    from app.models import ScreenerStock
    prompt = system_prompt([ScreenerStock(ticker="SHEL.L", name="Shell plc", market="europe", indices=[], sector="Energy")])
    assert "SHEL.L | Shell plc | Energy | europe" in prompt


def test_sans_cle_et_texte_invalide(tmp_path):
    client, _, _ = make_client(tmp_path)  # conftest : clé vide
    out = client.post("/api/products/theme", json={"text": "luxe"}).json()
    assert out == {"available": False, "reason": "clé API Anthropic absente", "understood": None, "picks": []}
    assert client.post("/api/products/theme", json={"text": ""}).status_code == 422
    assert client.post("/api/products/theme", json={"text": "x" * 201}).status_code == 422
