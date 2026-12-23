"""POST /api/products/backtest et /backtest/commentary (spec product-backtest)."""
import json

from fastapi.testclient import TestClient

from app.ai_clients import ReplayLLMClient
from app.main import create_app
from app.product_service import ProductService
from tests.test_api_products import NOW, UNIVERSE, diagnosis, make_client, price

BASKET = ["ASML.AS", "SAP.DE"]
RC = {"archetype": "barrier_reverse_convertible"}  # 12 mois : plusieurs rolls sur les 3 ans du fixture


def backtest(client, tickers, horizon="max", status=200, path="/api/products/backtest", **params):
    response = client.post(path, json={"tickers": tickers, "params": params, "horizon": horizon})
    assert response.status_code == status, response.text
    return response.json()


def test_coupon_au_pair_applique_et_resultat_reproductible(tmp_path):
    # Scénarios « Coupon non saisi » et « Même résultat à chaque appel ».
    client, _, _ = make_client(tmp_path)
    out = backtest(client, BASKET, **RC)
    assert out["error"] is None and out["referenceSource"] == "fair"
    assert out["result"]["referencePct"] == diagnosis(client, BASKET, **RC)["stats"]["fairCouponPct"]
    assert out["result"]["rollsDone"] >= 2 and out["result"]["basketCurve"][0]["value"] == 100
    assert backtest(client, BASKET, **RC) == out


def test_coupon_saisi(tmp_path):
    client, _, _ = make_client(tmp_path)
    out = backtest(client, BASKET, couponRateAnnualPct=6.5, **RC)
    assert out["referenceSource"] == "user" and out["result"]["referencePct"] == 6.5


def test_aucun_appel_source_apres_le_calcul_du_produit(tmp_path):
    client, history, profile = make_client(tmp_path)
    price(client, BASKET, **RC)
    history.calls.clear()
    profile.calls.clear()
    backtest(client, BASKET, 10, **RC)
    assert history.calls == [] and profile.calls == []


def test_historique_trop_court(tmp_path):
    # Scénario « Aucun roll terminé » : 5 ans de maturité, rappel à 150 % jamais atteint, 3 ans d'historique.
    client, _, _ = make_client(tmp_path)
    out = backtest(client, BASKET, maturityMonths=60, autocallBarrierPct=150)
    assert out["result"] is None and "5 ans" in out["error"] and "aucun produit" in out["error"]


def test_refus_sans_valeur_au_pair(tmp_path, monkeypatch):
    client, _, _ = make_client(tmp_path)
    original = ProductService._simulate

    def without_fair(self, ctx):
        entry = original(self, ctx)
        none = {"reference_coupon_pct": None, "fair_participation_pct": None, "fair_price_pct": None}
        return {**entry, "stats": entry["stats"].model_copy(update=none)}

    monkeypatch.setattr(ProductService, "_simulate", without_fair)
    out = backtest(client, BASKET, **RC)
    assert out["result"] is None and "au pair" in out["error"]


def test_horizon_refuse(tmp_path):
    # Scénario « Horizon refusé ».
    client, _, _ = make_client(tmp_path)
    detail = backtest(client, BASKET, 7, status=422)["detail"]
    assert detail == [{"field": "horizon", "message": "horizon : 5, 10 ou 20 ans, ou max"}]


def test_commentaire_redige_sur_les_chiffres_du_serveur(tmp_path):
    # Scénario « Commentaire rédigé ».
    llm = ReplayLLMClient({"BacktestCommentary": {"text": " Le produit roulé fait mieux que le panier. "}})
    client, _, _ = make_client(tmp_path)
    app = create_app(UNIVERSE, client.cache, clock=lambda: NOW, products=client.products, llm=llm)
    out = backtest(TestClient(app), BASKET, path="/api/products/backtest/commentary", **RC)
    assert out == {"available": True, "text": "Le produit roulé fait mieux que le panier."}
    tier, name, prompt = llm.calls[0]
    facts = json.loads(prompt)
    assert tier == "fast" and name == "BacktestCommentary"
    assert "referencePct" in facts["result"] and "productCurve" not in facts["result"]


def test_commentaire_indisponible_sans_cle_ou_sur_echec(tmp_path):
    # Scénario « Clé API absente » : les tests vident ANTHROPIC_API_KEY.
    client, _, _ = make_client(tmp_path)
    out = backtest(client, BASKET, path="/api/products/backtest/commentary", **RC)
    assert out == {"available": False, "text": None}
    failing = ReplayLLMClient({"BacktestCommentary": TimeoutError("trop lent")})
    app = create_app(UNIVERSE, client.cache, clock=lambda: NOW, products=client.products, llm=failing)
    assert backtest(TestClient(app), BASKET, path="/api/products/backtest/commentary", **RC)["available"] is False
