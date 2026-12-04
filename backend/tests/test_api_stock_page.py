import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.models import StockSnapshot
from app.news import NewsFetcher
from app.refresh import Refresher
from tests.conftest import FakeFetch, make_universe
from tests.test_news import ITEM, FakeNews

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


def setup(tmp_path, base_quote, news=None, block_market=False):
    universe = make_universe(["AAPL", "JPM"], ["AAPL", "ASML"])
    cache = Cache(tmp_path / "c.sqlite3")
    fetch = FakeFetch(base_quote, block_after=0 if block_market else None)
    refresher = Refresher(universe, cache, fetch=fetch, sleep=lambda s: None, clock=lambda: NOW)
    news = news or FakeNews()
    fetcher = NewsFetcher(cache, fetch=news, sleep=lambda s: None, clock=lambda: NOW)
    client = TestClient(create_app(universe, cache, refresher, clock=lambda: NOW, news_fetcher=fetcher))
    return client, cache, refresher, fetcher, fetch


def wait(predicate):
    deadline = time.monotonic() + 10
    while not predicate():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_known_stock_scenario(tmp_path, base_quote):
    client, cache, refresher, fetcher, _ = setup(tmp_path, base_quote)
    refresher.refresh_now("us")
    body = client.get("/api/stocks/AAPL").json()
    assert body["market"] == "us" and body["indices"] == ["sp100", "nasdaq100"]
    assert body["refreshing"] is False
    assert body["stock"]["ticker"] == "AAPL" and body["stock"]["dataStatus"] == "ok"
    assert body["history"][-1] == {"date": body["stock"]["lastCloseDate"], "close": body["stock"]["lastClose"]}
    assert body["details"]["operatingMargin"] == pytest.approx(33.009997)
    assert [m["period"] for m in body["consensusTrend"]] == ["-3m", "-2m", "-1m", "0m"]
    assert body["targetRange"] == {"low": 250.0, "mean": pytest.approx(345.6313), "median": 355.0, "high": 425.0}
    assert set(body["news"]) == {"items", "fetchedAt", "refreshing"}


def test_unknown_ticker_scenario(tmp_path, base_quote):
    client, *_ = setup(tmp_path, base_quote)
    assert client.get("/api/stocks/ZZZZ").status_code == 404


def test_stale_market_scenario(tmp_path, base_quote):
    client, cache, refresher, _, fetch = setup(tmp_path, base_quote, block_market=True)
    cache.upsert("us", StockSnapshot(ticker="AAPL", name="Apple (cache)", indices=["sp100"], data_status="ok", as_of=NOW))
    cache.set_last_refreshed_at("us", NOW - timedelta(hours=26))
    body = client.get("/api/stocks/AAPL").json()
    assert body["refreshing"] is True and body["stock"]["name"] == "Apple (cache)"
    fetch.release.set()
    wait(lambda: not refresher.is_refreshing("us"))


def test_previous_cache_scenario(tmp_path, base_quote):
    client, cache, *_ = setup(tmp_path, base_quote)
    cache.upsert("us", StockSnapshot(ticker="AAPL", name="Apple", indices=["sp100"], data_status="ok", as_of=NOW))
    cache.set_last_refreshed_at("us", NOW - timedelta(hours=1))
    body = client.get("/api/stocks/AAPL").json()
    assert body["history"] == []
    assert body["details"] is None and body["consensusTrend"] is None and body["targetRange"] is None


def test_first_opening_news_scenario(tmp_path, base_quote):
    news = FakeNews(block=True)
    client, cache, _, fetcher, _ = setup(tmp_path, base_quote, news=news)
    cache.set_last_refreshed_at("us", NOW - timedelta(hours=1))
    body = client.get("/api/stocks/AAPL").json()
    assert body["news"] == {"items": [], "fetchedAt": None, "refreshing": True}
    news.release.set()
    wait(lambda: not fetcher.is_fetching("AAPL"))
    body = client.get("/api/stocks/AAPL").json()
    assert body["news"]["refreshing"] is False
    assert body["news"]["items"][0]["title"] == ITEM["title"]
    assert body["news"]["items"][0]["publishedAt"] == "2026-11-27T12:00:00Z"


def test_revisions_block(tmp_path, base_quote):
    client, _, refresher, *_ = setup(tmp_path, base_quote)
    refresher.refresh_now("us")
    revisions = client.get("/api/stocks/AAPL").json()["revisions"]
    # Seule la variation des votes reste, calculée sur le consensusTrend en cache.
    assert set(revisions) == {"votes"}
    assert [v["since"] for v in revisions["votes"]] == ["-1m", "-2m", "-3m"]
    assert set(revisions["votes"][0]) == {"since", "buy", "hold", "sell", "scoreFrom", "scoreTo", "scoreChange"}
