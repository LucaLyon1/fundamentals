import math

import pytest

from app.metrics import consensus_label, day_change, realized_vol, upside


@pytest.mark.parametrize("score, label", [
    (1.3, "strong_buy"),
    (1.4999, "strong_buy"),
    (1.5, "buy"),
    (2.5, "hold"),
    (3.5, "sell"),
    (4.5, "strong_sell"),
    (5.0, "strong_sell"),
    (None, None),
])
def test_consensus_label(score, label):
    assert consensus_label(score) == label


def test_upside_positive():
    assert upside(120, 100) == (20, 20.0)


@pytest.mark.parametrize("target, close", [(None, 100), (120, None), (None, None)])
def test_upside_missing_price(target, close):
    assert upside(target, close) == (None, None)


def test_vol_constant_returns_is_zero():
    closes = [100 * 1.01 ** i for i in range(60)]
    assert realized_vol(closes, 10) == pytest.approx(0, abs=1e-9)


def test_vol_known_series():
    # Alternance +1 % / −1 % en log : rendements r = ±0.01
    closes = [100.0]
    for i in range(10):
        closes.append(closes[-1] * math.exp(0.01 if i % 2 == 0 else -0.01))
    # 10 rendements, moyenne 0, écart-type échantillon = sqrt(10 * 0.0001 / 9)
    expected = math.sqrt(10 * 0.0001 / 9) * math.sqrt(252) * 100
    assert realized_vol(closes, 10) == pytest.approx(expected)
    assert expected == pytest.approx(16.73, abs=0.01)


def test_vol_uses_last_n_returns_only():
    calm = [100.0] * 40
    volatile = [100.0, 110.0, 100.0, 110.0, 100.0, 110.0, 100.0, 110.0, 100.0, 110.0, 100.0]
    closes = calm + volatile
    assert realized_vol(closes, 10) > 100
    assert realized_vol([100.0] * 51, 50) == 0


def test_vol_short_history():
    closes = [100 + i for i in range(25)]
    assert realized_vol(closes, 10) is not None
    assert realized_vol(closes, 20) is not None
    assert realized_vol(closes, 30) is None
    assert realized_vol(closes, 50) is None


def test_day_change_rise_scenario():
    change, pct = day_change([98.0, 100.0, 101.84])
    assert change == pytest.approx(1.84)
    assert pct == pytest.approx(1.84)


def test_day_change_single_session_scenario():
    assert day_change([100.0]) == (None, None)
