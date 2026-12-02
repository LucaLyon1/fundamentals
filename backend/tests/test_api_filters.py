"""Recherche et filtres de l'endpoint d'un indice (spec index-filters)."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.models import StockSnapshot
from app.refresh import Refresher
from tests.conftest import FakeFetch, make_universe

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
SP100 = [f"T{i:02d}" for i in range(25)]
# T00..T11 : Technology (12 valeurs) ; T12..T14 : Energy, les plus petites capitalisations ; le reste : Healthcare.
SECTORS = {**{f"T{i:02d}": "Technology" for i in range(12)},
           **{f"T{i:02d}": "Energy" for i in range(12, 15)}}
LABELS = ["strong_buy", "buy", "hold", "sell", "strong_sell"]


def sector_of(i):
    return SECTORS.get(f"T{i:02d}", "Healthcare")


@pytest.fixture
def client(tmp_path, base_quote):
    universe = make_universe(SP100)
    cache = Cache(tmp_path / "c.sqlite3")
    for i, t in enumerate(SP100):
        cache.upsert("us", StockSnapshot(
            ticker=t, name=f"{t} Corp", indices=["sp100"], data_status="ok", as_of=NOW,
            sector=sector_of(i), market_cap=float(100 - i if i < 12 else i),
            recommendation_label=LABELS[i % 5], recommendation_score=1.0 + i % 5,
            upside_pct=None if i == 24 else float(i - 10), pe=float(10 + i),
            last_close_date=date(2026, 11, 26) if t == "T24" else date(2026, 11, 25),
        ))
    cache.set_last_refreshed_at("us", NOW - timedelta(hours=1))
    refresher = Refresher(universe, cache, fetch=FakeFetch(base_quote), sleep=lambda s: None, clock=lambda: NOW)
    return TestClient(create_app(universe, cache, refresher, clock=lambda: NOW))


def get(client, params=None):
    r = client.get("/api/markets/us/indices/sp100/stocks", params=params or {})
    assert r.status_code == 200, r.text
    return r.json()


def tickers(body):
    return [s["ticker"] for s in body["stocks"]]


def test_search_on_ticker(client):
    assert tickers(get(client, {"q": "t07"})) == ["T07"]


def test_filter_on_whole_index_scenario(client):
    # Les Energy ont les plus petites capitalisations : aucune ne figure dans les 20 premières sans filtre.
    assert not set(tickers(get(client, {"sort": "marketCap", "order": "desc", "limit": 20}))) & {"T12", "T13", "T14"}
    body = get(client, {"sector": "Energy", "sort": "marketCap", "order": "desc", "limit": 20})
    assert tickers(body) == ["T14", "T13", "T12"]


def test_two_sectors(client):
    body = get(client, [("sector", "Energy"), ("sector", "Healthcare")])
    assert {s["sector"] for s in body["stocks"]} == {"Energy", "Healthcare"} and body["matchCount"] == 13


def test_with_filter_scenario(client):
    body = get(client, {"sector": "Technology", "limit": 5})
    assert len(body["stocks"]) == 5 and body["matchCount"] == 12 and body["total"] == 25


def test_without_filter_scenario(client):
    body = get(client)
    assert body["matchCount"] == body["total"] == 25


def test_filtered_list_pagination_scenario(client):
    body = get(client, {"sector": "Technology", "offset": 10, "limit": 20})
    assert len(body["stocks"]) == 2 and body["total"] == 25


def test_consensus_and_positive_upside(client):
    body = get(client, [("consensus", "strong_buy"), ("consensus", "buy"), ("positiveUpside", "true")])
    assert body["stocks"] and all(
        s["recommendationLabel"] in ("strong_buy", "buy") and s["upsidePct"] > 0 for s in body["stocks"])
    assert "T10" not in tickers(body)  # upsidePct = 0 : pas strictement positif


def test_summary_with_filter_scenario(client):
    whole, filtered = get(client), get(client, {"sector": "Energy"})
    for key in ("summary", "okCount", "lastCloseDate", "total", "sectors"):
        assert filtered[key] == whole[key]


def test_unknown_sector_scenario(client):
    body = get(client, {"sector": "Utilities"})
    assert body["stocks"] == [] and body["matchCount"] == 0


def test_sectors_list(client):
    assert get(client)["sectors"] == [
        {"name": "Energy", "count": 3}, {"name": "Healthcare", "count": 10}, {"name": "Technology", "count": 12},
    ]


@pytest.mark.parametrize("params", [{"consensus": "achat"}, {"q": "x" * 101}])
def test_invalid_filters_give_422(client, params):
    assert client.get("/api/markets/us/indices/sp100/stocks", params=params).status_code == 422


def test_sectors_empty_on_cold_start(tmp_path, base_quote):
    universe = make_universe(SP100)
    cache = Cache(tmp_path / "c.sqlite3")
    refresher = Refresher(universe, cache, fetch=FakeFetch(base_quote), sleep=lambda s: None, clock=lambda: NOW)
    refresher.start_background = lambda market_id: None  # pas de rafraîchissement : cache vide
    body = TestClient(create_app(universe, cache, refresher, clock=lambda: NOW)).get(
        "/api/markets/us/indices/sp100/stocks").json()
    assert body["sectors"] == [] and body["matchCount"] == 25
