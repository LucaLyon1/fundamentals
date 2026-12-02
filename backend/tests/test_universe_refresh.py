"""Rafraîchissement de la couche légère de l'univers, avec une source factice (sans réseau)."""
import threading
from datetime import datetime, timedelta, timezone

import pytest
from yfinance.exceptions import YFRateLimitError

from app.cache import UNIVERSE_KEY, Cache
from app.markets import load_universe
from app.refresh import UniverseRefresher
from app.source_yahoo import batches
from app.universe import members

T0 = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
T1 = T0 + timedelta(days=1)
UNIVERSE = load_universe()
TICKERS = [c.ticker for _, c in members(UNIVERSE)]
FX_QUOTES = {"EURUSD=X": 1.1, "EURGBP=X": 0.85, "EURJPY=X": 175.0}


def closes(n=70, start=100.0):
    day = datetime(2026, 8, 3).date()
    rows = []
    while len(rows) < n:
        if day.weekday() < 5:
            rows.append([day.isoformat(), start + len(rows) % 5])
        day += timedelta(days=1)
    return rows


class FakeSource:
    """Cotation et historiques factices. `quote_errors` / `spark_errors` : erreurs servies à la suite,
    `spark_errors` par premier ticker de paquet. `block` retient la cotation jusqu'à `release`."""

    def __init__(self, pe=20.0, quote_errors=(), spark_errors=None, missing=(), block=False):
        self.pe = pe
        self.quote_errors = list(quote_errors)
        self.spark_errors = {k: list(v) for k, v in (spark_errors or {}).items()}
        self.missing = set(missing)
        self.quote_calls: list[list[str]] = []
        self.spark_calls: list[list[str]] = []
        self.block = block
        self.reached, self.release = threading.Event(), threading.Event()

    def quotes(self, symbols):
        self.quote_calls.append(symbols)
        if self.block:
            self.reached.set()
            self.release.wait(timeout=10)
        if self.quote_errors:
            raise self.quote_errors.pop(0)
        out = {s: {"symbol": s, "regularMarketPrice": rate} for s, rate in FX_QUOTES.items()}
        for s in symbols:
            if s not in FX_QUOTES and s not in self.missing:
                out[s] = {"symbol": s, "currency": "USD", "exchangeTimezoneName": "America/New_York",
                          "marketCap": 1.1e9, "trailingPE": self.pe}
        return out

    def sparks(self, symbols):
        self.spark_calls.append(symbols)
        errors = self.spark_errors.get(symbols[0])
        if errors:
            raise errors.pop(0)
        return {s: closes() for s in symbols}


def make(tmp_path, source, clock=lambda: T1):
    return UniverseRefresher(UNIVERSE, Cache(tmp_path / "c.sqlite3"), fetch_quotes=source.quotes,
                             fetch_sparks=source.sparks, sleep=lambda s: None, clock=clock)


def test_request_count(tmp_path):
    source = FakeSource()
    result = make(tmp_path, source).refresh_now()
    assert len(source.quote_calls) == 1
    assert source.quote_calls[0] == TICKERS + list(FX_QUOTES)
    assert len(source.spark_calls) == 28
    assert all(len(b) <= 20 for b in source.spark_calls)
    assert (result.ok, result.failed) == (542, 0)


def test_refresh_writes_quotes_fx_and_freshness(tmp_path):
    r = make(tmp_path, FakeSource())
    r.refresh_now()
    cached = r.cache.read_universe()
    assert len(cached) == 542
    aapl = cached["AAPL"]
    assert (aapl.market, aapl.indices, aapl.data_status, aapl.as_of) == ("us", ["sp100", "nasdaq100"], "ok", T1)
    assert aapl.market_cap_eur == pytest.approx(1e9)
    assert aapl.vol30 is not None and aapl.perf1m is not None
    assert r.cache.read_fx().rates == {"USD": 1.1, "GBP": 0.85, "JPY": 175.0}
    assert r.cache.read_fx().date == T1.date()
    assert r.cache.last_refreshed_at(UNIVERSE_KEY) == T1


def test_failed_spark_batch_is_isolated(tmp_path):
    make(tmp_path, FakeSource(pe=18.0), clock=lambda: T0).refresh_now()
    failing = batches(TICKERS, 20)[3]
    source = FakeSource(pe=25.0, spark_errors={failing[0]: [ConnectionError("reset")] * 3})
    r = make(tmp_path, source)
    result = r.refresh_now()

    assert (result.ok, result.failed) == (522, 20)
    assert len(source.spark_calls) == 28 + 2  # deux nouvelles tentatives sur le paquet en échec
    cached = r.cache.read_universe()
    for t in failing:
        assert (cached[t].data_status, cached[t].as_of, cached[t].pe) == ("stale", T0, 18.0)
    others = [t for t in TICKERS if t not in failing]
    assert all(cached[t].data_status == "ok" and cached[t].as_of == T1 and cached[t].pe == 25.0 for t in others)
    assert r.cache.last_refreshed_at(UNIVERSE_KEY) == T1


def test_failed_batch_without_previous_stays_unavailable(tmp_path):
    failing = batches(TICKERS, 20)[0]
    r = make(tmp_path, FakeSource(spark_errors={failing[0]: [ValueError("boom")]}))
    r.refresh_now()
    assert not set(failing) & set(r.cache.read_universe())


def test_missing_quote_keeps_previous(tmp_path):
    make(tmp_path, FakeSource(), clock=lambda: T0).refresh_now()
    r = make(tmp_path, FakeSource(missing={"AAPL"}))
    assert r.refresh_now().failed == 1
    assert r.cache.read_universe()["AAPL"].data_status == "stale"


def test_quote_failure_leaves_cache_untouched(tmp_path):
    make(tmp_path, FakeSource(pe=18.0), clock=lambda: T0).refresh_now()
    source = FakeSource(pe=25.0, quote_errors=[YFRateLimitError()] * 3)
    r = make(tmp_path, source)
    with pytest.raises(YFRateLimitError):
        r.refresh_now()
    assert len(source.quote_calls) == 3  # retentée avec délai croissant
    assert source.spark_calls == []
    assert r.cache.read_universe()["AAPL"].pe == 18.0
    assert r.cache.last_refreshed_at(UNIVERSE_KEY) == T0
    assert not r.is_refreshing()


def test_transient_quote_error_is_retried(tmp_path):
    source = FakeSource(quote_errors=[YFRateLimitError()])
    assert make(tmp_path, source).refresh_now().ok == 542
    assert len(source.quote_calls) == 2


def test_single_refresh_at_a_time(tmp_path):
    source = FakeSource(block=True)
    r = make(tmp_path, source)
    assert r.start_background() is True
    assert source.reached.wait(timeout=5)
    assert r.is_refreshing()
    assert r.start_background() is False
    with pytest.raises(RuntimeError):
        r.refresh_now()
    source.release.set()
    for _ in range(200):
        if not r.is_refreshing():
            break
        threading.Event().wait(0.02)
    assert not r.is_refreshing()
    assert len(source.quote_calls) == 1
    assert len(r.cache.read_universe()) == 542
