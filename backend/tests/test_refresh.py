import threading
from datetime import datetime, timedelta, timezone

import pytest
from yfinance.exceptions import YFRateLimitError

from app.cache import Cache
from app.refresh import Refresher
from tests.conftest import FakeFetch, make_universe

T0 = datetime(2026, 11, 26, 9, 0, tzinfo=timezone.utc)
T1 = T0 + timedelta(days=1)


def refresher(tmp_path, universe, fetch, clock=lambda: T1):
    return Refresher(universe, Cache(tmp_path / "c.sqlite3"), fetch=fetch, sleep=lambda s: None, clock=clock)


def test_failed_ticker_is_isolated_and_keeps_previous_snapshot(tmp_path, base_quote):
    tickers = [f"T{i:03d}" for i in range(100)]
    universe = make_universe(tickers)
    # Veille : tout réussit
    refresher(tmp_path, universe, FakeFetch(base_quote), clock=lambda: T0).refresh_now("us")
    # Aujourd'hui : T042 échoue définitivement (erreur non transitoire)
    fetch = FakeFetch(base_quote, failures={"T042": [ValueError("boom")]})
    r = refresher(tmp_path, universe, fetch)
    result = r.refresh_now("us")

    assert (result.ok, result.failed) == (99, 1)
    cached = r.cache.read_market("us")
    assert cached["T042"].data_status == "stale"
    assert cached["T042"].as_of == T0
    assert all(cached[t].data_status == "ok" and cached[t].as_of == T1 for t in tickers if t != "T042")
    assert fetch.calls["T042"] == 1  # pas de nouvelle tentative sur une erreur non transitoire
    assert r.cache.last_refreshed_at("us") == T1


def test_failure_without_previous_snapshot_stays_absent(tmp_path, base_quote):
    r = refresher(tmp_path, make_universe(["AAA", "BBB"]), FakeFetch(base_quote, failures={"BBB": [ValueError()]}))
    r.refresh_now("us")
    assert set(r.cache.read_market("us")) == {"AAA"}  # BBB sera servi en identité seule (unavailable)


@pytest.mark.parametrize("error", [YFRateLimitError(), ConnectionError("reset")])
def test_transient_error_is_retried(tmp_path, base_quote, error):
    fetch = FakeFetch(base_quote, failures={"AAA": [error]})
    r = refresher(tmp_path, make_universe(["AAA"]), fetch)
    assert r.refresh_now("us").ok == 1
    assert fetch.calls["AAA"] == 2
    assert r.cache.read_market("us")["AAA"].data_status == "ok"


def test_gives_up_after_three_attempts(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, failures={"AAA": [YFRateLimitError()] * 5})
    r = refresher(tmp_path, make_universe(["AAA"]), fetch)
    assert r.refresh_now("us").failed == 1
    assert fetch.calls["AAA"] == 3


def test_shared_ticker_fetched_once(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    r = refresher(tmp_path, make_universe(["AAPL", "JPM"], ["AAPL", "ASML"]), fetch)
    r.refresh_now("us")
    assert fetch.calls == {"AAPL": 1, "JPM": 1, "ASML": 1}
    assert r.cache.read_market("us")["AAPL"].indices == ["sp100", "nasdaq100"]


def test_market_refresh_records_details_without_extra_calls_scenario(tmp_path, base_quote):
    universe = make_universe(["AAPL", "MSFT"])
    fetch = FakeFetch(base_quote)
    r = refresher(tmp_path, universe, fetch)
    r.refresh_now("us")
    assert fetch.calls == {"AAPL": 1, "MSFT": 1}  # un seul appel par valeur, comme avant
    rec = r.cache.read_details("us", "AAPL")
    assert rec.history[-1].close == base_quote.last_close
    assert rec.history[-1].date == base_quote.last_close_date
    assert len(rec.history) == len(base_quote.sessions)
    assert rec.details.operating_margin == pytest.approx(33.009997)
    assert [m.period for m in rec.consensus_trend] == ["-3m", "-2m", "-1m", "0m"]
    assert rec.target_range.high == 425.0


def test_failed_ticker_keeps_previous_details_scenario(tmp_path, base_quote):
    universe = make_universe(["AAPL"])
    refresher(tmp_path, universe, FakeFetch(base_quote), clock=lambda: T0).refresh_now("us")
    r = refresher(tmp_path, universe, FakeFetch(base_quote, failures={"AAPL": [ValueError("boom")]}))
    r.refresh_now("us")
    assert r.cache.read_market("us")["AAPL"].data_status == "stale"
    assert r.cache.read_details("us", "AAPL").history[-1].close == base_quote.last_close


# --- Récupération d'une valeur (compte-gouttes) -----------------------------------

def test_refresh_one_ok_reads_previous_and_writes(tmp_path, base_quote):
    universe = make_universe(["AAA", "BBB"])
    r = refresher(tmp_path, universe, FakeFetch(base_quote))
    assert r.refresh_one("us", universe.market_members["us"]["AAA"]) == "ok"
    cached = r.cache.read_market("us")
    assert set(cached) == {"AAA"} and cached["AAA"].as_of == T1
    assert r.cache.read_details("us", "AAA") is not None
    assert r.cache.last_refreshed_at("us") is None  # une valeur seule ne rend pas le marché frais


def test_refresh_one_persistent_rate_limit(tmp_path, base_quote):
    universe = make_universe(["AAA"])
    refresher(tmp_path, universe, FakeFetch(base_quote), clock=lambda: T0).refresh_now("us")
    fetch = FakeFetch(base_quote, failures={"AAA": [YFRateLimitError()] * 3})
    r = refresher(tmp_path, universe, fetch)
    assert r.refresh_one("us", universe.market_members["us"]["AAA"]) == "rate_limited"
    assert fetch.calls["AAA"] == 3
    stale = r.cache.read_market("us")["AAA"]
    assert (stale.data_status, stale.as_of) == ("stale", T0)


def test_refresh_one_other_failure(tmp_path, base_quote):
    universe = make_universe(["AAA"])
    r = refresher(tmp_path, universe, FakeFetch(base_quote, failures={"AAA": [ValueError()]}))
    assert r.refresh_one("us", universe.market_members["us"]["AAA"]) == "failed"


def test_any_running(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, block_after=0)
    r = refresher(tmp_path, make_universe(["AAA"]), fetch)
    assert not r.any_running()
    r.start_background("us")
    assert fetch.reached.wait(timeout=5)
    assert r.any_running()
    fetch.release.set()
    for _ in range(500):
        if not r.any_running():
            break
        threading.Event().wait(0.01)
    assert not r.any_running()
