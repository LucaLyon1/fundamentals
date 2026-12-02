import pytest

from app.models import StockSnapshot
from app.summary import index_summary


def stock(status="ok", **fields):
    return StockSnapshot(ticker="T", name="T", indices=["sp100"], data_status=status, **fields)


def test_harmonic_pe_scenario():
    s = index_summary([stock(pe=10), stock(pe=20), stock(pe=40), stock(pe=None)])
    assert s.pe.value == pytest.approx(3 / (1 / 10 + 1 / 20 + 1 / 40))
    assert s.pe.count == 3


def test_negative_or_zero_pe_excluded_scenario():
    s = index_summary([stock(pe=-5), stock(pe=0), stock(pe=20)])
    assert s.pe.value == pytest.approx(20) and s.pe.count == 1


def test_no_dividend_counts_as_zero_scenario():
    s = index_summary([stock(dividend_yield=0), stock(dividend_yield=2), stock(dividend_yield=4),
                       stock(dividend_yield=None)])
    assert s.dividend_yield.value == pytest.approx(2.0) and s.dividend_yield.count == 3


def test_average_consensus_label_scenario():
    s = index_summary([stock(recommendation_score=1.9), stock(recommendation_score=2.3)])
    assert s.recommendation_score.value == pytest.approx(2.1)
    assert s.recommendation_label == "buy"


def test_buy_count_scenario():
    s = index_summary([stock(recommendation_label="strong_buy"), stock(recommendation_label="buy"),
                       stock(recommendation_label="hold"), stock(recommendation_label="sell"), stock()])
    assert s.buy_count.value == 2 and s.buy_count.count == 4


def test_vol30_and_upside_means():
    s = index_summary([stock(vol30=20, upside_pct=10), stock(vol30=30, upside_pct=-4), stock(status="stale", vol30=40)])
    assert s.vol30.value == pytest.approx(30) and s.vol30.count == 3
    assert s.upside_pct.value == pytest.approx(3) and s.upside_pct.count == 2


def test_cold_start_scenario():
    s = index_summary([stock(status="unavailable"), stock(status="unavailable")])
    for mean in (s.pe, s.dividend_yield, s.recommendation_score, s.vol30, s.upside_pct):
        assert mean.value is None and mean.count == 0
    assert s.recommendation_label is None
    assert s.buy_count.value is None and s.buy_count.count == 0


def test_unavailable_rows_are_ignored():
    s = index_summary([stock(status="unavailable", pe=10), stock(pe=20)])
    assert s.pe.count == 1
