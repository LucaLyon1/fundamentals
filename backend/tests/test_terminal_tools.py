"""Outils déterministes et fetch à la demande du Terminal (spec ai-terminal)."""
import json
import math
import threading
from datetime import date, datetime, timedelta, timezone

import pytest

from app.cache import MACRO_KEY, MARKET_NEWS_KEY, Cache
from app.models import EconomySeriesOut, MarketNewsItemOut, MarketSeriesOut, MacroPoint, ScreenerStock
from app.refresh import Refresher
from app.source_yahoo import normalize_financials
from app.terminal_tools import (
    DropScreenParams, FetchTask, TerminalTools, annual_vol, drop_criteria, market_breadth, max_drawdown,
    screen_drops,
)
from tests.conftest import FIXTURES, FakeFetch, make_universe

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
FINANCIALS = json.loads((FIXTURES / "financials_AAPL.json").read_text(encoding="utf-8"))
HISTORY_2Y = json.loads((FIXTURES / "history_AAPL_2y.json").read_text(encoding="utf-8"))


class FakeYahoo:
    """Faux `download_financials` / `download_history` : compte les appels, peut échouer ou se bloquer."""

    def __init__(self, fail: bool = False, gate: threading.Event | None = None):
        self.fail, self.gate = fail, gate
        self.calls: list[str] = []
        self._lock = threading.Lock()

    def financials(self, ticker):
        with self._lock:
            self.calls.append(f"financials:{ticker}")
        if self.gate is not None:
            self.gate.wait(timeout=5)
        if self.fail:
            raise ConnectionError("Yahoo indisponible")
        return FINANCIALS

    def history(self, ticker, period):
        with self._lock:
            self.calls.append(f"history:{ticker}:{period}")
        if self.fail:
            raise ConnectionError("Yahoo indisponible")
        return HISTORY_2Y


@pytest.fixture
def env(tmp_path, base_quote):
    universe = make_universe(["AAPL", "MSFT", "NVDA"])
    cache = Cache(tmp_path / "c.sqlite3")
    fetch = FakeFetch(base_quote)
    refresher = Refresher(universe, cache, fetch=fetch, sleep=lambda _: None, clock=lambda: NOW)
    yahoo = FakeYahoo()
    tools = TerminalTools(universe, cache, refresher, fetch_financials=yahoo.financials,
                          fetch_history=yahoo.history, sleep=lambda _: None, clock=lambda: NOW)
    return tools, cache, refresher, fetch, yahoo


def test_cached_data_needs_no_network(env):
    # Scénario « Données déjà en cache » : fiche de moins de 24 h, aucun état pluriannuel demandé.
    tools, _, refresher, fetch, yahoo = env
    refresher.refresh_now("us")
    calls_after_refresh = sum(fetch.calls.values())
    assert tools.fetch_plan(["AAPL"]) == []
    facts = tools.lookup_stock("AAPL")
    assert facts.row.ticker == "AAPL" and facts.row.pe is not None
    assert facts.provenance.as_of == NOW and facts.provenance.stale is False
    assert "yahoo:fiche" in facts.provenance.sources
    assert sum(fetch.calls.values()) == calls_after_refresh and yahoo.calls == []


def test_on_demand_financials_are_fetched_and_cached(env):
    # Scénario « Fetch à la demande déclenché » : états financiers absents du cache.
    tools, cache, refresher, _, yahoo = env
    refresher.refresh_now("us")
    plan = tools.fetch_plan(["AAPL"], financials=True)
    assert plan == [FetchTask("financials", "AAPL")]
    assert tools.get_financials("AAPL") is None

    assert tools.run_fetch(plan[0]) is True
    assert cache.read_on_demand("financials:AAPL").as_of == NOW
    statements = tools.get_financials("AAPL")
    assert [p.isoformat() for p in statements.periods] == ["2025-09-30", "2024-09-30", "2023-09-30", "2022-09-30"]
    revenue = next(l for l in statements.lines if l.line == "Total Revenue")
    assert revenue.values[0] == 416161000000.0 and revenue.statement == "income"
    assert statements.provenance.as_of == NOW and not statements.provenance.stale

    # Deuxième demande dans les 24 h : servie depuis SQLite.
    assert tools.fetch_plan(["AAPL"], financials=True) == []
    assert yahoo.calls == ["financials:AAPL"]


def test_concurrent_fetches_share_one_yahoo_call(env):
    tools, _, _, _, _ = env
    gate = threading.Event()
    yahoo = FakeYahoo(gate=gate)
    tools.fetch_financials = yahoo.financials
    results = []
    threads = [threading.Thread(target=lambda: results.append(tools.run_fetch(FetchTask("financials", "AAPL"))))
               for _ in range(3)]
    for t in threads:
        t.start()
    gate.set()
    for t in threads:
        t.join(timeout=5)
    assert results == [True, True, True]
    assert yahoo.calls == ["financials:AAPL"]


def test_failed_fetch_keeps_stale_data(env):
    tools, cache, _, _, _ = env
    old = NOW - timedelta(days=3)
    cache.write_on_demand("financials:AAPL", "financials", normalize_financials(FINANCIALS), old)
    assert tools.fetch_plan(["AAPL"], financials=True)[-1] == FetchTask("financials", "AAPL")
    tools.fetch_financials = FakeYahoo(fail=True).financials
    assert tools.run_fetch(FetchTask("financials", "AAPL")) is False
    statements = tools.get_financials("AAPL")
    assert statements.provenance.stale is True and statements.provenance.as_of == old


def test_missing_stock_record_is_fetched(env):
    # Fiche `unavailable` (jamais récupérée) : une seule valeur est récupérée, pas tout le marché.
    tools, _, _, fetch, _ = env
    facts = tools.lookup_stock("NVDA")
    assert facts.provenance.stale is True and facts.snapshot is None
    assert tools.fetch_plan(["NVDA"]) == [FetchTask("stock", "NVDA")]
    assert tools.run_fetch(FetchTask("stock", "NVDA")) is True
    assert fetch.calls == {"NVDA": 1}
    facts = tools.lookup_stock("NVDA")
    assert facts.snapshot is not None and facts.provenance.stale is False and facts.history


def test_long_history_and_risk_metrics(env):
    tools, _, refresher, _, _ = env
    refresher.refresh_now("us")
    assert tools.compute_risk_metrics("AAPL").period == "6mo"
    task = FetchTask("history_long", "AAPL", "2y")
    assert tools.fetch_plan(["AAPL"], long_history="2y") == [task]
    assert tools.run_fetch(task)
    risk = tools.compute_risk_metrics("AAPL")
    closes = [c for _, c in HISTORY_2Y]
    assert risk.period == "2y" and risk.sessions == len(closes)
    assert risk.annual_vol == pytest.approx(annual_vol(closes))
    assert risk.max_drawdown == pytest.approx(max_drawdown(closes)) and risk.max_drawdown < 0
    assert risk.period_return == pytest.approx((closes[-1] / closes[0] - 1) * 100)
    assert risk.provenance.sources == ["yahoo:history"]


def test_pure_risk_helpers():
    assert max_drawdown([100, 120, 90, 130]) == pytest.approx(-25.0)
    assert max_drawdown([100]) is None
    assert annual_vol([100, 100]) is None


def test_resolve_and_match_tickers(env):
    tools, *_ = env
    assert tools.resolve_tickers(["nvda", "AAPL", "ZZZZ", "NVDA"]) == ["NVDA", "AAPL"]
    assert tools.match_text("Compare NVDA et AAPL") == ["NVDA", "AAPL"]


def test_macro_and_news_snapshots(env):
    tools, cache, _, _, _ = env
    cache.write_macro_series(MarketSeriesOut(
        id="us10y", label="10 ans", source="yahoo", unit="rate", last=4.2, last_date=date(2026, 11, 26),
        history=[MacroPoint(date=date(2026, 11, 26), value=4.2)], data_status="ok", as_of=NOW))
    cache.write_macro_series(EconomySeriesOut(
        id="us-cpi", label="CPI", zone="us", frequency="monthly", unit="percent", last=2.9, data_status="ok",
        as_of=NOW))
    cache.set_last_refreshed_at(MACRO_KEY, NOW)
    macro = tools.get_macro_snapshot()
    assert [s.id for s in macro.markets] == ["us10y"] and macro.markets[0].history == []
    assert [s.id for s in macro.economy] == ["us-cpi"]
    assert macro.provenance.stale is False

    def item(i, tickers, importance):
        return MarketNewsItemOut(id=i, title=f"Titre {i}", published_at=NOW, url=f"https://x/{i}",
                                 category="corporate", importance=importance, scoring_method="deterministic",
                                 related_tickers=tickers)

    cache.write_market_news([item("a", ["NVDA"], 3), item("b", [], 5)])
    cache.set_last_refreshed_at(MARKET_NEWS_KEY, NOW)
    assert [i.id for i in tools.get_relevant_news(["NVDA"]).items] == ["a"]
    assert [i.id for i in tools.get_relevant_news(["MSFT"]).items] == ["b", "a"]


# --- Screening des baisses sans justification visible -------------------------------------

def _stock(ticker, market="us", sector="Technology", **fields):
    base = dict(perf1m=-2.0, perf3m=-20.0, revenue_growth=8.0, earnings_growth=12.0, operating_margin=25.0,
                recommendation_label="buy", upside_pct=30.0, pe=30.0, forward_pe=22.0)
    return ScreenerStock(ticker=ticker, name=f"{ticker} Inc", market=market, indices=[], sector=sector,
                         **{**base, **fields})


SCREEN_ROWS = [
    _stock("AAA", perf3m=-35.0),
    _stock("BBB", perf3m=-12.0),
    _stock("FLAT", perf3m=-3.0),                       # pas assez de baisse
    _stock("SHRINK", revenue_growth=-4.0),             # chiffre d'affaires en recul
    _stock("NOEPS", earnings_growth=None),             # donnée manquante : exclue
    _stock("HOLD", recommendation_label="hold"),       # consensus pas assez positif
    _stock("LOWUP", upside_pct=5.0),                   # upside insuffisant
    _stock("EUR1", market="europe", sector="Industrials", perf3m=-25.0),
]


def test_screen_keeps_fallen_stocks_whose_fundamentals_hold():
    scope, rows, matched = screen_drops(SCREEN_ROWS, DropScreenParams())
    assert scope == 8 and matched == 3
    assert [r.ticker for r in rows] == ["AAA", "EUR1", "BBB"]  # plus forte baisse d'abord
    aaa = rows[0]
    assert aaa.perf == -35.0 and aaa.forward_pe == 22.0 and aaa.recommendation_label == "buy"
    # Médiane du secteur Technology sur le marché US (7 valeurs), et du marché US.
    assert aaa.sector_median == -20.0 and aaa.market_median == -20.0
    # Trop peu de valeurs industrielles européennes pour une médiane fiable.
    assert rows[1].sector_median is None and rows[1].market_median is None


def test_screen_filters_market_sector_period_and_threshold():
    _, rows, _ = screen_drops(SCREEN_ROWS, DropScreenParams(markets=["europe"]))
    assert [r.ticker for r in rows] == ["EUR1"]
    _, rows, _ = screen_drops(SCREEN_ROWS, DropScreenParams(sectors=["Technology", "Inconnu"]))
    assert [r.ticker for r in rows] == ["AAA", "BBB"]
    _, rows, _ = screen_drops(SCREEN_ROWS, DropScreenParams(min_drop=30))
    assert [r.ticker for r in rows] == ["AAA"]
    # Sur 1 mois, aucune valeur ne baisse de 10 % : rien n'est retenu.
    assert screen_drops(SCREEN_ROWS, DropScreenParams(period="1m"))[1] == []


def test_screen_criteria_are_stated_in_plain_french():
    criteria = drop_criteria(DropScreenParams(period="1m", min_drop=12.5, markets=["us", "asia"], sectors=["Energy"]))
    assert criteria[0] == "Baisse d'au moins 12,5\u00a0% sur 1 mois"
    assert "Consensus Achat ou Achat fort, upside d'au moins 10\u00a0%" in criteria
    assert criteria[-2:] == ["Marchés : États-Unis, Asie", "Secteurs : Energy"]


def test_screen_reads_the_whole_universe_from_the_cache(env):
    tools, cache, refresher, _, _ = env
    refresher.refresh_now("us")
    screen = tools.screen_drops(DropScreenParams(min_drop=0.0001))
    assert screen.scope_count == 3 and screen.match_count == len(screen.rows)
    assert screen.provenance.sources == ["yahoo:cotation", "yahoo:fiche"]


# --- Largeur de marché et indicateurs techniques (spec terminal-specialists) ------------------

def test_market_breadth_medians_and_share_above_ma200():
    rows = [
        _stock("A", perf1m=1.0, perf3m=5.0, from_ma200=3.0, forward_pe=20.0, vol30=20.0),
        _stock("B", perf1m=3.0, perf3m=7.0, from_ma200=-2.0, forward_pe=-5.0, vol30=30.0),
        _stock("C", perf1m=None, perf3m=9.0, from_ma200=None, forward_pe=None, vol30=None),
        _stock("E", market="europe", sector="Industrials", perf1m=-1.0, from_ma200=4.0),
    ]
    markets, sectors = market_breadth(rows)
    us = next(m for m in markets if m.key == "us")
    assert us.count == 3
    assert us.perf1m == pytest.approx(2.0)  # C exclue de cet agrégat seulement
    assert us.perf3m == pytest.approx(7.0)
    assert us.above_ma200 == pytest.approx(50.0)  # A au-dessus, B en dessous, C inconnue
    assert us.forward_pe == pytest.approx(20.0)  # P/E négatif exclu
    assert us.vol30 == pytest.approx(25.0)
    assert [s.key for s in sectors] == ["Industrials", "Technology"]
    assert [m.key for m in markets] == ["us", "europe"]


def test_market_breadth_limited_to_requested_sectors():
    _, sectors = market_breadth([_stock("A"), _stock("E", sector="Energy")], ["Energy"])
    assert [s.key for s in sectors] == ["Energy"]


def test_market_breadth_tool_reads_cache_only(env):
    tools, _, refresher, _, yahoo = env
    refresher.refresh_now("us")
    breadth = tools.market_breadth()
    assert [m.key for m in breadth.markets] == ["us"] and breadth.markets[0].count == 3
    assert breadth.provenance.sources == ["yahoo:cotation"]
    assert yahoo.calls == []


def test_technical_snapshot_on_long_history(env):
    tools, _, refresher, _, _ = env
    refresher.refresh_now("us")
    assert tools.run_fetch(FetchTask("history_long", "AAPL", "2y"))
    tech = tools.technical_snapshot("AAPL")
    assert tech.period == "2y" and tech.sessions == len(HISTORY_2Y)
    assert tech.sma200 is not None and tech.rsi14 is not None
    assert tech.provenance.sources == ["yahoo:history"]


def test_technical_snapshot_without_history_is_null(env):
    tools, _, _, _, _ = env
    tech = tools.technical_snapshot("MSFT")  # rien en cache : ni fiche ni historique
    assert tech.sessions == 0
    assert tech.sma50 is None and tech.rsi14 is None and tech.macd is None and tech.supports == []


# --- Panier construit (spec basket-analytics) -------------------------------------------

def test_basket_fetches_one_full_history_per_stock(env):
    tools, _, refresher, _, yahoo = env
    refresher.refresh_now("us")
    plan = tools.basket_fetch_plan(["AAPL", "MSFT", "NVDA"])
    assert plan == [FetchTask("history_long", t, "max") for t in ("AAPL", "MSFT", "NVDA")]
    assert all(tools.run_fetch(t) for t in plan)
    assert yahoo.calls == ["history:AAPL:max", "history:MSFT:max", "history:NVDA:max"]
    assert tools.basket_fetch_plan(["AAPL", "MSFT", "NVDA"]) == []  # cache de moins de 24 h


def test_full_history_does_not_change_chart_or_screening_history(env):
    tools, _, refresher, _, _ = env
    refresher.refresh_now("us")
    tools.run_fetch(FetchTask("history_long", "AAPL", "max"))
    assert tools.price_history("AAPL")[0] == "6mo"  # le graphique et le risque ignorent `max`
    assert tools.fetch_plan(["AAPL"], False, "1y") == [FetchTask("history_long", "AAPL", "1y")]
    year, two = tools.basket_history("AAPL")
    assert year[0] == "1y" and two[0] == "2y" and len(two[1]) <= 504
    assert (year[1][-1].date - year[1][0].date).days <= 366


def test_build_basket_from_cache(env):
    tools, _, refresher, _, yahoo = env
    refresher.refresh_now("us")
    for t in tools.basket_fetch_plan(["AAPL", "MSFT"]):
        tools.run_fetch(t)
    calls = len(yahoo.calls)
    facts = tools.build_basket(["AAPL", "MSFT"], "basket-1")
    assert len(yahoo.calls) == calls  # aucun appel réseau
    a = facts.analysis
    assert [r.ticker for r in a.rows] == ["AAPL", "MSFT"] and a.correlation.tickers == ["AAPL", "MSFT"]
    assert a.rows[0].vol252 is not None and a.rows[0].position.all_time_high is not None
    assert a.correlation.matrix[0][1] is not None  # même série de test : corrélation 1
    assert facts.missing_history == [] and facts.provenance.as_of == NOW
    assert "yahoo:history" in facts.provenance.sources


def test_failed_history_leaves_metrics_null(env):
    tools, _, refresher, _, yahoo = env
    refresher.refresh_now("us")
    yahoo.fail = True
    assert tools.run_fetch(FetchTask("history_long", "AAPL", "max")) is False
    facts = tools.build_basket(["AAPL", "MSFT"], "basket-1")
    row = facts.analysis.rows[0]
    assert facts.missing_history == ["AAPL", "MSFT"]
    assert row.vol30 is None and row.position.all_time_high is None
    assert facts.analysis.correlation.matrix[0][1] is None
    assert row.dividend_yield is not None or row.verdict  # le panier reste affiché


def test_propose_basket_by_criteria(env):
    tools, cache, refresher, _, _ = env
    refresher.refresh_now("us")
    from app.basket import BasketParams
    from app.models import FxOut, UniverseQuote
    caps = {"AAPL": 3e12, "MSFT": 2.8e12, "NVDA": 2.5e12}
    cache.write_universe([UniverseQuote(ticker=t, name=t, market="us", indices=["sp100"], currency="USD",
                                        market_cap_eur=c, data_status="ok", as_of=datetime.now(timezone.utc))
                          for t, c in caps.items()], FxOut(date=None, rates={}))
    params = BasketParams(count=2, markets=["us"])
    candidates = tools.basket_candidates(params)
    assert candidates and set(candidates) <= {"AAPL", "MSFT", "NVDA"}
    for t in tools.basket_fetch_plan(candidates):
        tools.run_fetch(t)
    facts = tools.propose_basket(params, candidates, "basket-2")
    assert facts.mode == "criteria" and len(facts.analysis.rows) == 2
    assert facts.criteria[:2] == ["2 valeurs", "États-Unis"]
    assert tools.propose_basket(BasketParams(markets=["asia"]), [], "basket-3") is None


def test_dual_listings_are_one_company_in_a_named_basket(tmp_path):
    # Scénario « Panier de valeurs citées » : ASML à New York et à Amsterdam ne font qu'une valeur ; BA et BA.L non.
    from app.ai_clients import ReplayJevClient, ReplayLLMClient
    from app.basket import BasketParams
    from app.markets import Constituent, Universe
    from app.models import TerminalStreamRequest
    from app.terminal_service import RequestReading, TerminalService
    us = {"ASML": Constituent("ASML", "ASML Holding N.V. New York Registry Shares", ("nasdaq100",)),
          "BA": Constituent("BA", "Boeing", ("sp100",))}
    europe = {"ASML.AS": Constituent("ASML.AS", "ASML Holding", ("eurostoxx50",)),
              "SAP.DE": Constituent("SAP.DE", "SAP", ("eurostoxx50",)),
              "BA.L": Constituent("BA.L", "BAE Systems", ("ftse100",))}
    universe = Universe(index_members={"sp100": ["BA"], "nasdaq100": ["ASML"], "eurostoxx50": ["ASML.AS", "SAP.DE"],
                                       "ftse100": ["BA.L"], "nikkei225": []},
                        market_members={"us": us, "europe": europe, "asia": {}})
    cache = Cache(tmp_path / "c.sqlite3")
    tools = TerminalTools(universe, cache, Refresher(universe, cache), clock=lambda: NOW)
    assert tools.same_company("ASML", "ASML.AS") and not tools.same_company("BA", "BA.L")
    service = TerminalService(tools, ReplayJevClient({}), ReplayLLMClient({}), clock=lambda: NOW)

    def cited(prompt, include):
        reading = RequestReading(basket_params=BasketParams(include=include))
        return service._basket_request(TerminalStreamRequest(prompt=prompt), reading)[1]

    assert cited("Un Phoenix sur ASML, SAP et LVMH", ["ASML.AS", "SAP.DE"]) == ["ASML.AS", "SAP.DE"]
    assert cited("Panier ASML et SAP", []) == ["ASML", "SAP.DE"]
    assert cited("Panier Boeing et BAE Systems", ["BA", "BA.L"]) == ["BA", "BA.L"]


# --- Analyses d'un produit (spec product-analytics) ---------------------------------------------

def test_product_closes_on_common_sessions_without_network(env):
    tools, cache, refresher, _, yahoo = env
    refresher.refresh_now("us")
    days = [f"2020-01-{d:02d}" for d in (2, 3, 6, 7, 8, 9, 10)]
    cache.write_on_demand("history_long:AAPL:max", "history_long", [[d, 100 + i] for i, d in enumerate(days)], NOW)
    # MSFT : un jour férié propre (le 7) et une séance de plus (le 13).
    other = [d for d in days if d != "2020-01-07"] + ["2020-01-13"]
    cache.write_on_demand("history_long:MSFT:max", "history_long", [[d, 200 + i] for i, d in enumerate(other)], NOW)
    calls = len(yahoo.calls)
    dates, closes = tools.product_closes(tools.build_basket(["AAPL", "MSFT"], "basket-1"))
    assert len(yahoo.calls) == calls
    assert [d.isoformat() for d in dates] == ["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-08", "2020-01-09",
                                              "2020-01-10"]
    assert closes.shape == (6, 2) and closes[3].tolist() == [104, 203]  # le 8 janvier, dans l'ordre du panier


def test_product_rates_read_one_series_per_treasury(env, monkeypatch):
    tools, *_ = env
    calls = []
    original = tools.risk_free_rate
    monkeypatch.setattr(tools, "risk_free_rate", lambda c, m: calls.append(m) or original(c, m))
    rates = tools.product_rates("USD", list(range(12, 97, 12)))
    assert sorted(rates) == list(range(12, 97, 12)) and len(calls) == 3  # Trésor 2, 5 et 10 ans
    assert rates[12] == pytest.approx(math.log(1.03))  # cache macro vide : taux de repli
