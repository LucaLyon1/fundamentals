"""Compte-gouttes des fiches complètes (spec deep-data-trickle), avec horloge et pauses injectées."""
import time
from datetime import datetime, timedelta, timezone

import pytest
from yfinance.exceptions import YFRateLimitError

from app.cache import Cache
from app.markets import Constituent, Universe
from app.models import StockSnapshot
from app.refresh import Refresher
from app.trickle import DeepTrickle, settings_from_env
from tests.conftest import FakeFetch

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
MARKETS = {"us": ["AAA", "BBB"], "europe": ["SAP.DE"], "asia": ["7203.T"]}


def universe() -> Universe:
    market_members = {m: {t: Constituent(t, f"{t} Corp", (f"idx-{m}",)) for t in tickers} for m, tickers in MARKETS.items()}
    return Universe(index_members={f"idx-{m}": tickers for m, tickers in MARKETS.items()}, market_members=market_members)


def setup(tmp_path, fetch, ages=None, **kwargs):
    """`ages` : âge de la fiche en cache par ticker ; une valeur absente n'a jamais été récupérée."""
    u = universe()
    cache = Cache(tmp_path / "c.sqlite3")
    for ticker, age in (ages or {}).items():
        market = next(m for m, tickers in MARKETS.items() if ticker in tickers)
        cache.upsert(market, StockSnapshot(ticker=ticker, name=ticker, indices=[f"idx-{market}"], data_status="ok",
                                           as_of=NOW - age, pe=10.0))
    refresher = Refresher(u, cache, fetch=fetch, sleep=lambda s: None, clock=lambda: NOW)
    return DeepTrickle(u, cache, refresher, clock=lambda: NOW, **kwargs)


H30, H1 = timedelta(hours=30), timedelta(hours=1)


# --- Ordre de passage ---------------------------------------------------------------

def test_never_fetched_first(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    trickle = setup(tmp_path, fetch, ages={"AAA": H30, "BBB": H30, "SAP.DE": H30})
    step = trickle.step()
    assert (step.kind, step.ticker, step.outcome, step.wait) == ("fetched", "7203.T", "ok", 3.0)
    assert fetch.calls == {"7203.T": 1}
    assert trickle.cache.read_market("asia")["7203.T"].as_of == NOW


def test_oldest_next(tmp_path, base_quote):
    trickle = setup(tmp_path, FakeFetch(base_quote),
                    ages={"AAA": H30, "BBB": timedelta(hours=40), "SAP.DE": H30, "7203.T": H1})
    assert [trickle.step().ticker for _ in range(3)] == ["BBB", "AAA", "SAP.DE"]
    assert trickle.step().kind == "fresh"


def test_fresh_universe_sends_nothing(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    trickle = setup(tmp_path, fetch, ages={t: H1 for ts in MARKETS.values() for t in ts})
    step = trickle.step()
    assert (step.kind, step.wait) == ("fresh", 600.0)  # attente plafonnée à 10 min
    assert fetch.calls == {}


def test_fresh_universe_resumes_when_oldest_expires(tmp_path, base_quote):
    ages = {t: H1 for ts in MARKETS.values() for t in ts} | {"SAP.DE": timedelta(hours=23, minutes=59)}
    assert setup(tmp_path, FakeFetch(base_quote), ages=ages).step().wait == pytest.approx(60.0)


def test_failed_value_does_not_block_the_others(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, failures={"7203.T": [ValueError("boom")]})
    trickle = setup(tmp_path, fetch)
    first = trickle.step()  # univers dans l'ordre des tickers : 7203.T d'abord
    assert (first.ticker, first.outcome, first.wait) == ("7203.T", "failed", 3.0)  # pas de pause
    assert [trickle.step().ticker for _ in range(3)] == ["AAA", "BBB", "SAP.DE"]
    assert trickle.step().kind == "fresh"  # 7203.T ne sera retentée que dans 24 h
    assert fetch.calls["7203.T"] == 1


# --- Priorité au marché ouvert --------------------------------------------------------

def test_market_refresh_suspends_the_trickle(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, block_after=0)
    trickle = setup(tmp_path, fetch, ages={"AAA": H30, "BBB": H30, "SAP.DE": H30})
    trickle.refresher.start_background("asia")
    assert fetch.reached.wait(timeout=5)
    step = trickle.step()
    assert (step.kind, step.wait) == ("busy", 5.0)
    assert fetch.calls == {"7203.T": 1}  # seulement la requête du marché
    fetch.release.set()
    deadline = time.monotonic() + 5
    while trickle.refresher.any_running():
        assert time.monotonic() < deadline
        time.sleep(0.01)
    # La fiche écrite par le marché n'est pas reprise : on passe aux plus anciennes.
    assert trickle.step().ticker == "AAA"
    assert fetch.calls["7203.T"] == 1


# --- Pauses -----------------------------------------------------------------------------

class Pauses:
    """`sleep` factice : note chaque pause et l'état du compte-gouttes, puis l'arrête au bout de `n` pauses."""

    def __init__(self, n):
        self.n, self.waits, self.running = n, [], []
        self.trickle: DeepTrickle | None = None

    def __call__(self, seconds):
        self.waits.append(seconds)
        self.running.append(self.trickle.running)
        if len(self.waits) >= self.n:
            self.trickle._stop.set()


def run_with(trickle, pauses):
    pauses.trickle = trickle
    trickle.sleep = pauses
    assert trickle.start()
    trickle._thread.join(timeout=5)
    assert not trickle._thread.is_alive()


def test_default_rhythm(tmp_path, base_quote):
    pauses = Pauses(3)
    trickle = setup(tmp_path, FakeFetch(base_quote))
    run_with(trickle, pauses)
    assert pauses.waits == [3.0, 3.0, 3.0]
    assert pauses.running == [True, True, True]


def test_rate_limit_pauses_ten_minutes(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, failures={"7203.T": [YFRateLimitError()] * 3})
    pauses = Pauses(2)
    trickle = setup(tmp_path, fetch)
    run_with(trickle, pauses)
    assert pauses.waits == [600.0, 3.0]  # 10 min après les 3 tentatives, puis reprise
    assert pauses.running == [False, True]
    assert fetch.calls["7203.T"] == 4  # la même valeur est reprise après la pause, avec succès
    assert trickle.cache.read_market("asia")["7203.T"].data_status == "ok"


@pytest.mark.parametrize("env, expected", [
    ({}, (True, 3.0)),
    ({"FUNDAMENTALS_TRICKLE_INTERVAL": "1"}, (True, 3.0)),
    ({"FUNDAMENTALS_TRICKLE_INTERVAL": "7.5"}, (True, 7.5)),
    ({"FUNDAMENTALS_TRICKLE_INTERVAL": "abc"}, (True, 3.0)),
    ({"FUNDAMENTALS_TRICKLE": "off"}, (False, 3.0)),
    ({"FUNDAMENTALS_TRICKLE": "OFF"}, (False, 3.0)),
])
def test_settings(env, expected):
    assert settings_from_env(env) == expected


def test_interval_never_below_three_seconds(tmp_path, base_quote):
    assert setup(tmp_path, FakeFetch(base_quote), interval=1).interval == 3.0


def test_disabled_never_starts(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    trickle = setup(tmp_path, fetch, enabled=False)
    assert trickle.start() is False
    assert trickle.running is False
    assert fetch.calls == {}


def test_stop_interrupts_a_pause(tmp_path, base_quote):
    trickle = setup(tmp_path, FakeFetch(base_quote), ages={t: H1 for ts in MARKETS.values() for t in ts})
    assert trickle.start()  # tout est frais : pause de 10 min
    time.sleep(0.2)
    assert trickle.running
    started = time.monotonic()
    trickle.stop()
    assert time.monotonic() - started < 2
    assert not trickle._thread.is_alive()
    assert trickle.running is False


def test_fresh_count(tmp_path, base_quote):
    trickle = setup(tmp_path, FakeFetch(base_quote), ages={"AAA": H1, "BBB": H30, "SAP.DE": timedelta(hours=23)})
    assert trickle.fresh_count() == 2
