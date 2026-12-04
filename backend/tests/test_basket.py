"""Panier de sous-jacents (spec basket-analytics) : calculs purs."""
import math
import random
from datetime import date, timedelta

import pytest

from app.basket import (
    BasketParams, StockInputs, analyze, basket_volatility, correlation_matrix, correlation_method,
    filter_candidates, fundamental_tests, log_returns, max_drawdown, position, select_basket, verdict, volatilities,
)
from app.models import PricePoint, ScreenerStock

START = date(2021, 1, 4)  # un lundi


def weekdays(n: int, start: date = START) -> list[date]:
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def series(returns: list[float], start_price: float = 100.0, start: date = START) -> list[PricePoint]:
    """Clôtures dont les rendements logarithmiques quotidiens sont `returns`."""
    days = weekdays(len(returns) + 1, start)
    closes = [start_price]
    for r in returns:
        closes.append(closes[-1] * math.exp(r))
    return [PricePoint(date=d, close=c) for d, c in zip(days, closes)]


def noise(n: int, seed: int, sd: float = 0.01) -> list[float]:
    rng = random.Random(seed)
    return [rng.gauss(0, sd) for _ in range(n)]


BASE = noise(400, 1)
SERIES = {
    "A": series(BASE),
    "SAME": series([2 * r for r in BASE]),  # corrélation 1
    "OPP": series([-r for r in BASE]),  # corrélation −1
    "IND": series(noise(400, 2)),  # indépendante
}


def test_volatility_windows_and_short_history():
    vols = volatilities(series(noise(130, 3, 0.02)))
    assert vols[30] is not None and vols[90] is not None and vols[252] is None
    # Écart-type quotidien de 2 % → environ 32 % annualisé.
    assert 20 < vols[90] < 45


def test_known_correlations_diagonal_and_symmetry():
    corr = correlation_matrix(SERIES, ["A", "SAME", "OPP", "IND"], "daily")
    m = corr.matrix
    assert all(m[i][i] == 1.0 for i in range(4))
    assert all(m[i][j] == m[j][i] for i in range(4) for j in range(4))
    assert m[0][1] == pytest.approx(1.0) and m[0][2] == pytest.approx(-1.0)
    assert abs(m[0][3]) < 0.2
    assert corr.method == "daily" and corr.window == "1 an" and corr.observations == 252


def test_correlation_null_under_60_common_returns():
    short = series(noise(45, 4))  # 45 rendements
    corr = correlation_matrix({"A": SERIES["A"], "S": short}, ["A", "S"], "daily")
    assert corr.matrix[0][1] is None and corr.observations is None


def test_alignment_on_common_dates():
    # Une valeur qui ne cote qu'un jour sur deux : les rendements ne sont comparés qu'aux dates communes.
    sparse = [p for i, p in enumerate(SERIES["SAME"]) if i % 2 == 0]
    corr = correlation_matrix({"A": SERIES["A"], "SP": sparse}, ["A", "SP"], "daily")
    assert corr.observations is not None and corr.observations < 252


def test_basket_volatility_not_above_mean():
    corr = correlation_matrix(SERIES, ["A", "IND", "OPP"], "daily")
    vols = [volatilities(SERIES[t])[252] for t in ("A", "IND", "OPP")]
    vol = basket_volatility(vols, corr.matrix)
    assert vol is not None and vol <= sum(vols) / 3
    # Deux valeurs parfaitement corrélées de même volatilité : celle du panier est la même.
    assert basket_volatility([20.0, 20.0], [[1.0, 1.0], [1.0, 1.0]]) == pytest.approx(20.0)
    assert basket_volatility([20.0, None], [[1.0, 0.5], [0.5, 1.0]]) is None
    assert basket_volatility([20.0, 30.0], [[1.0, None], [None, 1.0]]) is None


@pytest.mark.parametrize("markets, method", [
    (["europe", "europe"], "daily"),
    (["europe", "us"], "daily"),
    (["asia", "asia"], "daily"),
    (["asia", "us"], "weekly"),
    (["europe", "asia", "europe"], "weekly"),
])
def test_correlation_method(markets, method):
    assert correlation_method(markets) == method


def test_weekly_returns_use_last_close_of_iso_week():
    points = series([0.01] * 9)  # 10 séances : deux semaines
    weekly = log_returns(points, "weekly")
    assert len(weekly) == 1
    [r] = weekly.values()
    assert r == pytest.approx(0.05)  # vendredi 1 → vendredi 2 : 5 séances de 1 %


def test_weekly_matrix_window():
    corr = correlation_matrix(SERIES, ["A", "SAME"], "weekly")
    assert corr.window == "2 ans" and corr.matrix[0][1] == pytest.approx(1.0)
    assert corr.observations == 80  # 401 clôtures sur 81 semaines ISO : 80 rendements (moins de 104)


# --- Position technique (1.2) ------------------------------------------------------

def closes_series(closes: list[float], start: date = START) -> list[PricePoint]:
    return [PricePoint(date=d, close=c) for d, c in zip(weekdays(len(closes), start), closes)]


@pytest.mark.parametrize("last, flags", [
    (98.0, ["near_high"]),  # −2 %
    (95.0, ["near_high"]),  # −5 % : borne incluse
    (94.9, []),
    (70.1, []),
    (70.0, ["deep_drop"]),  # −30 % : borne incluse
    (50.0, ["deep_drop"]),
])
def test_all_time_high_flags(last, flags):
    pos = position(closes_series([80.0, 100.0, 90.0, last]))
    assert pos.all_time_high == 100.0 and pos.all_time_high_date == weekdays(2)[1]
    assert pos.from_all_time_high == pytest.approx((last / 100 - 1) * 100)
    assert pos.flags == flags


def test_drawdowns_on_shorter_history():
    three_years = closes_series([100.0] * 300 + [50.0] + [100.0] * 455)  # ~3 ans, chute de 50 % il y a 455 séances
    pos = position(three_years)
    assert pos.max_drawdown_5y == pytest.approx(-50.0)  # sur tout l'historique disponible
    assert pos.max_drawdown_1y == pytest.approx(0.0)  # la chute a plus d'un an
    assert pos.history_start == START


def test_range_52_weeks():
    pos = position(closes_series([200.0] + [100.0] * 260 + [150.0, 120.0]))
    # Fenêtre des 252 dernières séances : plus bas 100, plus haut 150 → 120 est à 40 %.
    assert pos.range52w == pytest.approx(40.0)
    assert pos.all_time_high == 200.0 and pos.from_all_time_high == pytest.approx(-40.0)


def test_position_edge_cases():
    assert position([]).all_time_high is None
    assert max_drawdown([100.0, 110.0, 120.0]) == 0.0
    assert position(closes_series([100.0] * 10)).range52w is None  # range plat


# --- Verdict et agrégats (1.3) ------------------------------------------------------

GOOD = {"revenue_growth": 5.0, "earnings_growth": 8.0, "operating_margin": 20.0, "return_on_equity": 15.0,
        "free_cashflow": 1e9, "debt_to_equity": 0.8}


def with_values(**changes):
    return fundamental_tests(GOOD | changes)


@pytest.mark.parametrize("values, expected", [
    (GOOD | {"debt_to_equity": 2.0}, "solid"),  # 5 sur 6
    ({**GOOD, "revenue_growth": None, "earnings_growth": None}, "solid"),  # 4 sur 4
    ({**GOOD, "revenue_growth": None, "earnings_growth": None, "operating_margin": 5.0}, "mixed"),  # 3 sur 4
    (GOOD | {"revenue_growth": -1.0, "earnings_growth": -2.0, "operating_margin": 5.0, "return_on_equity": 3.0},
     "fragile"),  # 2 sur 6
    ({"revenue_growth": 5.0, "earnings_growth": 8.0, "operating_margin": 20.0}, "unknown"),  # 3 tests connus
])
def test_verdict(values, expected):
    assert verdict(fundamental_tests(values)) == expected


def test_failed_test_is_shown():
    tests = with_values(debt_to_equity=2.0)
    assert [t.id for t in tests if t.status == "fail"] == ["debtToEquity"]
    assert tests[-1].label == "Dette / fonds propres < 150 %"


def stock(ticker, market="europe", currency="EUR", **fields):
    defaults = dict(revenue_growth=5.0, earnings_growth=8.0, operating_margin=20.0, return_on_equity=15.0,
                    debt_to_equity=0.8, dividend_yield=2.0, market_cap_eur=100e9, vol30=20.0, sector="Technology")
    return ScreenerStock(ticker=ticker, name=ticker, market=market, indices=[], currency=currency,
                         **(defaults | fields))


def test_aggregates():
    inputs = [
        StockInputs(stock=stock("A"), free_cashflow=1e9, next_earnings_date=date(2026, 12, 20), history=SERIES["A"]),
        StockInputs(stock=stock("B", currency="GBp", dividend_yield=0.0), free_cashflow=1e9,
                    next_earnings_date=date(2026, 12, 10), history=SERIES["IND"]),
        StockInputs(stock=stock("C", revenue_growth=-1.0, earnings_growth=-1.0, operating_margin=2.0),
                    free_cashflow=-1e9, next_earnings_date=date(2026, 11, 1), history=SERIES["OPP"]),
    ]
    out = analyze(inputs, today=date(2026, 12, 3))
    agg = out.aggregates
    assert [r.ticker for r in out.rows] == ["A", "B", "C"] and out.correlation.tickers == ["A", "B", "C"]
    assert agg.count == 3 and agg.currencies == ["EUR", "GBp"] and agg.multi_currency is True
    assert agg.mean_dividend_yield == pytest.approx(4 / 3)  # le 0 % compte dans la moyenne
    assert agg.next_earnings.ticker == "B"  # publication passée de C ignorée
    assert (agg.solid_count, agg.fragile_count) == (2, 1)
    assert (agg.least_correlated.a, agg.least_correlated.b) == ("A", "C")
    assert agg.least_correlated.correlation == pytest.approx(-1.0)
    assert agg.basket_vol252 <= agg.mean_vol252


# --- Sélection par critères (1.4) ---------------------------------------------------

CANDIDATES = [stock(t, market_cap_eur=cap) for t, cap in
              [("BIG", 500e9), ("TWIN", 400e9), ("ANTI", 300e9), ("FREE", 200e9), ("SMALL", 100e9)]]
CORR = {frozenset(("BIG", "TWIN")): 0.9, frozenset(("BIG", "ANTI")): -0.5, frozenset(("BIG", "FREE")): 0.1,
        frozenset(("BIG", "SMALL")): 0.3, frozenset(("TWIN", "ANTI")): -0.4, frozenset(("TWIN", "FREE")): 0.2,
        frozenset(("TWIN", "SMALL")): 0.3, frozenset(("ANTI", "FREE")): 0.0, frozenset(("ANTI", "SMALL")): 0.3,
        frozenset(("FREE", "SMALL")): 0.3}


def corr(a, b):
    return CORR.get(frozenset((a, b)))


def test_selection_is_reproducible():
    first = select_basket(CANDIDATES, [], 3, "low", corr)
    assert first == select_basket(list(reversed(CANDIDATES)), [], 3, "low", corr)
    assert first == ["BIG", "ANTI", "FREE"]  # ANTI : −0,5 ; puis FREE : moyenne (0,1 + 0,0) / 2


def test_selection_high_and_any():
    assert select_basket(CANDIDATES, [], 3, "high", corr) == ["BIG", "TWIN", "SMALL"]
    assert select_basket(CANDIDATES, [], 3, "any", corr) == ["BIG", "TWIN", "ANTI"]


def test_selection_imposed_value():
    assert select_basket(CANDIDATES, ["FREE"], 2, "low", corr) == ["FREE", "ANTI"]


def test_unknown_correlation_comes_last_and_ties_break_on_cap():
    def unknown(a, b):
        return None if "SMALL" in (a, b) else 0.0
    assert select_basket(CANDIDATES, [], 5, "low", unknown) == ["BIG", "TWIN", "ANTI", "FREE", "SMALL"]


def test_not_enough_or_no_candidates():
    assert select_basket(CANDIDATES[:2], [], 4, "low", corr) == ["BIG", "TWIN"]
    assert select_basket([], [], 4, "low", corr) == []


def test_filter_candidates():
    rows = [
        stock("EU1", market_cap_eur=300e9, vol30=25.0),
        stock("EU2", market_cap_eur=200e9, vol30=35.0),  # trop volatile
        stock("EU3", market_cap_eur=100e9, vol30=None),  # volatilité inconnue
        stock("US1", market="us", market_cap_eur=900e9, vol30=20.0),  # hors marché
        stock("EU4", market_cap_eur=50e9, vol30=22.0),  # exclue
        stock("EU5", market_cap_eur=40e9, vol30=21.0),  # fondamentaux mixtes
        stock("EU6", market_cap_eur=30e9, vol30=21.0),  # imposée : pas candidate
    ]
    params = BasketParams(markets=["europe"], vol30_max=30.0, solid_fundamentals=True, exclude=["EU4"], include=["EU6"])
    verdicts = {"EU1": "solid", "EU2": "solid", "EU3": "solid", "US1": "solid", "EU4": "solid", "EU5": "mixed",
                "EU6": "solid"}
    assert [s.ticker for s in filter_candidates(rows, params, verdicts)] == ["EU1"]


def test_filter_keeps_top_15_by_cap():
    rows = [stock(f"S{i:02d}", market_cap_eur=float(i)) for i in range(20)]
    kept = filter_candidates(rows, BasketParams(), {})
    assert len(kept) == 15 and kept[0].ticker == "S19" and kept[-1].ticker == "S05"
