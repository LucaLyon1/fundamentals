"""POST /api/products/price et GET /api/products/config (spec product-builder) : sous-jacents, calcul, erreurs."""
import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.basket_data import BasketData
from app.cache import Cache
from app.main import create_app
from app.markets import load_universe
from app.product_service import ProductService
from tests.conftest import FIXTURES

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
UNIVERSE = load_universe()
PROFILE = json.loads((FIXTURES / "AAPL.json").read_text(encoding="utf-8"))
OUTSIDE = "HO.PA"  # Thales : hors des cinq indices


def closes(seed: int, start: datetime = NOW, years: float = 3.0) -> list[list]:
    """Clôtures de semaine synthétiques (marche aléatoire à 25 % de volatilité), jusqu'à `start`."""
    days = [start.date() - timedelta(days=i) for i in range(int(years * 365.25), -1, -1)]
    days = [d for d in days if d.weekday() < 5]
    steps = np.random.default_rng(seed).normal(0.0002, 0.25 / np.sqrt(252), len(days))
    return [[d.isoformat(), round(float(c), 4)] for d, c in zip(days, 100 * np.exp(np.cumsum(steps)))]


class FakeHistory:
    def __init__(self, fail: set[str] = frozenset()):
        self.calls: list[str] = []
        self.fail = fail

    def __call__(self, ticker: str, period: str) -> list[list]:
        self.calls.append(ticker)
        if ticker in self.fail:
            raise ConnectionError("Yahoo ne répond pas")
        return closes(sum(map(ord, ticker)))


class FakeProfile:
    def __init__(self, fail: bool = False):
        self.calls: list[str] = []
        self.fail = fail

    def __call__(self, ticker: str) -> dict:
        self.calls.append(ticker)
        if self.fail:
            raise ConnectionError("Yahoo ne répond pas")
        info = {**PROFILE["info"], "longName": "Thales S.A.", "currency": "EUR", "sector": "Industrials",
                "exchangeTimezoneName": "Europe/Paris", "dividendYield": 1.2}
        return {**PROFILE, "ticker": ticker, "info": info}


def make_client(tmp_path, history: FakeHistory | None = None, profile: FakeProfile | None = None):
    cache = Cache(tmp_path / "c.sqlite3")
    history, profile = history or FakeHistory(), profile or FakeProfile()
    data = BasketData(UNIVERSE, cache, fetch_history=history, sleep=lambda s: None, clock=lambda: NOW)
    service = ProductService(data, fetch_profile=profile)
    client = TestClient(create_app(UNIVERSE, cache, clock=lambda: NOW, products=service))
    client.cache = cache
    return client, history, profile


def price(client, tickers, status=200, **params):
    response = client.post("/api/products/price", json={"tickers": tickers, "params": params})
    assert response.status_code == status, response.text
    return response.json()


def test_meme_produit_meme_resultat(tmp_path):
    # Scénarios « Même produit, même résultat » et « Formulaire d'un Phoenix ».
    client, history, _ = make_client(tmp_path)
    first = price(client, ["ASML.AS", "SAP.DE", "MC.PA"])
    assert price(client, ["ASML.AS", "SAP.DE", "MC.PA"]) == first
    assert history.calls == ["ASML.AS", "SAP.DE", "MC.PA"]  # historiques complets gardés 24 h
    assert first["error"] is None and first["fairCouponPct"] > 0
    terms = first["terms"]
    assert (terms["archetype"], terms["basketMode"], terms["maturityMonths"], terms["observationFrequency"],
            terms["autocallStepDownFrequency"]) == ("autocall_phoenix", "worst_of", 36, "quarterly", "observation")
    u = first["underlyings"][0]
    assert u["ticker"] == "ASML.AS" and u["status"] == "ok" and u["inUniverse"] and u["vol252"] > 0
    assert u["initialLevel"] == closes(sum(map(ord, "ASML.AS")))[-1][1]
    assert first["rate"]["label"] == "Taux de repli" and first["provenance"]["sources"]


def test_valeur_seule_et_equiponderee(tmp_path):
    # Scénarios « Un seul sous-jacent » et « Passage en équipondéré ».
    client, _, _ = make_client(tmp_path)
    assert price(client, ["TTE.PA"], basketMode="worst_of")["terms"]["basketMode"] == "single"
    worst = price(client, ["ASML.AS", "SAP.DE", "MC.PA"])
    equal = price(client, ["ASML.AS", "SAP.DE", "MC.PA"], basketMode="equally_weighted")
    assert equal["terms"]["basketMode"] == "equally_weighted"
    assert equal["fairCouponPct"] < worst["fairCouponPct"]  # moins risqué que le worst-of


def test_valeur_hors_univers_recuperee_une_fois(tmp_path):
    # Scénario « Valeur cotée hors des indices ».
    client, history, profile = make_client(tmp_path)
    first = price(client, ["ASML.AS", OUTSIDE])
    price(client, ["ASML.AS", OUTSIDE], couponRateAnnualPct=8)
    assert profile.calls == [OUTSIDE] and history.calls.count(OUTSIDE) == 1
    thales = first["underlyings"][1]
    assert (thales["name"], thales["inUniverse"], thales["status"], thales["currency"], thales["sector"],
            thales["market"]) == ("Thales S.A.", False, "ok", "EUR", "Industrials", "europe")
    assert first["error"] is None and first["fairCouponPct"] > 0


def test_recuperation_en_echec(tmp_path):
    # Scénario « Récupération en échec » : la ligne et le résultat le disent, sans erreur du service.
    client, _, _ = make_client(tmp_path, profile=FakeProfile(fail=True))
    out = price(client, ["ASML.AS", OUTSIDE])
    assert [u["status"] for u in out["underlyings"]] == ["ok", "unavailable"]
    assert out["error"] == f"données manquantes pour {OUTSIDE}" and out["fairCouponPct"] is None
    client, _, _ = make_client(tmp_path / "b", history=FakeHistory(fail={"SAP.DE"}))
    assert price(client, ["SAP.DE"])["error"] == "données manquantes pour SAP.DE"


def test_coupon_saisi(tmp_path):
    # Scénario « Coupon saisi » : coupon au pair et valeur au coupon de 8 %.
    client, _, _ = make_client(tmp_path)
    out = price(client, ["ASML.AS", "SAP.DE"], couponRateAnnualPct=8)
    assert out["fairCouponPct"] > 0 and out["valueAtCouponPct"] is not None
    assert (out["valueAtCouponPct"] < 100) == (8 < out["fairCouponPct"])  # coupon sous le pair : valeur sous 100


def test_correlation_inconnue(tmp_path):
    # Scénario « Corrélation inconnue » : deux historiques sans séances communes.
    client, _, _ = make_client(tmp_path)
    cache_history = {"ASML.AS": closes(1), "SAP.DE": closes(2, start=NOW - timedelta(days=4 * 365), years=2)}
    for t, rows in cache_history.items():
        client.cache.write_on_demand(f"history_long:{t}:max", "history_long", rows, NOW)
    out = price(client, ["ASML.AS", "SAP.DE"])
    assert out["error"] == "corrélation impossible à estimer entre ASML.AS et SAP.DE : moins de 60 rendements communs"


def test_echeanciers(tmp_path):
    # Scénarios « Dégressivité annuelle » et « Échéancier d'une Athena annuelle de 3 ans ».
    client, _, _ = make_client(tmp_path)
    phoenix = price(client, [], autocallStepDownPct=5, autocallStepDownFrequency="annual")
    assert phoenix["error"] == "aucun sous-jacent"
    rows = phoenix["schedule"]
    assert [r["autocallBarrierPct"] for r in rows] == [100] * 4 + [95] * 4 + [90] * 3 + [None]
    assert rows[-1] == {"index": 12, "month": 36, "maturity": True, "autocallBarrierPct": None, "couponBarrierPct": 70}
    athena = price(client, [], archetype="athena")["schedule"]
    assert [(r["month"], r["autocallBarrierPct"], r["couponBarrierPct"]) for r in athena] == [
        (12, 100, None), (24, 100, None), (36, None, None)]


@pytest.mark.parametrize(("params", "field", "message"), [
    ({"maturityMonths": 120}, "maturityMonths", "maturité : de 12 à 96 mois"),
    ({"maturityMonths": 20, "observationFrequency": "semi_annual"}, "maturityMonths", "maturité : un multiple de 6 mois"),
    ({"couponBarrierPct": 105}, "couponBarrierPct", "barrière de coupon : pas au-dessus de la barrière de rappel"),
    ({"archetype": "capital_protected_note"}, "archetype", "mécanisme : Autocall Phoenix ou Athena"),
])
def test_parametres_invalides(tmp_path, params, field, message):
    # Scénarios « Paramètre hors bornes », « Maturité incompatible » et « Barrière de coupon trop haute ».
    client, history, _ = make_client(tmp_path)
    detail = price(client, ["ASML.AS"], status=422, **params)["detail"]
    assert {"field": field, "message": message} in detail
    assert history.calls == []


def test_bornes_et_defauts_servis(tmp_path):
    client, _, _ = make_client(tmp_path)
    config = client.get("/api/products/config").json()
    assert config["bounds"]["maturityMonths"] == [12, 96]
    assert config["defaults"]["athena"]["observationFrequency"] == "annual"
    assert set(config["defaults"]) == {"autocall_phoenix", "athena"}
