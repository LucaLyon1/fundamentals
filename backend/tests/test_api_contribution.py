"""POST /api/products/contribution (spec basket-contribution) : le produit recalculé sans chacune de ses valeurs."""
from app import product_service
from tests.test_api_products import make_client

THREE = ["ASML.AS", "SAP.DE", "MC.PA"]


def contribution(client, tickers=THREE, status=200, **params):
    response = client.post("/api/products/contribution", json={"tickers": tickers, "params": params})
    assert response.status_code == status, response.text[:300]
    return response.json()


def price(client, tickers, **params):
    return client.post("/api/products/price", json={"tickers": tickers, "params": params}).json()


def test_produit_entier_et_paniers_reduits_sur_les_memes_tirages(tmp_path):
    # Scénario « Mêmes tirages » : le produit entier est celui du Résultat ; chaque retrait, sur ses tirages, est
    # reproductible, et un worst-of sans une valeur paie moins et perd moins.
    client, _, _ = make_client(tmp_path)
    out = contribution(client)
    whole = price(client, THREE)
    assert out["measure"] == "coupon" and out["fairPct"] == whole["fairCouponPct"]
    assert [r["ticker"] for r in out["rows"]] == THREE
    assert all(r["fairPct"] < out["fairPct"] and r["lossProbability"] <= out["lossProbability"] for r in out["rows"])
    assert contribution(client) == out


def test_valeur_sans_apport_selon_les_seuils(tmp_path, monkeypatch):
    # Scénario « Valeur sans apport » : un retrait qui coûte moins que le seuil, sans perte accrue, est marqué.
    client, _, _ = make_client(tmp_path)
    monkeypatch.setattr(product_service, "NEGLIGIBLE_FAIR", {"coupon": 100.0, "participation": 100.0, "price": 100.0})
    monkeypatch.setattr(product_service, "NEGLIGIBLE_LOSS", 100.0)
    assert all(r["negligible"] for r in contribution(client)["rows"])
    monkeypatch.setattr(product_service, "NEGLIGIBLE_FAIR", {"coupon": 0.0, "participation": 0.0, "price": 0.0})
    monkeypatch.setattr(product_service, "NEGLIGIBLE_SHARE", 0.0)
    assert not any(r["negligible"] for r in contribution(client)["rows"])  # chaque retrait coûte du coupon


def test_valeur_seule_et_produit_invalide(tmp_path):
    client, _, _ = make_client(tmp_path)
    assert contribution(client, tickers=["ASML.AS"])["rows"] == []
    assert contribution(client, tickers=[])["error"] == "aucun sous-jacent"
    assert contribution(client, status=422, maturityMonths=120)["detail"][0]["field"] == "maturityMonths"
