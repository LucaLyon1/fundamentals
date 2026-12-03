import math
from datetime import date, timedelta

import pytest

from app.models import PricePoint
from app.technicals import ema, levels, pivots, rsi, sma, snapshot


def series(closes: list[float]) -> list[PricePoint]:
    start = date(2024, 1, 1)
    return [PricePoint(date=start + timedelta(days=i), close=c) for i, c in enumerate(closes)]


def test_sma_and_ema_windows():
    assert sma([1, 2, 3, 4], 2) == [None, 1.5, 2.5, 3.5]
    out = ema([2.0] * 5, 3)
    assert out[:2] == [None, None] and out[2:] == [2.0, 2.0, 2.0]


def test_rsi_bounds():
    assert rsi([float(i) for i in range(30)]) == 100.0
    assert rsi([float(30 - i) for i in range(30)]) == pytest.approx(0.0)
    assert rsi([1.0] * 10) is None  # moins de 15 clôtures


def test_rsi_wilder_reference():
    # Alternance +1 / −1 : gains et pertes moyens presque égaux, RSI proche de 50. Le lissage de Wilder pèse la
    # dernière variation : la série finit sur une hausse, le RSI est un peu au-dessus de 50 ; sur une baisse, en dessous.
    up_last = [10 + (i % 2) for i in range(40)]
    down_last = [10 + (i % 2) for i in range(41)]
    assert 50 < rsi(up_last) < 55
    assert 45 < rsi(down_last) < 50


def test_macd_constant_series_is_zero():
    snap = snapshot("X", series([50.0] * 60))
    assert snap.macd == pytest.approx(0.0)
    assert snap.macd_signal == pytest.approx(0.0)
    assert snap.macd_cross is None


def test_short_history_nulls_long_indicators():
    snap = snapshot("X", series([100 + math.sin(i / 5) for i in range(150)]))
    assert snap.sessions == 150
    assert snap.sma200 is None and snap.vs_sma200 is None and snap.cross50_200 is None
    assert snap.sma50 is not None and snap.rsi14 is not None and snap.macd is not None
    assert snap.trend == "neutral"


def test_uptrend_and_golden_cross():
    closes = [100 - i * 0.2 for i in range(150)] + [70 + i * 0.5 for i in range(200)]
    snap = snapshot("X", series(closes))
    assert snap.trend == "up"
    assert snap.cross50_200 == "golden"
    assert snap.vs_sma50 > 0


def test_downtrend():
    closes = [100 + i * 0.2 for i in range(150)] + [130 - i * 0.3 for i in range(200)]
    assert snapshot("X", series(closes)).trend == "down"


def test_flat_market_is_neutral():
    closes = [100 + (i % 7) * 0.1 for i in range(300)]
    assert snapshot("X", series(closes)).trend == "neutral"


def test_pivots_and_levels():
    wave = [100 + 10 * math.sin(i / 6) for i in range(200)]
    found = pivots(wave)
    assert found and all(min(wave) - 1 <= p <= max(wave) + 1 for p in found)
    supports, resistances = levels(wave, wave[-1])
    assert len(supports) <= 2 and len(resistances) <= 2
    assert supports == sorted(supports, reverse=True) and all(s < wave[-1] for s in supports)
    assert resistances == sorted(resistances) and all(r > wave[-1] for r in resistances)


def test_no_resistance_at_window_high():
    closes = [100 + 10 * math.sin(i / 6) for i in range(150)] + [120 + i for i in range(10)]
    snap = snapshot("X", series(closes))
    assert snap.resistances == []
    assert snap.from_window_high == pytest.approx(0.0)
    assert snap.range52w == pytest.approx(100.0)


def test_empty_series():
    snap = snapshot("X", [])
    assert snap.sessions == 0 and snap.last_close is None
