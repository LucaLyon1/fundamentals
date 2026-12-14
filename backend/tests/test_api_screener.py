"""POST /api/screener (spec stock-screener)."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.cache import UNIVERSE_KEY, Cache
from app.main import create_app
from app.markets import load_universe
from app.models import FxOut, StockDetails, StockDetailsRecord, StockSnapshot, TargetRange, UniverseQuote
from app.refresh import Refresher
from app.universe import members
from tests.conftest import FakeFetch

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
UNIVERSE = load_universe()
MEMBERS = members(UNIVERSE)
FX = FxOut(date=date(2026, 12, 1), rates={"USD": 1.09, "GBP": 0.83, "JPY": 174.4})
# Capitalisations distinctes ; Toyota et SAP parmi les plus fortes, pour un classement sur les trois marchés.
BIG = {"AAPL": 4.7e12, "7203.T": 3.9e12, "SAP.DE": 3.5e12}


def cap(i, ticker):
    return BIG.get(ticker, (i + 1) * 1e9)


@pytest.fixture(scope="module")
def client(tmp_path_factory, base_quote):
    cache = Cache(tmp_path_factory.mktemp("screener") / "c.sqlite3")  # lu seulement : un cache pour le module
    quotes = [UniverseQuote(ticker=c.ticker, name=c.name, market=m, indices=list(c.indices), data_status="ok",
                            as_of=NOW, market_cap_eur=cap(i, c.ticker), pe=5.0 + i % 30, dividend_yield=float(i % 7))
              for i, (m, c) in enumerate(MEMBERS)]
    cache.write_universe(quotes, FX)
    cache.set_last_refreshed_at(UNIVERSE_KEY, NOW)  # univers frais : aucun appel
    # Données approfondies pour les 100 premières valeurs : ROE de 0 à 99 %.
    for i, (m, c) in enumerate(MEMBERS[:100]):
        cache.upsert(m, StockSnapshot(ticker=c.ticker, name=c.name, indices=list(c.indices), sector="Industrials",
                                      data_status="ok", as_of=NOW - timedelta(hours=2)),
                     StockDetailsRecord(history=[], details=StockDetails(return_on_equity=float(i)),
                                        consensus_trend=[], target_range=TargetRange()))
    refresher = Refresher(UNIVERSE, cache, fetch=FakeFetch(base_quote), sleep=lambda s: None, clock=lambda: NOW)
    return TestClient(create_app(UNIVERSE, cache, refresher, clock=lambda: NOW))


def post(client, body, status=200):
    r = client.post("/api/screener", json=body)
    assert r.status_code == status, r.text
    return r.json()


def test_empty_query(client):
    body = post(client, {"match": "all", "criteria": []})
    assert (body["total"], body["matchCount"], body["missingData"]) == (542, 542, 0)
    assert len(body["stocks"]) == 20  # limite par défaut


def test_largest_caps_across_markets(client):
    body = post(client, {"match": "all", "criteria": [], "limit": 20})
    caps = [s["marketCapEur"] for s in body["stocks"]]
    assert caps == sorted(caps, reverse=True)
    assert [s["ticker"] for s in body["stocks"][:3]] == ["AAPL", "7203.T", "SAP.DE"]
    assert {s["market"] for s in body["stocks"][:3]} == {"us", "asia", "europe"}


def test_universe_status(client):
    universe = post(client, {"match": "all", "criteria": []})["universe"]
    assert universe["lastRefreshedAt"].startswith("2026-12-01T10:00")
    assert universe["refreshing"] is False
    assert universe["fx"] == {"date": "2026-12-01", "rates": {"USD": 1.09, "GBP": 0.83, "JPY": 174.4}}
    assert universe["deep"] == {"fresh": 100, "total": 542, "running": False}


def test_points_de_la_carte(client):
    # Scénario « Tous les points » : toutes les valeurs, quatre champs, décomptes inchangés.
    body = post(client, {"match": "all", "criteria": [], "view": "points"})
    assert (body["total"], body["matchCount"], len(body["points"]), body["stocks"]) == (542, 542, 542, [])
    assert set(body["points"][0]) == {"ticker", "name", "peg", "vol252"}
    body = post(client, {"match": "all", "criteria": [{"kind": "range", "metric": "returnOnEquity", "min": 15}],
                         "view": "points"})
    assert (body["matchCount"], len(body["points"])) == (85, 85)
    assert post(client, {"match": "all", "criteria": []})["points"] is None


def test_deep_criterion_counts_missing_data(client):
    body = post(client, {"match": "all", "criteria": [{"kind": "range", "metric": "returnOnEquity", "min": 15}]})
    assert body["matchCount"] == 85  # ROE de 15 à 99
    assert body["missingData"] == 442  # sans données approfondies
    stock = body["stocks"][0]
    assert stock["returnOnEquity"] >= 15 and stock["sector"] == "Industrials" and stock["deepAsOf"] is not None


def test_combined_criteria_and_markets(client):
    body = post(client, {"match": "all", "limit": 500, "criteria": [
        {"kind": "range", "metric": "pe", "max": 15},
        {"kind": "list", "field": "market", "values": ["europe", "asia"]},
    ]})
    assert body["matchCount"] > 0
    assert all(s["pe"] <= 15 and s["market"] in ("europe", "asia") for s in body["stocks"])


def test_any_match(client):
    criteria = [{"kind": "range", "metric": "pe", "max": 6}, {"kind": "range", "metric": "dividendYield", "min": 6}]
    both = post(client, {"match": "all", "criteria": criteria})["matchCount"]
    either = post(client, {"match": "any", "criteria": criteria})["matchCount"]
    assert either > both


def test_sort_and_pagination(client):
    first = post(client, {"criteria": [], "sort": "pe", "order": "asc", "limit": 10})
    second = post(client, {"criteria": [], "sort": "pe", "order": "asc", "offset": 10, "limit": 10})
    pes = [s["pe"] for s in first["stocks"] + second["stocks"]]
    assert pes == sorted(pes)
    assert not {s["ticker"] for s in first["stocks"]} & {s["ticker"] for s in second["stocks"]}


def test_sort_by_name(client):
    names = [s["name"] for s in post(client, {"criteria": [], "sort": "name", "order": "asc", "limit": 5})["stocks"]]
    assert len(names) == 5


@pytest.mark.parametrize("body", [
    {"criteria": [{"kind": "range", "metric": "pe", "min": 20, "max": 10}]},  # bornes inversées
    {"criteria": [{"kind": "range", "metric": "foo", "min": 1}]},  # indicateur inconnu
    {"criteria": [{"kind": "range", "metric": "pe"}]},  # aucune borne
    {"criteria": [{"kind": "list", "field": "country", "values": ["fr"]}]},  # champ de liste inconnu
    {"criteria": [{"kind": "list", "field": "market", "values": ["mars"]}]},  # marché inconnu
    {"criteria": [{"kind": "list", "field": "index", "values": ["cac40"]}]},  # indice inconnu
    {"criteria": [{"kind": "list", "field": "consensus", "values": ["moon"]}]},
    {"criteria": [{"kind": "list", "field": "sector", "values": []}]},  # aucun choix
    {"criteria": [{"kind": "range", "metric": "pe", "max": 15}] * 21},  # plus de 20 critères
    {"match": "some", "criteria": []},
    {"criteria": [], "limit": 0},
    {"criteria": [], "limit": 501},
    {"criteria": [], "sort": "foo"},
])
def test_invalid_queries(client, body):
    post(client, body, status=422)


def test_twenty_criteria_accepted(client):
    post(client, {"criteria": [{"kind": "range", "metric": "pe", "max": 15}] * 20})
