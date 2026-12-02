from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.models import StockSnapshot
from app.refresh import Refresher
from tests.conftest import FakeFetch, make_universe

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
SP100 = [f"T{i:02d}" for i in range(25)]  # 25 valeurs : une page pleine, puis une page de 5


@pytest.fixture
def client(tmp_path, base_quote):
    universe = make_universe(SP100)
    cache = Cache(tmp_path / "c.sqlite3")
    for i, t in enumerate(SP100):
        cache.upsert("us", StockSnapshot(
            ticker=t, name=t, indices=["sp100"], data_status="ok", as_of=NOW,
            market_cap=float(i), pe=None if i % 5 == 0 else float(10 + i),
            last_close_date=date(2026, 11, 26) if t == "T24" else date(2026, 11, 25),
        ))
    cache.set_last_refreshed_at("us", NOW - timedelta(hours=1))
    refresher = Refresher(universe, cache, fetch=FakeFetch(base_quote), sleep=lambda s: None, clock=lambda: NOW)
    return TestClient(create_app(universe, cache, refresher, clock=lambda: NOW))


def get(client, **params):
    r = client.get("/api/markets/us/indices/sp100/stocks", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def tickers(body):
    return [s["ticker"] for s in body["stocks"]]


def test_first_page_scenario(client):
    body = get(client, limit=20)
    assert len(body["stocks"]) == 20 and body["total"] == 25


def test_last_incomplete_page_scenario(client):
    body = get(client, offset=20, limit=20)
    assert tickers(body) == SP100[20:] and body["total"] == 25


def test_no_parameter_returns_everything_in_index_order_scenario(client):
    assert tickers(get(client)) == SP100


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 501}, {"offset": -1}, {"sort": "foo"}, {"order": "up"}])
def test_invalid_parameters_give_422(client, params):
    assert client.get("/api/markets/us/indices/sp100/stocks", params=params).status_code == 422


def test_largest_market_caps_scenario(client):
    body = get(client, sort="marketCap", order="desc", limit=20)
    assert tickers(body) == list(reversed(SP100))[:20]


def test_missing_values_last_across_pages(client):
    body = get(client, sort="pe", order="desc", offset=20, limit=20)
    assert all(s["pe"] is None for s in body["stocks"])  # les 5 PER absents ferment la liste


def test_metadata_computed_on_whole_index(client):
    body = get(client, limit=20)  # T24, seule clôture du 26/11, n'est pas dans la page
    assert body["okCount"] == 25
    assert body["lastCloseDate"] == "2026-11-26"
    assert body["summary"]["pe"]["count"] == 20  # tous les PER connus de l'indice, pas seulement la page
