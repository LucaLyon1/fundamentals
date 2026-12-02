import threading
import time
from datetime import datetime, timedelta, timezone

from yfinance.exceptions import YFRateLimitError

from app.cache import Cache
from app.models import NewsItem, NewsRecord
from app.news import NewsFetcher

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
ITEM = {"title": "T", "publisher": "P", "published_at": NOW, "url": "https://x", "summary": None}


class FakeNews:
    def __init__(self, failures=(), block=False):
        self.calls = 0
        self.failures = list(failures)
        self.release = threading.Event()
        self.block = block
        self._lock = threading.Lock()

    def __call__(self, ticker):
        with self._lock:
            self.calls += 1
            error = self.failures.pop(0) if self.failures else None
        if self.block:
            self.release.wait(timeout=10)
        if error:
            raise error
        return [ITEM]


def fetcher(tmp_path, fake, clock=lambda: NOW):
    return NewsFetcher(Cache(tmp_path / "c.sqlite3"), fetch=fake, sleep=lambda s: None, clock=clock)


def wait_idle(f, ticker="MSFT"):
    deadline = time.monotonic() + 10
    while f.is_fetching(ticker):
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_first_opening_scenario(tmp_path):
    fake = FakeNews(block=True)
    f = fetcher(tmp_path, fake)
    out = f.news_for("MSFT")
    assert out.items == [] and out.fetched_at is None and out.refreshing is True
    fake.release.set()
    wait_idle(f)
    out = f.news_for("MSFT")
    assert out.items[0].title == "T" and out.fetched_at == NOW and out.refreshing is False


def test_recent_cache_scenario(tmp_path):
    fake = FakeNews()
    f = fetcher(tmp_path, fake)
    f.cache.write_news("MSFT", NewsRecord(items=[NewsItem(**ITEM)], fetched_at=NOW - timedelta(hours=2)))
    assert f.news_for("MSFT").refreshing is False
    assert fake.calls == 0


def test_stale_cache_triggers_fetch(tmp_path):
    fake = FakeNews()
    f = fetcher(tmp_path, fake)
    f.cache.write_news("MSFT", NewsRecord(items=[], fetched_at=NOW - timedelta(hours=7)))
    f.news_for("MSFT")
    wait_idle(f)
    assert fake.calls == 1


def test_simultaneous_requests_scenario(tmp_path):
    fake = FakeNews(block=True)
    f = fetcher(tmp_path, fake)
    for _ in range(5):
        f.news_for("MSFT")
    fake.release.set()
    wait_idle(f)
    assert fake.calls == 1


def test_rate_limit_is_retried(tmp_path):
    fake = FakeNews(failures=[YFRateLimitError()])
    f = fetcher(tmp_path, fake)
    f.news_for("MSFT")
    wait_idle(f)
    assert fake.calls == 2 and f.cache.read_news("MSFT").items[0].title == "T"


def test_yahoo_unavailable_scenario(tmp_path):
    fake = FakeNews(failures=[YFRateLimitError()] * 3)
    yesterday = NOW - timedelta(days=1)
    f = fetcher(tmp_path, fake)
    f.cache.write_news("MSFT", NewsRecord(items=[NewsItem(**ITEM)], fetched_at=yesterday))
    f.news_for("MSFT")
    wait_idle(f)
    assert fake.calls == 3  # tentatives épuisées
    out = f.news_for("MSFT")  # interrogation suivante : pas de nouvel appel, on sert la veille
    assert out.refreshing is False
    assert out.items[0].title == "T" and out.fetched_at == yesterday
    assert fake.calls == 3


def test_retry_after_failure_delay(tmp_path):
    now = [NOW]
    fake = FakeNews(failures=[ValueError("boom")])
    f = fetcher(tmp_path, fake, clock=lambda: now[0])
    f.news_for("MSFT")
    wait_idle(f)
    f.news_for("MSFT")
    assert fake.calls == 1
    now[0] = NOW + timedelta(minutes=15)
    f.news_for("MSFT")
    wait_idle(f)
    assert fake.calls == 2 and f.cache.read_news("MSFT") is not None
