"""Rafraîchissement macro, avec des sources factices (sans réseau)."""
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from yfinance.exceptions import YFRateLimitError

from app.cache import MACRO_KEY, Cache
from app.macro import ECONOMY_SERIES, MARKET_SERIES, RATE_SERIES, VALUATION_SERIES
from app.refresh import MacroRefresher
from app.source_fred import FredTransientError
from app.source_shiller import ShillerTransientError

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
T1 = T0 + timedelta(days=1)
FIXTURES = Path(__file__).parent / "fixtures" / "fred"
SHILLER = Path(__file__).parent / "fixtures" / "shiller"
SHILLER_PAGE = '<a href="//img1.wsimg.com/blobby/go/x/downloads/ie_data.xls?ver=1">U.S. Stock Markets</a>'
SHILLER_URL = "https://img1.wsimg.com/blobby/go/x/downloads/ie_data.xls?ver=1"
YAHOO = [d.symbol for d in MARKET_SERIES if d.source == "yahoo"]
# Identifiants FRED distincts, dans l'ordre du catalogue.
FRED = list(dict.fromkeys([d.symbol for d in MARKET_SERIES if d.source == "fred"]
                          + [i for d in ECONOMY_SERIES for i in d.fred_ids]
                          + [i for d in RATE_SERIES for i in d.fred_ids]
                          + [i for d in VALUATION_SERIES for i in d.fred_ids]))
DAILY_FRED = {"T10Y2Y", "T10Y3M", "DFII10", "T10YIE", "BAMLH0A0HYM2", "BAMLC0A0CM", "ECBDFR", "RRPONTSYD"}
WEEKLY_FRED = {"WALCL": 2, "WTREGEN": 2, "NFCI": 4}  # jour de la semaine : mercredi, vendredi
TOTAL = len(MARKET_SERIES) + len(ECONOMY_SERIES) + len(RATE_SERIES) + len(VALUATION_SERIES)
SHILLER_SERIES = {"cape", "excess-cape-yield", "sp500-m2"}
# Séries écrites sans Yahoo : FRED et valorisation (S&P 500 absent : pas d'estimation, mais les valeurs officielles).
FRED_SERIES = (sum(d.source == "fred" for d in MARKET_SERIES) + len(ECONOMY_SERIES) + len(RATE_SERIES)
               + len(VALUATION_SERIES))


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
    elif series_id in WEEKLY_FRED:
        days = [d for d in weekdays(date(2024, 1, 1), date(2026, 11, 27)) if d.weekday() == WEEKLY_FRED[series_id]]
        rows = [f"{d.isoformat()},{1000 + i}" for i, d in enumerate(days)]
    else:
        rows = [f"{date(2023 + i // 12, i % 12 + 1, 1).isoformat()},{100 + i}" for i in range(46)]  # → oct 2026
    return f"observation_date,{series_id}\n" + "\n".join(rows) + "\n"


class FakeSources:
    """Yahoo et FRED factices. `quote_errors` et `fred_errors[série]` : erreurs servies à la suite.
    `block` retient la cotation jusqu'à `release`."""

    def __init__(self, quote_errors=(), fred_errors=None, block=False, shiller_file="ie_data_sample.xls",
                 shiller_errors=()):
        self.cache: Cache | None = None
        self.quote_errors = list(quote_errors)
        self.fred_errors = {k: list(v) for k, v in (fred_errors or {}).items()}
        self.quote_calls, self.spark_calls, self.fred_calls, self.shiller_calls = [], [], [], []
        self.shiller_file, self.shiller_errors = shiller_file, list(shiller_errors)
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

    def shiller_page(self):
        self.shiller_calls.append("page")
        if self.shiller_errors:
            raise self.shiller_errors.pop(0)
        return SHILLER_PAGE

    def shiller_xls(self, url):
        self.shiller_calls.append(url)
        return (SHILLER / self.shiller_file).read_bytes()


def make(tmp_path, sources, clock=lambda: T0, sleeps=None):
    cache = Cache(tmp_path / "c.sqlite3")
    sources.cache = cache
    refresher = MacroRefresher(cache, fetch_quotes=sources.quotes, fetch_sparks=sources.sparks,
                               fetch_fred=sources.fred, fetch_shiller_page=sources.shiller_page,
                               fetch_shiller_file=sources.shiller_xls, backoff=0.01, pause=1.0,
                               sleep=sleeps.append if sleeps is not None else (lambda _: None), clock=clock)
    return cache, refresher


def statuses(cache):
    markets, economy, valuation = cache.read_macro()
    return {i: s.data_status for i, s in {**markets, **economy, **valuation}.items()}


def test_full_refresh(tmp_path):
    sleeps = []
    src = FakeSources()
    cache, refresher = make(tmp_path, src, sleeps=sleeps)
    result = refresher.refresh_now()
    assert (result.ok, result.failed) == (TOTAL, 0) and TOTAL == 60  # dont 11 taux sans risque, hors onglet Macro
    assert len(statuses(cache)) == TOTAL and set(statuses(cache).values()) == {"ok"}
    assert cache.last_refreshed_at(MACRO_KEY) == T0
    # Scénario « Nombre de requêtes Yahoo » : au plus 3.
    assert len(src.quote_calls) + len(src.spark_calls) == 3
    assert sorted(sum(src.spark_calls, [])) == sorted(YAHOO)
    # Scénario « Requêtes FRED espacées » : une requête par identifiant distinct, dans l'ordre du catalogue,
    # une seconde entre deux.
    assert src.fred_calls == FRED and len(FRED) == 37
    assert sleeps == [1.0] * 36
    # Scénario « Série partagée » : M2 sert à deux indicateurs, il n'est demandé qu'une fois.
    assert src.fred_calls.count("M2SL") == 1
    # Shiller après FRED : la page, puis le fichier dont elle donne l'adresse.
    assert src.shiller_calls == ["page", SHILLER_URL]
    valuation = cache.read_macro()[2]
    assert valuation["cape"].last == pytest.approx(39.374, abs=1e-3)
    assert valuation["sp500-m2"].period == date(2026, 10, 1)  # dernier mois commun au cours et à M2
    # Estimation par le S&P 500 en cache : son historique factice couvre la fin du trimestre.
    assert valuation["buffett"].estimate is not None and valuation["cape"].estimate is None


def test_unexpected_shiller_format_only_affects_its_indicators(tmp_path):
    # Scénario « Format inattendu ».
    cache, refresher = make(tmp_path, FakeSources())
    refresher.refresh_now()
    before = cache.read_macro()[2]["cape"]
    cache, refresher = make(tmp_path, FakeSources(shiller_file="ie_data_no_cape.xls"), clock=lambda: T1)
    result = refresher.refresh_now()
    assert (result.ok, result.failed) == (TOTAL - 3, 3)
    stale = {i for i, status in statuses(cache).items() if status == "stale"}
    assert stale == SHILLER_SERIES
    after = cache.read_macro()[2]["cape"]
    assert after.last == before.last and after.as_of == before.as_of


def test_shiller_page_is_retried(tmp_path):
    src = FakeSources(shiller_errors=[ShillerTransientError("503")])
    _, refresher = make(tmp_path, src)
    assert refresher.refresh_now().ok == TOTAL
    assert src.shiller_calls == ["page", "page", SHILLER_URL]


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
    assert (result.ok, result.failed) == (TOTAL - 1, 1)
    after = cache.read_macro()[1]["us-cpi"]
    assert after.data_status == "stale" and after.last == before.last and after.as_of == before.as_of
    assert statuses(cache)["us-unemployment"] == "ok"
    assert src.fred_calls.count("CPIAUCSL") == 3


def test_failed_term_only_affects_its_indicator(tmp_path):
    # La liquidité nette dépend de trois séries : l'échec du compte du Trésor ne touche qu'elle.
    cache, refresher = make(tmp_path, FakeSources())
    refresher.refresh_now()
    src = FakeSources(fred_errors={"WTREGEN": [FredTransientError("503")] * 3})
    cache, refresher = make(tmp_path, src, clock=lambda: T1)
    assert refresher.refresh_now().failed == 1
    assert statuses(cache)["fed-net-liquidity"] == "stale"
    assert statuses(cache)["us-m2"] == statuses(cache)["us-nfci"] == "ok"


def test_transient_fred_error_is_retried(tmp_path):
    src = FakeSources(fred_errors={"UNRATE": [FredTransientError("429")]})
    _, refresher = make(tmp_path, src)
    assert refresher.refresh_now().ok == TOTAL
    assert src.fred_calls.count("UNRATE") == 2


def test_network_down(tmp_path):
    # Scénario « Réseau coupé » : la date de fraîcheur ne change pas.
    src = FakeSources(quote_errors=[YFRateLimitError()] * 3,
                      fred_errors={s: [FredTransientError("reset")] * 3 for s in FRED},
                      shiller_errors=[ShillerTransientError("reset")] * 3)
    cache, refresher = make(tmp_path, src)
    result = refresher.refresh_now()
    assert (result.ok, result.failed) == (0, TOTAL)
    assert cache.last_refreshed_at(MACRO_KEY) is None
    assert statuses(cache) == {}  # jamais récupérées : rien n'est écrit, elles restent `unavailable`
    assert src.spark_calls == []


def test_quote_failure_still_writes_fred(tmp_path):
    src = FakeSources(quote_errors=[YFRateLimitError()] * 3)
    cache, refresher = make(tmp_path, src)
    assert refresher.refresh_now().ok == FRED_SERIES
    assert len(statuses(cache)) == FRED_SERIES == 37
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


def test_taux_sans_risque_recuperes_avec_fred(tmp_path):
    # Change add-currency-risk-free-rates : taux en cache ; un échec garde la version précédente.
    src = FakeSources()
    cache, refresher = make(tmp_path, src)
    refresher.refresh_now()
    krw = cache.read_macro()[1]["rate-krw"]
    assert (krw.zone, krw.last, krw.period, krw.data_status) == ("intl", 145.0, date(2026, 10, 1), "ok")
    src.fred_errors = {"IR3TIB01KRM156N": [FredTransientError("reset")] * 3}
    refresher.refresh_now()
    assert cache.read_macro()[1]["rate-krw"].last == 145.0
