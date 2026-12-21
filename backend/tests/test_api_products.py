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
from app.models import PricePoint, StockDetails, StockDetailsRecord, StockSnapshot, TargetRange
from app.product_service import ProductService
from app.universe import members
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
    ({"archetype": "shark_fin", "knockOutBarrierPct": 100}, "knockOutBarrierPct",
     "barrière désactivante : de 101 à 200 %"),
    ({"archetype": "bonus_certificate", "capPct": 110}, "capPct", "cap : pas sous le bonus"),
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
    assert set(config["defaults"]) == {"autocall_phoenix", "athena", "barrier_reverse_convertible",
                                       "capital_protected_note", "shark_fin", "discount_certificate",
                                       "bonus_certificate"}
    assert config["defaults"]["shark_fin"] == {"maturityMonths": 24, "capitalProtectionFloorPct": 100,
                                               "knockOutBarrierPct": 140, "barrierObservation": "european",
                                               "rebatePct": 2}
    assert config["bounds"]["rebatePct"] == [0, 30]


def test_nouveaux_mecanismes(tmp_path):
    # Scénarios « Maturité libre sans fréquence », « Mécanisme inconnu », « Participation d'un shark fin » et
    # « Prix juste d'un discount ».
    client, _, _ = make_client(tmp_path)
    basket = ["ASML.AS", "SAP.DE", "MC.PA"]
    discount = price(client, basket, archetype="discount_certificate", maturityMonths=20)
    assert discount["error"] is None and discount["terms"]["maturityMonths"] == 20
    assert 0 < discount["fairPricePct"] < 100 and discount["fairCouponPct"] is None
    assert [(r["month"], r["maturity"]) for r in discount["schedule"]] == [(20, True)]
    shark = price(client, basket, archetype="shark_fin")
    assert shark["fairParticipationPct"] > 0 and shark["fairPricePct"] is None and shark["fairCouponPct"] is None
    brc = price(client, basket, archetype="barrier_reverse_convertible", couponRateAnnualPct=8)
    assert brc["fairCouponPct"] > 0 and brc["valueAtCouponPct"] is not None
    bonus = price(client, basket, archetype="bonus_certificate")
    assert bonus["fairPricePct"] > 0 and not bonus["noFairValue"]
    detail = price(client, basket, status=422, archetype="warrant")["detail"]
    assert detail[0]["loc"][-1] == "archetype"


# --- Diagnostic (spec product-diagnosis) -------------------------------------------------------

def diagnosis(client, tickers, status=200, **params):
    response = client.post("/api/products/diagnosis", json={"tickers": tickers, "params": params})
    assert response.status_code == status, response.text
    return response.json()


def test_diagnostic_du_worst_of(tmp_path):
    # Scénarios « Même produit, même diagnostic », « Cohérence avec le sous-onglet Produit », « Panier de trois
    # valeurs » et « Somme des rappels ».
    client, _, _ = make_client(tmp_path)
    basket = ["ASML.AS", "SAP.DE", "MC.PA"]
    first = diagnosis(client, basket)
    assert diagnosis(client, basket) == first
    assert first["error"] is None
    assert first["stats"]["referenceCouponPct"] == price(client, basket)["fairCouponPct"]
    b = first["basket"]
    assert b["count"] == 3 and b["upsideCount"] == sum(u["upsidePct"] is not None for u in first["underlyings"])
    assert -1 < b["meanCorrelation"] < 1 and (b["correlationMethod"], b["correlationWindow"]) == ("daily", "1 an")
    profile = first["profile"]
    assert profile["label"] in ("prudent", "balanced", "aggressive")
    assert [f["id"] for f in profile["factors"]] == ["volatility", "correlation", "loss"]
    assert profile["factors"][2]["value"] == first["stats"]["lossProbability"]
    risk = first["riskWorstOf"]
    assert [a["ticker"] for a in risk["assets"]] == basket
    assert sum(a["worstProbability"] for a in risk["assets"]) == pytest.approx(100)
    rows = first["stats"]["observations"]
    assert len(rows) == 12 and sum(r["recallProbability"] for r in rows) == pytest.approx(100)
    assert first["stats"]["expectedLifeYears"] > 0


def test_diagnostic_equipondere_et_valeur_seule(tmp_path):
    # Scénarios « Panier équipondéré » et « Un seul sous-jacent ».
    client, _, _ = make_client(tmp_path)
    equal = diagnosis(client, ["ASML.AS", "SAP.DE", "MC.PA"], basketMode="equally_weighted")
    assert equal["riskWorstOf"] is None and equal["stats"] is not None
    assert [f["id"] for f in equal["profile"]["factors"]] == ["volatility", "correlation", "loss"]
    single = diagnosis(client, [OUTSIDE])
    assert single["riskWorstOf"] is None and single["basket"]["meanCorrelation"] is None
    assert single["basket"]["sectors"] == ["Industrials"]


def test_diagnostic_des_nouveaux_mecanismes(tmp_path):
    # Scénarios « Indicateurs d'un shark fin », « Barrière du bonus » et « Prix juste identique ».
    client, _, _ = make_client(tmp_path)
    basket = ["ASML.AS", "SAP.DE", "MC.PA"]
    shark = diagnosis(client, basket, archetype="shark_fin")["stats"]
    assert shark["fairParticipationPct"] > 0 and shark["knockOutProbability"] is not None
    assert (shark["earlyRecallProbability"], shark["couponRatio"], shark["protectionBreachProbability"],
            shark["referenceCouponPct"]) == (None, None, None, None)
    assert shark["expectedLifeYears"] == 2
    bonus = diagnosis(client, basket, archetype="bonus_certificate")
    assert bonus["stats"]["protectionBreachProbability"] > 0 and bonus["stats"]["knockOutProbability"] is None
    assert bonus["riskWorstOf"] is not None  # barrière du bonus : risque de chaque valeur sous la barrière
    discount = diagnosis(client, basket, archetype="discount_certificate")
    assert discount["riskWorstOf"] is None and discount["stats"]["observations"][0]["couponProbability"] is None
    assert discount["stats"]["fairPricePct"] == price(client, basket, archetype="discount_certificate")["fairPricePct"]


def test_diagnostic_impossible_et_erreurs(tmp_path):
    client, _, _ = make_client(tmp_path)
    empty = diagnosis(client, [])
    assert empty["error"] == "aucun sous-jacent" and empty["basket"] is None and empty["stats"] is None
    detail = diagnosis(client, ["ASML.AS"], status=422, maturityMonths=99)["detail"]
    assert detail == [{"field": "maturityMonths", "message": "maturité : de 12 à 96 mois"}]


# --- Monte Carlo (spec product-monte-carlo) ------------------------------------------------------

def monte_carlo(client, tickers, paths, status=200, **params):
    response = client.post("/api/products/monte-carlo", json={"tickers": tickers, "params": params, "paths": paths})
    assert response.status_code == status, response.text
    return response.json()


def test_monte_carlo_de_5000_redonne_le_diagnostic(tmp_path):
    # Scénario « 5 000 trajectoires ».
    client, _, _ = make_client(tmp_path)
    basket = ["ASML.AS", "SAP.DE", "MC.PA"]
    run = monte_carlo(client, basket, 5000)
    reference = diagnosis(client, basket)["stats"]
    assert run["stats"] == reference
    assert run["paths"] == 5000 and run["seconds"] >= 0


def test_monte_carlo_des_nouveaux_mecanismes(tmp_path):
    # Scénarios « Convergence d'un prix juste » et « Monte Carlo d'un capital protégé ».
    client, _, _ = make_client(tmp_path)
    basket = ["ASML.AS", "SAP.DE", "MC.PA"]
    bonus = monte_carlo(client, basket, 5000, archetype="bonus_certificate")
    assert bonus["stats"] == diagnosis(client, basket, archetype="bonus_certificate")["stats"]
    assert bonus["figures"]["convergence"][-1]["fairCouponPct"] == bonus["stats"]["fairPricePct"]
    total = sum(b["probability"] for b in bonus["figures"]["histogram"] if b["high"] <= 100)
    assert total == pytest.approx(bonus["stats"]["lossProbability"], abs=1e-9)  # pertes pour 100 investis
    note = monte_carlo(client, basket, 20000, archetype="capital_protected_note")
    assert note["stats"]["earlyRecallProbability"] is None and note["stats"]["fairParticipationPct"] > 0
    assert len(note["figures"]["convergence"]) == 4
    assert note["figures"]["convergence"][-1]["fairCouponPct"] == note["stats"]["fairParticipationPct"]
    assert max(b["high"] for b in note["figures"]["histogram"]) > 105  # participation comptée dans le total


def test_monte_carlo_de_20000(tmp_path):
    # Scénarios « Simulation de 20 000 trajectoires », « Quatre blocs », « Somme des barres ».
    client, _, _ = make_client(tmp_path)
    basket = ["ASML.AS", "SAP.DE", "MC.PA"]
    run = monte_carlo(client, basket, 20000)
    figures = run["figures"]
    assert [p["paths"] for p in figures["convergence"]] == [5000, 10000, 15000, 20000]
    assert figures["convergence"][-1]["fairCouponPct"] == run["stats"]["fairCouponPct"]
    assert sum(b["probability"] for b in figures["life"]) == pytest.approx(100)
    assert len(figures["sample"]) == 100 and max(len(p) for p in figures["sample"]) <= 12
    again = monte_carlo(client, basket, 20000)
    assert {**again, "seconds": 0} == {**run, "seconds": 0}


def test_nombre_de_trajectoires_refuse(tmp_path):
    # Scénario « Nombre refusé ».
    client, _, _ = make_client(tmp_path)
    detail = monte_carlo(client, ["ASML.AS"], 30000, status=422)["detail"]
    assert detail == [{"field": "paths", "message": "trajectoires : 5 000, 20 000 ou 50 000"}]


def test_matrice_de_sensibilite(tmp_path):
    # Spec product-sensitivity : matrice 5 × 5, case du produit égale au coupon au pair affiché, 422 par champ.
    client, _, _ = make_client(tmp_path)
    tickers = ["ASML.AS", "SAP.DE", "MC.PA"]

    def matrix(row, column=None, status=200, **params):
        body = {"tickers": tickers, "params": params, "row": row} | ({"column": column} if column else {})
        response = client.post("/api/products/sensitivity", json=body)
        assert response.status_code == status, response.text
        return response.json()

    fair = price(client, tickers)["fairCouponPct"]
    for column in (None, "autocall_barrier_pct", "vol"):
        grid = matrix("protection_barrier_pct", column)["grid"]
        assert len(grid["rows"]) == 5 and all(len(line) == 5 for line in grid["cells"])
        cell = grid["cells"][grid["rows"].index(grid["productRow"])][grid["columns"].index(grid["productColumn"])]
        assert cell["fairPct"] == fair
    assert grid["column"] == "vol" and grid["columns"] == [-4, -2, 0, 2, 4]
    assert matrix("protection_barrier_pct", "vol") == matrix("protection_barrier_pct", "vol")
    assert matrix("maturity_months", "maturity_months", status=422)["detail"][0]["field"] == "column"
    assert matrix("coupon_barrier_pct", status=422, archetype="athena")["detail"][0]["field"] == "row"
    assert matrix("protection_barrier_pct", "rate", status=422)["detail"][0]["loc"][-1] == "column"
    assert matrix("protection_barrier_pct", status=422, maturityMonths=200)["detail"][0]["field"] == "maturityMonths"
    # Nouveaux mécanismes : case du produit égale à la mesure affichée, paramètre d'un autre mécanisme refusé.
    for archetype, row, measure in (("bonus_certificate", "cap_pct", "fairPricePct"),
                                    ("shark_fin", "knock_out_barrier_pct", "fairParticipationPct"),
                                    ("discount_certificate", "maturity_months", "fairPricePct")):
        shown = price(client, tickers, archetype=archetype)[measure]
        column = "cap_pct" if row == "maturity_months" else None
        grid = matrix(row, column, archetype=archetype)["grid"]
        cell = grid["cells"][grid["rows"].index(grid["productRow"])][grid["columns"].index(grid["productColumn"])]
        assert cell["fairPct"] == pytest.approx(shown, rel=1e-12)
    bonus = matrix("bonus_level_pct", "cap_pct", archetype="bonus_certificate")["grid"]
    assert bonus["cells"][-1][0]["reason"] == "combinaison impossible : cap sous le bonus"  # bonus 125 %, cap 120 %
    refused = matrix("protection_barrier_pct", status=422, archetype="discount_certificate")["detail"][0]
    assert refused == {"field": "row", "message": "Discount : pas de barrière de protection"}


def test_suggestions(tmp_path):
    # Spec underlying-suggestions : panier exclu, tri par corrélation, historique long des seules valeurs rendues.
    client, history, _ = make_client(tmp_path)
    seeded = list(members(UNIVERSE))[:15]
    basket = seeded[0][1].ticker

    def six_months(seed: int) -> list[PricePoint]:
        return [PricePoint(date=d, close=c) for d, c in closes(seed, years=0.5)]

    for i, (market, c) in enumerate(seeded):
        clone = i == 1  # même série que le panier : corrélation 1, classée en dernier
        client.cache.upsert(market, StockSnapshot(ticker=c.ticker, name=c.name, indices=list(c.indices), peg=1.2,
                                                  upside_pct=8.0, data_status="ok", as_of=NOW),
                            StockDetailsRecord(history=six_months(0 if clone else i), details=StockDetails(),
                                               consensus_trend=[], target_range=TargetRange()))

    def suggest(status=200, **body):
        response = client.post("/api/products/suggestions", json={"tickers": [basket], "maturityMonths": 36, "large": False} | body)  # capitalisations absentes du cache
        assert response.status_code == status, response.text
        return response.json()

    price(client, [basket])  # le panier a été calculé : son historique complet est en cache
    out = suggest()["suggestions"]
    tickers = [s["ticker"] for s in out]
    assert len(out) == 9 and basket not in tickers and seeded[1][1].ticker not in tickers
    assert [s["correlation"] for s in out] == sorted(s["correlation"] for s in out)
    assert sorted(history.calls[1:]) == sorted(tickers)  # historique long des seules valeurs rendues
    # Corrélation sur 1 an, comme le Diagnostic : celle qu'il affichera une fois la valeur ajoutée.
    added = diagnosis(client, [basket, out[0]["ticker"]])["basket"]["meanCorrelation"]
    assert out[0]["correlation"] == pytest.approx(added)
    assert all(s["volPct"] > 0 for s in out) and out[0]["peg"] == 1.2 and out[0]["upsidePct"] == 8.0
    assert all(s["volPct"] is None for s in suggest(maturityMonths=60)["suggestions"])  # 3 ans d'historique
    assert len(history.calls) == 10  # gardé 24 h
    assert suggest(large=True)["suggestions"] == []  # sans capitalisation connue, aucune grande valeur
    for body, field in (({"tickers": []}, "tickers"), ({"tickers": [f"T{i}" for i in range(10)]}, "tickers"),
                        ({"sort": "vol"}, "sort"), ({"maturityMonths": 200}, "maturityMonths")):
        assert suggest(422, **body)["detail"][0]["loc"][-1] == field
