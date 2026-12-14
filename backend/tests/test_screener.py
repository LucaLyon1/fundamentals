"""Screener : fusion des deux couches, évaluation des critères, tri (fonctions pures)."""
from datetime import datetime, timezone
from typing import get_args

import pytest

from app.markets import Constituent, Universe
from app.models import (
    ListCriterion, MetricId, RangeCriterion, ScreenerStock, StockDetails, StockDetailsRecord, StockSnapshot,
    TargetRange, UniverseQuote,
)
from app.screener import CATALOG, evaluate, screen, screener_rows, sort_rows

AS_OF = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
DEEP_AS_OF = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)


def universe() -> Universe:
    us = {"AAPL": Constituent("AAPL", "Apple", ("sp100", "nasdaq100")), "JPM": Constituent("JPM", "JPMorgan", ("sp100",))}
    eu = {"SAP.DE": Constituent("SAP.DE", "SAP", ("eurostoxx50",))}
    asia = {"7203.T": Constituent("7203.T", "Toyota", ("nikkei225",))}
    return Universe(index_members={"sp100": ["AAPL", "JPM"], "nasdaq100": ["AAPL"], "eurostoxx50": ["SAP.DE"],
                                   "ftse100": [], "nikkei225": ["7203.T"]},
                    market_members={"us": us, "europe": eu, "asia": asia})


def quote(ticker, market, **fields):
    return UniverseQuote(ticker=ticker, name=f"{ticker} (Yahoo)", market=market, indices=[], data_status="ok",
                         as_of=AS_OF, **fields)


def row(ticker="X", market="us", **fields):
    return ScreenerStock(ticker=ticker, name=fields.pop("name", ticker), market=market,
                         indices=fields.pop("indices", ["sp100"]), **fields)


def rng(metric, lo=None, hi=None):
    return RangeCriterion(kind="range", metric=metric, min=lo, max=hi)


def lst(field, *values):
    return ListCriterion(kind="list", field=field, values=list(values))


# --- Catalogue ---------------------------------------------------------------------

def test_catalog_is_frozen():
    assert list(CATALOG) == [
        "marketCapEur", "dayChangePct", "pe", "forwardPe", "priceToBook", "dividendYield", "recommendationScore",
        "vol10", "vol30", "vol50", "vol252", "perf1m", "perf3m", "fromHigh52w", "fromLow52w", "fromMa200",
        "peg", "upsidePct", "analystCount", "revenueGrowth", "earningsGrowth", "grossMargin", "operatingMargin",
        "profitMargin", "returnOnEquity", "debtToEquity", "beta",
    ]
    assert set(get_args(MetricId)) == set(CATALOG)
    assert sum(layer == "deep" for layer in CATALOG.values()) == 11


# --- Fusion des deux couches -----------------------------------------------------------

def merged():
    quotes = {"AAPL": quote("AAPL", "us", pe=30.0, dividend_yield=0.4, recommendation_score=2.0,
                            recommendation_label="buy", perf3m=12.5, market_cap_eur=4.0e12, currency="USD")}
    snapshots = {"AAPL": StockSnapshot(ticker="AAPL", name="Apple Inc.", indices=["sp100"], sector="Technology",
                                       currency="USD", pe=99.0, dividend_yield=9.9, recommendation_score=4.9,
                                       peg=2.5, upside_pct=8.0, analyst_count=40, data_status="ok", as_of=DEEP_AS_OF)}
    details = {"AAPL": StockDetailsRecord(history=[], details=StockDetails(return_on_equity=150.0, beta=1.2),
                                          consensus_trend=[], target_range=TargetRange())}
    return {r.ticker: r for r in screener_rows(universe(), quotes, snapshots, details)}


def test_light_metric_comes_from_the_light_layer():
    assert merged()["AAPL"].perf3m == 12.5
    assert evaluate(merged()["AAPL"], rng("perf3m", 10)) is True


def test_deep_metric_comes_from_the_last_deep_record():
    aapl = merged()["AAPL"]
    assert (aapl.return_on_equity, aapl.beta, aapl.peg, aapl.upside_pct, aapl.analyst_count) == (150.0, 1.2, 2.5, 8.0, 40)
    assert aapl.sector == "Technology"
    assert aapl.deep_as_of == DEEP_AS_OF  # quel que soit son âge


def test_shared_metrics_come_from_the_light_layer():
    aapl = merged()["AAPL"]
    assert (aapl.pe, aapl.dividend_yield, aapl.recommendation_score, aapl.recommendation_label) == (30.0, 0.4, 2.0, "buy")


def test_stock_without_deep_record():
    quotes = {"SAP.DE": quote("SAP.DE", "europe", pe=27.0, market_cap_eur=2.2e11)}
    sap = {r.ticker: r for r in screener_rows(universe(), quotes, {}, {})}["SAP.DE"]
    assert (sap.pe, sap.market_cap_eur) == (27.0, 2.2e11)
    assert sap.deep_as_of is None and sap.sector is None
    assert all(getattr(sap, f) is None for f in ("peg", "upside_pct", "return_on_equity", "beta"))


def test_rows_cover_the_whole_universe_in_ticker_order():
    rows = screener_rows(universe(), {}, {}, {})
    assert [r.ticker for r in rows] == ["7203.T", "AAPL", "JPM", "SAP.DE"]
    assert [r.market for r in rows] == ["asia", "us", "us", "europe"]
    assert rows[1].indices == ["sp100", "nasdaq100"]
    assert rows[1].name == "Apple"  # identité seule, depuis l'univers


# --- Critères -----------------------------------------------------------------------------

def test_two_markets():
    rows = screener_rows(universe(), {}, {}, {})
    kept, _ = screen(rows, "all", [lst("market", "europe", "asia")])
    assert [r.ticker for r in kept] == ["7203.T", "SAP.DE"]


def test_stock_of_two_indices():
    rows = screener_rows(universe(), {}, {}, {})
    kept, _ = screen(rows, "all", [lst("index", "nasdaq100")])
    assert [r.ticker for r in kept] == ["AAPL"]


def test_pe_range_bounds_included():
    c = rng("pe", 0, 15)
    assert evaluate(row(pe=15.0), c) is True
    assert evaluate(row(pe=0.0), c) is True
    assert evaluate(row(pe=15.1), c) is False
    assert evaluate(row(pe=-3.0), c) is False


def test_volatilite_un_an_au_moins_30():
    # Scénario « Critère sur la volatilité 1 an » ; la valeur vient de la couche légère.
    rows = screener_rows(universe(), {"AAPL": quote("AAPL", "us", vol252=30.0)}, {}, {})
    aapl = next(r for r in rows if r.ticker == "AAPL")
    assert aapl.vol252 == 30.0
    assert evaluate(aapl, rng("vol252", 30)) is True
    assert evaluate(row(vol252=29.9), rng("vol252", 30)) is False
    assert evaluate(row(), rng("vol252", 30)) is None


def test_single_bound():
    assert evaluate(row(return_on_equity=15.0), rng("returnOnEquity", 15)) is True
    assert evaluate(row(debt_to_equity=2.0), rng("debtToEquity", hi=1.5)) is False


def test_sector_and_consensus_lists():
    assert evaluate(row(sector="Energy"), lst("sector", "Energy", "Utilities")) is True
    assert evaluate(row(sector="Technology"), lst("sector", "Energy")) is False
    assert evaluate(row(), lst("sector", "Energy")) is None
    assert evaluate(row(recommendation_label="strong_buy"), lst("consensus", "buy", "strong_buy")) is True
    assert evaluate(row(), lst("consensus", "buy")) is None


ROWS = [
    row("A", pe=10.0, dividend_yield=5.0),  # les deux
    row("B", pe=10.0, dividend_yield=1.0),  # PER seul
    row("C", pe=30.0, dividend_yield=6.0),  # DIV% seul
    row("D", pe=30.0, dividend_yield=1.0),  # aucun
    row("E", dividend_yield=5.0),  # PER inconnu
]
PE_DIV = [rng("pe", hi=15), rng("dividendYield", 4)]


def test_all_conditions():
    kept, missing = screen(ROWS, "all", PE_DIV)
    assert [r.ticker for r in kept] == ["A"]
    assert missing == 1  # E : PER inconnu


def test_at_least_one_condition():
    kept, missing = screen(ROWS, "any", PE_DIV)
    assert [r.ticker for r in kept] == ["A", "B", "C", "E"]  # E remplit le critère de rendement
    assert missing == 0


def test_no_criteria_keeps_everything():
    assert screen(ROWS, "all", []) == (ROWS, 0)


def test_unknown_roe_is_counted():
    rows = [row(f"K{i}", return_on_equity=20.0) for i in range(5)] + [row(f"U{i}") for i in range(40)]
    kept, missing = screen(rows, "all", [rng("returnOnEquity", 15)])
    assert len(kept) == 5 and missing == 40


# --- Tri ------------------------------------------------------------------------------------

def test_sort_missing_values_last():
    rows = [row("A", market_cap_eur=1e9), row("B"), row("C", market_cap_eur=3e9), row("D", market_cap_eur=2e9)]
    assert [r.ticker for r in sort_rows(rows, "marketCapEur", "desc")] == ["C", "D", "A", "B"]
    assert [r.ticker for r in sort_rows(rows, "marketCapEur", "asc")] == ["A", "D", "C", "B"]


@pytest.mark.parametrize("key", ["perf1m", "fromHigh52w", "returnOnEquity", "name"])
def test_sort_on_any_catalog_key(key):
    rows = [row("A", name="b", perf1m=1.0, from_high52w=-1.0, return_on_equity=1.0),
            row("B", name="a", perf1m=2.0, from_high52w=-2.0, return_on_equity=2.0)]
    assert len(sort_rows(rows, key, "asc")) == 2
