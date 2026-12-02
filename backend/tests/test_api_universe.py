"""GET /api/universe : couche légère de l'univers complet (spec universe-quotes)."""
import time
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.cache import UNIVERSE_KEY, Cache
from app.main import create_app
from app.refresh import UniverseRefresher
from tests.test_universe_refresh import T1, UNIVERSE, FakeSource

NOW = T1


def setup(tmp_path, source):
    cache = Cache(tmp_path / "c.sqlite3")
    universe_refresher = UniverseRefresher(UNIVERSE, cache, fetch_quotes=source.quotes, fetch_sparks=source.sparks,
                                           sleep=lambda s: None, clock=lambda: NOW)
    client = TestClient(create_app(UNIVERSE, cache, clock=lambda: NOW, universe_refresher=universe_refresher))
    return client, cache, universe_refresher


def wait_idle(universe_refresher):
    deadline = time.monotonic() + 10
    while universe_refresher.is_refreshing():
        assert time.monotonic() < deadline, "rafraîchissement trop long"
        time.sleep(0.01)


def get(client):
    r = client.get("/api/universe")
    assert r.status_code == 200
    return r.json()


def refreshed(tmp_path, ago):
    """Univers rafraîchi il y a `ago`, puis client sur une nouvelle source (pour compter ses appels)."""
    first = FakeSource()
    client, cache, ur = setup(tmp_path, first)
    ur.clock = lambda: NOW - ago
    ur.refresh_now()
    source = FakeSource()
    client, cache, ur = setup(tmp_path, source)
    return client, ur, source


def test_first_call_answers_at_once_with_identities(tmp_path):
    source = FakeSource(block=True)
    client, _, ur = setup(tmp_path, source)
    body = get(client)
    try:
        assert body["refreshing"] is True
        assert body["lastRefreshedAt"] is None
        assert body["total"] == 542 and body["okCount"] == 0
        assert len(body["stocks"]) == 542
        aapl = next(s for s in body["stocks"] if s["ticker"] == "AAPL")
        assert aapl["dataStatus"] == "unavailable"
        assert (aapl["market"], aapl["indices"], aapl["marketCapEur"]) == ("us", ["sp100", "nasdaq100"], None)
        assert body["fx"] == {"date": None, "rates": {}}
    finally:
        source.release.set()
        wait_idle(ur)
    assert len(source.quote_calls) == 1


def test_fresh_universe_is_not_refreshed(tmp_path):
    client, ur, source = refreshed(tmp_path, timedelta(hours=3))
    body = get(client)
    assert body["refreshing"] is False
    assert source.quote_calls == [] and source.spark_calls == []
    assert body["okCount"] == 542


def test_stale_universe_is_refreshed_in_background(tmp_path):
    client, ur, source = refreshed(tmp_path, timedelta(hours=25))
    body = get(client)
    assert body["okCount"] == 542  # le cache est servi aussitôt
    wait_idle(ur)
    assert len(source.quote_calls) == 1


def test_complete_response(tmp_path):
    client, _, _ = refreshed(tmp_path, timedelta(hours=1))
    body = get(client)
    assert body["total"] == 542 and len(body["stocks"]) == 542
    tickers = [s["ticker"] for s in body["stocks"]]
    assert tickers == sorted(tickers)
    for s in body["stocks"]:
        assert s["market"] in ("us", "europe", "asia")
        assert s["indices"]
        assert s["marketCapEur"] is not None
        assert s["dataStatus"] == "ok" and s["asOf"] is not None
    assert {s["market"] for s in body["stocks"]} == {"us", "europe", "asia"}
    assert body["lastRefreshedAt"] is not None
    first = body["stocks"][0]
    for field in ("pe", "forwardPe", "priceToBook", "dividendYield", "recommendationScore", "recommendationLabel",
                  "nextEarningsDate", "lastClose", "lastCloseDate", "dayChangePct", "vol10", "vol30", "vol50",
                  "perf1m", "perf3m", "fromHigh52w", "fromLow52w", "fromMa200", "currency", "marketCap"):
        assert field in first


def test_shared_ticker_listed_once(tmp_path):
    client, _, _ = refreshed(tmp_path, timedelta(hours=1))
    stocks = [s for s in get(client)["stocks"] if s["ticker"] == "AAPL"]
    assert len(stocks) == 1
    assert (stocks[0]["market"], stocks[0]["indices"]) == ("us", ["sp100", "nasdaq100"])


def test_fx_of_the_day(tmp_path):
    client, _, _ = refreshed(tmp_path, timedelta(hours=1))
    fx = get(client)["fx"]
    assert fx["date"] == (NOW - timedelta(hours=1)).date().isoformat()
    assert fx["rates"] == {"USD": 1.1, "GBP": 0.85, "JPY": 175.0}
    assert date.fromisoformat(fx["date"]) == date(2026, 12, 1)


def test_universe_freshness_key(tmp_path):
    client, cache, ur = setup(tmp_path, FakeSource())
    cache.set_last_refreshed_at("us", NOW)  # un marché frais ne rend pas l'univers frais
    get(client)
    wait_idle(ur)
    assert cache.last_refreshed_at(UNIVERSE_KEY) == NOW
