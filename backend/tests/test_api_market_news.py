import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.cache import MARKET_NEWS_KEY, Cache
from app.cli import main as cli_main
from app.main import create_app
from app.market_news import RssFeedDef
from app.models import FxOut, MarketNewsItemOut, UniverseQuote
from app.refresh import MarketNewsRefresher
from app.source_rss import RssTransientError
from tests.conftest import make_universe

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)

RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <item>
    <title>Federal Reserve signals steady path on inflation</title>
    <link>https://federalreserve.gov/press/2026-12-02.htm</link>
    <pubDate>Wed, 02 Dec 2026 11:00:00 GMT</pubDate>
    <description>FOMC notes balanced inflation outlook.</description>
  </item>
</channel></rss>"""


def test_cache_market_news_roundtrip(tmp_path):
    cache = Cache(tmp_path / "db.sqlite3")
    items = [
        MarketNewsItemOut(
            id="a1",
            title="High signal item",
            summary="Summary",
            publisher="Reuters",
            published_at=NOW - timedelta(hours=1),
            url="https://reuters.com/a1",
            category="macro",
            importance=5,
            scoring_method="deterministic",
            why_it_matters="Macro & central bank policy signal",
            related_tickers=["AAPL"],
        ),
        MarketNewsItemOut(
            id="a2",
            title="Low signal item",
            summary=None,
            publisher="Blog",
            published_at=NOW,
            url="https://blog.example.com/a2",
            category="equities",
            importance=2,
            scoring_method="deterministic",
            why_it_matters=None,
            related_tickers=[],
        ),
    ]
    cache.write_market_news(items)
    read = cache.read_market_news()
    assert [r.id for r in read] == ["a1", "a2"]
    assert read[0].related_tickers == ["AAPL"]


def test_refresher_tolerates_partial_failure_and_enforces_cooldown(tmp_path):
    cache = Cache(tmp_path / "db.sqlite3")
    universe = make_universe(["AAPL"])
    now = [NOW]

    def yahoo_ok(_sym):
        return [{
            "title": "3 stocks to buy now",
            "publisher": "Blog",
            "published_at": now[0],
            "url": "https://finance.yahoo.com/news/3-stocks",
            "summary": None,
        }]

    def rss_flaky(url: str) -> str:
        if "broken" in url:
            raise RssTransientError("timeout")
        return RSS_XML

    refresher = MarketNewsRefresher(
        universe,
        cache,
        fetch_yahoo_news=yahoo_ok,
        fetch_rss=rss_flaky,
        proxy_symbols=("^GSPC",),
        rss_feeds=(
            RssFeedDef("Federal Reserve", "https://fed.gov/rss", tier=1),
            RssFeedDef("Broken Feed", "https://broken.example/rss", tier=2),
        ),
        attempts=1,
        sleep=lambda _s: None,
        clock=lambda: now[0],
    )
    res = refresher.refresh_now()
    assert res.ok == 2
    assert res.failed == 1
    assert cache.last_refreshed_at(MARKET_NEWS_KEY) == NOW
    assert len(cache.read_market_news()) == 2

    # Total failure enters 15-minute cooldown while keeping previous cache
    failing = MarketNewsRefresher(
        universe,
        cache,
        fetch_yahoo_news=lambda _s: (_ for _ in ()).throw(RuntimeError("down")),
        fetch_rss=lambda _u: (_ for _ in ()).throw(RssTransientError("down")),
        proxy_symbols=("^GSPC",),
        rss_feeds=(RssFeedDef("Fed", "https://fed.gov/rss", tier=1),),
        attempts=1,
        sleep=lambda _s: None,
        clock=lambda: now[0],
    )
    fail_res = failing.refresh_now()
    assert fail_res.ok == 0
    assert failing.in_cooldown() is True
    assert failing.start_background() is False
    assert len(cache.read_market_news()) == 2

    now[0] = NOW + timedelta(minutes=16)
    assert failing.in_cooldown() is False


def test_api_news_filters_and_validation(tmp_path):
    cache = Cache(tmp_path / "db.sqlite3")
    universe = make_universe(["NVDA"])
    cache.write_market_news([
        MarketNewsItemOut(
            id="m1",
            title="Fed holds rates steady",
            summary="FOMC holds target range.",
            publisher="Federal Reserve",
            published_at=NOW,
            url="https://fed.gov/1",
            category="macro",
            importance=5,
            scoring_method="jev",
            why_it_matters="Macro & central bank policy signal",
            related_tickers=[],
        ),
        MarketNewsItemOut(
            id="e1",
            title="Minor NVDA rumor",
            summary=None,
            publisher="Blog",
            published_at=NOW - timedelta(minutes=15),
            url="https://blog.example/2",
            category="corporate",
            importance=2,
            scoring_method="deterministic",
            why_it_matters=None,
            related_tickers=["NVDA"],
        ),
    ])
    cache.set_last_refreshed_at(MARKET_NEWS_KEY, NOW)
    refresher = MarketNewsRefresher(universe, cache, clock=lambda: NOW)
    app = create_app(universe=universe, cache=cache, clock=lambda: NOW, market_news_refresher=refresher)
    client = TestClient(app)

    r = client.get("/api/news")
    assert r.status_code == 200
    body = r.json()
    assert body["totalCount"] == 2
    assert body["matchCount"] == 1
    assert [i["id"] for i in body["items"]] == ["m1"]
    assert body["refreshing"] is False

    r_all = client.get("/api/news?minImportance=1&category=corporate")
    assert r_all.status_code == 200
    assert [i["id"] for i in r_all.json()["items"]] == ["e1"]

    assert client.get("/api/news?minImportance=9").status_code == 422
    assert client.get("/api/news?category=unknown").status_code == 422


def test_api_news_empty_cache_triggers_background_refresh(tmp_path):
    cache = Cache(tmp_path / "db.sqlite3")
    universe = make_universe(["AAPL"])
    gate = threading.Event()
    started = threading.Event()

    def blocked_rss(_url: str) -> str:
        started.set()
        gate.wait(timeout=5)
        return RSS_XML

    refresher = MarketNewsRefresher(
        universe,
        cache,
        fetch_yahoo_news=lambda _s: [],
        fetch_rss=blocked_rss,
        proxy_symbols=(),
        rss_feeds=(RssFeedDef("Federal Reserve", "https://fed.gov/rss", tier=1),),
        attempts=1,
        sleep=lambda _s: None,
        clock=lambda: NOW,
    )
    app = create_app(universe=universe, cache=cache, clock=lambda: NOW, market_news_refresher=refresher)
    client = TestClient(app)

    res = client.get("/api/news")
    assert res.status_code == 200
    assert res.json()["items"] == []
    assert res.json()["refreshing"] is True
    assert started.wait(timeout=5)

    gate.set()
    deadline = time.monotonic() + 5
    while refresher.is_refreshing() and time.monotonic() < deadline:
        time.sleep(0.01)

    res2 = client.get("/api/news")
    assert res2.status_code == 200
    assert res2.json()["refreshing"] is False
    assert len(res2.json()["items"]) == 1


def test_cli_refresh_news(tmp_path):
    cache = Cache(tmp_path / "db.sqlite3")
    universe = make_universe(["AAPL"])
    refresher = MarketNewsRefresher(
        universe,
        cache,
        fetch_yahoo_news=lambda _s: [],
        fetch_rss=lambda _u: RSS_XML,
        proxy_symbols=(),
        rss_feeds=(RssFeedDef("Federal Reserve", "https://fed.gov/rss", tier=1),),
        attempts=1,
        sleep=lambda _s: None,
        clock=lambda: NOW,
    )
    rc = cli_main(["refresh", "news"], market_news_refresher=refresher)
    assert rc == 0
    assert len(cache.read_market_news()) == 1


def test_api_news_joins_related_ticker_quotes(tmp_path):
    cache = Cache(tmp_path / "db.sqlite3")
    universe = make_universe(["NVDA", "AAPL"])
    cache.write_universe(
        [UniverseQuote(ticker="NVDA", name="NVIDIA Corporation", market="us", indices=["sp100"], currency="USD",
                       last_close=181.2, day_change_pct=2.4, data_status="ok")],
        FxOut(date=None, rates={}),
    )
    cache.write_market_news([
        MarketNewsItemOut(
            id="c1", title="NVDA and Apple rally", publisher="CNBC", published_at=NOW, url="https://cnbc.com/c1",
            category="corporate", importance=4, scoring_method="deterministic", related_tickers=["AAPL", "NVDA"],
            sentiment="bullish",
        ),
    ])
    cache.set_last_refreshed_at(MARKET_NEWS_KEY, NOW)
    refresher = MarketNewsRefresher(universe, cache, clock=lambda: NOW)
    client = TestClient(create_app(universe=universe, cache=cache, clock=lambda: NOW, market_news_refresher=refresher))

    item = client.get("/api/news").json()["items"][0]
    assert item["sentiment"] == "bullish"
    assert item["tickers"] == [
        # Valeur jamais cotée : identité seule.
        {"ticker": "AAPL", "name": "AAPL Corp", "currency": None, "lastClose": None, "dayChangePct": None},
        {"ticker": "NVDA", "name": "NVIDIA Corporation", "currency": "USD", "lastClose": 181.2, "dayChangePct": 2.4},
    ]
    # Les cotations ne sont jamais stockées avec l'article.
    assert cache.read_market_news()[0].tickers == []
