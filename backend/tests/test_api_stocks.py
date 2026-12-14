import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.models import FxOut, StockSnapshot, UniverseQuote
from app.refresh import Refresher
from tests.conftest import FakeFetch, make_universe

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
SP100 = ["AAPL", "JPM", "MSFT"]
NQ100 = ["AAPL", "ASML", "MSFT"]


def setup(tmp_path, fetch, workers=4):
    universe = make_universe(SP100, NQ100)
    cache = Cache(tmp_path / "c.sqlite3")
    refresher = Refresher(universe, cache, fetch=fetch, workers=workers, sleep=lambda s: None, clock=lambda: NOW)
    client = TestClient(create_app(universe, cache, refresher, clock=lambda: NOW))
    return client, cache, refresher


def wait_idle(refresher, market="us"):
    deadline = time.monotonic() + 10
    while refresher.is_refreshing(market):
        assert time.monotonic() < deadline, "rafraîchissement trop long"
        time.sleep(0.01)


def seed(cache, refreshed_ago):
    for t in set(SP100) | set(NQ100):
        cache.upsert("us", StockSnapshot(ticker=t, name=f"{t} (cache)", indices=["sp100"], data_status="ok",
                                         as_of=NOW - refreshed_ago, pe=20.0))
    cache.set_last_refreshed_at("us", NOW - refreshed_ago)


def get(client, index="nasdaq100"):
    r = client.get(f"/api/markets/us/indices/{index}/stocks")
    assert r.status_code == 200
    return r.json()


def test_index_in_cache_returns_only_its_constituents(tmp_path, base_quote):
    client, cache, _ = setup(tmp_path, FakeFetch(base_quote))
    seed(cache, timedelta(hours=1))
    body = get(client, "nasdaq100")
    assert body["market"] == "us" and body["index"] == "nasdaq100"
    assert [s["ticker"] for s in body["stocks"]] == NQ100  # pas de JPM


def test_fresh_data_does_not_call_yahoo(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    client, cache, _ = setup(tmp_path, fetch)
    seed(cache, timedelta(hours=2))
    body = get(client)
    assert body["refreshing"] is False
    assert body["lastRefreshedAt"] == "2026-11-27T10:00:00Z"
    assert fetch.calls == {}


def test_stale_data_served_while_refreshing(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, block_after=0)
    client, cache, refresher = setup(tmp_path, fetch)
    seed(cache, timedelta(hours=26))
    body = get(client)
    assert body["refreshing"] is True
    assert all(s["name"].endswith("(cache)") for s in body["stocks"])
    fetch.release.set()
    wait_idle(refresher)
    assert get(client)["refreshing"] is False


def test_cold_start(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, block_after=0)
    client, _, refresher = setup(tmp_path, fetch)
    body = get(client)
    assert body["lastRefreshedAt"] is None and body["refreshing"] is True
    assert [s["ticker"] for s in body["stocks"]] == NQ100
    assert all(s["dataStatus"] == "unavailable" and s["pe"] is None for s in body["stocks"])
    assert body["stocks"][0]["name"] == "AAPL Corp"  # nom issu du CSV
    fetch.release.set()
    wait_idle(refresher)


def test_concurrent_requests_trigger_a_single_refresh(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, block_after=0)
    client, _, refresher = setup(tmp_path, fetch)
    for _ in range(10):
        get(client)
    fetch.release.set()
    wait_idle(refresher)
    assert all(n == 1 for n in fetch.calls.values())
    assert set(fetch.calls) == {"AAPL", "JPM", "MSFT", "ASML"}


def test_two_indices_of_same_market(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    client, _, refresher = setup(tmp_path, fetch)
    get(client, "nasdaq100")
    wait_idle(refresher)
    calls_after_first = dict(fetch.calls)
    body = get(client, "sp100")
    assert calls_after_first == {"AAPL": 1, "JPM": 1, "MSFT": 1, "ASML": 1}  # tout le marché, une fois chacun
    assert fetch.calls == calls_after_first  # sp100 servi sans nouvel appel
    assert body["refreshing"] is False
    assert all(s["dataStatus"] == "ok" for s in body["stocks"])


def test_progressive_visibility_during_cold_start(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, block_after=2)
    client, _, refresher = setup(tmp_path, fetch, workers=1)
    get(client)  # déclenche le premier rafraîchissement
    assert fetch.reached.wait(timeout=10)
    body = get(client, "sp100")
    statuses = {s["ticker"]: s["dataStatus"] for s in body["stocks"]}
    assert body["refreshing"] is True
    assert sorted(statuses.values()) == ["ok", "ok", "unavailable"]
    fetch.release.set()
    wait_idle(refresher)


def test_score_change_computed_from_cached_votes(tmp_path, base_quote):
    """Variation du score sur un mois, calculée à la lecture sur les votes en cache (fixture AAPL : 2,51 → 2,49)."""
    client, _, refresher = setup(tmp_path, FakeFetch(base_quote))
    refresher.refresh_now("us")
    stocks = get(client)["stocks"]
    assert stocks and all(
        s["recommendationScoreChangePct"] == pytest.approx((2.49 - 2.51) / 2.51 * 100) for s in stocks)


def test_score_change_absent_without_cached_votes(tmp_path, base_quote):
    client, cache, _ = setup(tmp_path, FakeFetch(base_quote))
    seed(cache, timedelta(hours=1))  # fiches seules, sans données approfondies
    assert all(s["recommendationScoreChangePct"] is None for s in get(client)["stocks"])


def test_volatilite_un_an_reprise_de_l_univers(tmp_path, base_quote):
    # Scénarios « Valeur du S&P 100 » et « Couche légère pas encore chargée » (spec stock-snapshot).
    client, cache, _ = setup(tmp_path, FakeFetch(base_quote))
    seed(cache, timedelta(hours=1))
    assert all(s["vol252"] is None for s in get(client, "sp100")["stocks"])
    cache.write_universe([UniverseQuote(ticker="AAPL", name="Apple", market="us", indices=["sp100"], vol252=24.8,
                                        data_status="ok", as_of=NOW)], FxOut(date=None, rates={}))
    rows = {s["ticker"]: s["vol252"] for s in get(client, "sp100")["stocks"]}
    assert rows == {"AAPL": 24.8, "JPM": None, "MSFT": None}
    r = client.get("/api/markets/us/indices/sp100/stocks", params={"sort": "vol252", "order": "desc"})
    assert r.json()["stocks"][0]["ticker"] == "AAPL"
