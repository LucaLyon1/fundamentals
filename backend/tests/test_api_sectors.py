"""Endpoint des secteurs d'un indice (spec sector-overview)."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.models import StockSnapshot
from app.refresh import Refresher
from tests.conftest import FakeFetch, make_universe

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
SP100 = [f"T{i:02d}" for i in range(10)]
# T00..T05 : Technology ; T06..T08 : Energy ; T09 : sans secteur. Une valeur sur deux à Buy, les autres à Hold.
SECTORS = ["Technology"] * 6 + ["Energy"] * 3 + [None]
URL = "/api/markets/us/indices/sp100/sectors"


@pytest.fixture
def client(tmp_path, base_quote):
    universe = make_universe(SP100)
    cache = Cache(tmp_path / "c.sqlite3")
    for i, t in enumerate(SP100):
        cache.upsert("us", StockSnapshot(
            ticker=t, name=f"{t} Corp", indices=["sp100"], data_status="ok", as_of=NOW, currency="USD",
            sector=SECTORS[i], market_cap=10.0, recommendation_label="buy" if i % 2 == 0 else "hold",
            recommendation_score=2.0 if i % 2 == 0 else 3.0, pe=20.0, day_change_pct=1.0,
        ))
    cache.set_last_refreshed_at("us", NOW - timedelta(hours=1))
    refresher = Refresher(universe, cache, fetch=FakeFetch(base_quote), sleep=lambda s: None, clock=lambda: NOW)
    return TestClient(create_app(universe, cache, refresher, clock=lambda: NOW))


def get(client, params=None):
    r = client.get(URL, params=params or {})
    assert r.status_code == 200, r.text
    return r.json()


def test_whole_index_scenario(client):
    body = get(client)
    assert body["market"] == "us" and body["index"] == "sp100" and body["refreshing"] is False
    sectors = {s["name"]: s for s in body["sectors"]}
    assert list(sectors) == ["Energy", "Technology"]
    tech = sectors["Technology"]
    assert tech["count"] == 6
    assert tech["weight"] == pytest.approx(60.0)  # 6 × 10 sur 100 (T09 sans secteur compte dans l'indice)
    assert tech["dayChangePct"] == {"value": 1.0, "count": 6}
    assert tech["summary"]["pe"]["value"] == pytest.approx(20.0)


def test_unknown_index_scenario(client):
    assert client.get("/api/markets/us/indices/ftse100/sectors").status_code == 404
    assert client.get("/api/markets/mars/indices/sp100/sectors").status_code == 404


def test_consensus_filter_scenario(client):
    sectors = {s["name"]: s for s in get(client, {"consensus": "buy"})["sectors"]}
    assert sectors["Technology"]["count"] == 3
    assert sectors["Technology"]["weight"] == pytest.approx(30.0)  # rapporté à tout l'indice
    assert sectors["Technology"]["summary"]["recommendationLabel"] == "buy"


def test_sector_without_retained_value_absent(client):
    assert [s["name"] for s in get(client, {"sector": "Energy"})["sectors"]] == ["Energy"]


@pytest.mark.parametrize("params", [{"consensus": "achat"}, {"q": "x" * 101}])
def test_invalid_filters_give_422(client, params):
    assert client.get(URL, params=params).status_code == 422
