"""Endpoint du calendrier corporate (spec corporate-calendar)."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.models import StockSnapshot
from app.refresh import Refresher
from tests.conftest import FakeFetch, make_universe

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
SP100 = ["AAA", "BBB", "CCC", "DDD"]
ROWS = {
    "AAA": dict(sector="Energy", market_cap=300e9, next_earnings_date=date(2026, 12, 3)),
    "BBB": dict(sector="Technology", market_cap=50e9, next_earnings_date=date(2026, 12, 3),
                ex_dividend_date=date(2026, 12, 20)),
    "CCC": dict(sector="Energy", market_cap=10e9, ex_dividend_date=date(2026, 11, 14)),  # passé
    "DDD": dict(sector="Utilities", market_cap=5e9, next_earnings_date=date(2027, 2, 10)),
}
URL = "/api/markets/us/indices/sp100/calendar"


def make_client(tmp_path, base_quote, now=NOW):
    universe = make_universe(SP100)
    cache = Cache(tmp_path / "c.sqlite3")
    for t in SP100:
        cache.upsert("us", StockSnapshot(ticker=t, name=f"{t} Corp", indices=["sp100"], data_status="ok", as_of=NOW, **ROWS[t]))
    cache.set_last_refreshed_at("us", now - timedelta(hours=1))
    refresher = Refresher(universe, cache, fetch=FakeFetch(base_quote), sleep=lambda s: None, clock=lambda: now)
    return TestClient(create_app(universe, cache, refresher, clock=lambda: now))


@pytest.fixture
def client(tmp_path, base_quote):
    return make_client(tmp_path, base_quote)


def get(client, params=None):
    r = client.get(URL, params=params or {})
    assert r.status_code == 200, r.text
    return r.json()


def events(body):
    return [(e["date"], e["type"], e["stock"]["ticker"]) for e in body["events"]]


def test_seven_day_horizon_scenario(client):
    body = get(client, {"days": 7})
    assert body["from"] == "2026-11-30" and body["to"] == "2026-12-06"
    assert events(body) == [("2026-12-03", "earnings", "AAA"), ("2026-12-03", "earnings", "BBB")]


def test_default_horizon_is_30_days(client):
    body = get(client)
    assert body["to"] == "2026-12-29"
    assert ("2026-12-20", "exDividend", "BBB") in events(body)
    assert all(t != "DDD" for _, _, t in events(body))


def test_ninety_days_includes_later_events(client):
    assert ("2027-02-10", "earnings", "DDD") in events(get(client, {"days": 90}))


def test_invalid_horizon_scenario(client):
    assert client.get(URL, params={"days": 10}).status_code == 422


def test_unknown_index_scenario(client):
    assert client.get("/api/markets/us/indices/ftse100/calendar").status_code == 404


def test_sector_filter_scenario(client):
    body = get(client, {"sector": "Energy", "days": 90})
    assert {e["stock"]["sector"] for e in body["events"]} == {"Energy"}
    assert events(body) == [("2026-12-03", "earnings", "AAA")]


def test_today_is_paris_date(tmp_path, base_quote):
    late_utc = datetime(2026, 11, 29, 23, 30, tzinfo=timezone.utc)  # 00 h 30 à Paris le 30/11
    body = make_client(tmp_path, base_quote, now=late_utc).get(URL, params={"days": 7}).json()
    assert body["from"] == "2026-11-30"
