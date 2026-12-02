"""Rafraîchissement macro, avec des sources factices (sans réseau)."""
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from yfinance.exceptions import YFRateLimitError

from app.cache import MACRO_KEY, Cache
from app.macro import ECONOMY_SERIES, MARKET_SERIES
from app.refresh import MacroRefresher
from app.source_fred import FredTransientError

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
T1 = T0 + timedelta(days=1)
FIXTURES = Path(__file__).parent / "fixtures" / "fred"
YAHOO = [d.symbol for d in MARKET_SERIES if d.source == "yahoo"]
FRED = [d.symbol for d in MARKET_SERIES if d.source == "fred"] + [d.fred_id for d in ECONOMY_SERIES]
DAILY_FRED = {"T10Y2Y", "BAMLH0A0HYM2", "ECBDFR"}


def weekdays(start: date, end: date) -> list[date]:
    days, d = [], start
    while d <= end:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    return days


def fred_csv(series_id: str) -> str:
    """CSV réel enregistré si la fixture existe, sinon une série synthétique (quotidienne ou mensuelle)."""
    path = FIXTURES / f"{series_id}.csv"
    if path.exists():
        return path.read_text(encoding="utf-8")
    if series_id in DAILY_FRED:
        days = weekdays(date(2024, 1, 1), date(2026, 11, 27))
        rows = [f"{d.isoformat()},{2 + i % 3 * 0.25}" for i, d in enumerate(days)]
    else:
        rows = [f"{date(2023 + i // 12, i % 12 + 1, 1).isoformat()},{100 + i}" for i in range(46)]  # → oct 2026
    return f"observation_date,{series_id}\n" + "\n".join(rows) + "\n"


class FakeSources:
    """Yahoo et FRED factices. `quote_errors` et `fred_errors[série]` : erreurs servies à la suite.
    `block` retient la cotation jusqu'à `release`."""

    def __init__(self, quote_errors=(), fred_errors=None, block=False):
        self.cache: Cache | None = None
        self.quote_errors = list(quote_errors)
        self.fred_errors = {k: list(v) for k, v in (fred_errors or {}).items()}
        self.quote_calls, self.spark_calls, self.fred_calls = [], [], []
        self.seen_before_last_fred: set[str] = set()
        self.block = block
        self.reached, self.release = threading.Event(), threading.Event()

    def quotes(self, symbols):
        self.quote_calls.append(symbols)
        if self.block:
            self.reached.set()
            self.release.wait(timeout=10)
        if self.quote_errors:
            raise self.quote_errors.pop(0)
        return {s: {"symbol": s, "exchangeTimezoneName": "America/New_York"} for s in symbols}

    def sparks(self, symbols):
        self.spark_calls.append(symbols)
        days = weekdays(date(2024, 11, 1), date(2026, 11, 30))
        return {s: [[d.isoformat(), 100.0 + i] for i, d in enumerate(days)] for s in symbols}

    def fred(self, series_id):
        self.fred_calls.append(series_id)
        if series_id == FRED[-1] and self.cache is not None:
            self.seen_before_last_fred = set(self.cache.read_macro()[0])
        if self.fred_errors.get(series_id):
            raise self.fred_errors[series_id].pop(0)
        return fred_csv(series_id)


def make(tmp_path, sources, clock=lambda: T0, sleeps=None):
    cache = Cache(tmp_path / "c.sqlite3")
    sources.cache = cache
    refresher = MacroRefresher(cache, fetch_quotes=sources.quotes, fetch_sparks=sources.sparks,
                               fetch_fred=sources.fred, backoff=0.01, pause=1.0,
                               sleep=sleeps.append if sleeps is not None else (lambda _: None), clock=clock)
    return cache, refresher


def statuses(cache):
    markets, economy = cache.read_macro()
    return {i: s.data_status for i, s in {**markets, **economy}.items()}


def test_full_refresh(tmp_path):
    sleeps = []
    src = FakeSources()
    cache, refresher = make(tmp_path, src, sleeps=sleeps)
    result = refresher.refresh_now()
    assert (result.ok, result.failed) == (36, 0)
    assert len(statuses(cache)) == 36 and set(statuses(cache).values()) == {"ok"}
    assert cache.last_refreshed_at(MACRO_KEY) == T0
    # Scénario « Nombre de requêtes Yahoo » : au plus 3.
    assert len(src.quote_calls) + len(src.spark_calls) == 3
    assert sorted(sum(src.spark_calls, [])) == sorted(YAHOO)
    # Scénario « Requêtes FRED espacées » : 13 requêtes, dans l'ordre du catalogue, une seconde entre deux.
    assert src.fred_calls == FRED and len(FRED) == 13
    assert sleeps == [1.0] * 12


def test_series_visible_before_end(tmp_path):
    src = FakeSources()
    _, refresher = make(tmp_path, src)
    refresher.refresh_now()
    assert {d.id for d in MARKET_SERIES if d.source == "yahoo"} <= src.seen_before_last_fred


def test_failed_fred_series_keeps_previous_values(tmp_path):
    # Scénario « Série FRED en échec ».
    cache, refresher = make(tmp_path, FakeSources())
    refresher.refresh_now()
    before = cache.read_macro()[1]["us-cpi"]
    src = FakeSources(fred_errors={"CPIAUCSL": [FredTransientError("503")] * 3})
    cache, refresher = make(tmp_path, src, clock=lambda: T1)
    result = refresher.refresh_now()
    assert (result.ok, result.failed) == (35, 1)
    after = cache.read_macro()[1]["us-cpi"]
    assert after.data_status == "stale" and after.last == before.last and after.as_of == before.as_of
    assert statuses(cache)["us-unemployment"] == "ok"
    assert src.fred_calls.count("CPIAUCSL") == 3


def test_transient_fred_error_is_retried(tmp_path):
    src = FakeSources(fred_errors={"UNRATE": [FredTransientError("429")]})
    _, refresher = make(tmp_path, src)
    assert refresher.refresh_now().ok == 36
    assert src.fred_calls.count("UNRATE") == 2


def test_network_down(tmp_path):
    # Scénario « Réseau coupé » : la date de fraîcheur ne change pas.
    src = FakeSources(quote_errors=[YFRateLimitError()] * 3,
                      fred_errors={s: [FredTransientError("reset")] * 3 for s in FRED})
    cache, refresher = make(tmp_path, src)
    result = refresher.refresh_now()
    assert (result.ok, result.failed) == (0, 36)
    assert cache.last_refreshed_at(MACRO_KEY) is None
    assert statuses(cache) == {}  # jamais récupérées : rien n'est écrit, elles restent `unavailable`
    assert src.spark_calls == []


def test_quote_failure_still_writes_fred(tmp_path):
    src = FakeSources(quote_errors=[YFRateLimitError()] * 3)
    cache, refresher = make(tmp_path, src)
    assert refresher.refresh_now().ok == 13
    assert len(statuses(cache)) == 13
    assert cache.last_refreshed_at(MACRO_KEY) == T0


def test_single_refresh_at_a_time(tmp_path):
    src = FakeSources(block=True)
    _, refresher = make(tmp_path, src)
    assert refresher.start_background() is True
    assert src.reached.wait(timeout=5)
    assert refresher.is_refreshing() is True
    assert refresher.start_background() is False
    src.release.set()
    for _ in range(200):
        if not refresher.is_refreshing():
            break
        threading.Event().wait(0.05)
    assert refresher.is_refreshing() is False
    assert len(src.quote_calls) == 1
