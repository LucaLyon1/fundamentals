import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from app.markets import Constituent
from app.models import FxOut
from app.snapshot import build_snapshot, identity_snapshot, price_to_cf
from app.source_yahoo import normalize

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 27, 10, 56, tzinfo=timezone.utc)


def quote(name, **info_overrides):
    p = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    p["info"].update(info_overrides)
    return normalize(p, NOW)


def test_full_snapshot():
    c = Constituent("AAPL", "Apple Inc.", ("sp100", "nasdaq100"))
    s = build_snapshot(c, quote("AAPL.json"), NOW)
    assert s.data_status == "ok" and s.as_of == NOW
    assert s.indices == ["sp100", "nasdaq100"]
    assert s.recommendation_label == "buy"  # 2.18
    assert s.recommendation_breakdown.strong_buy == 6
    assert s.upside == pytest.approx(345.6313 - s.last_close)
    assert s.upside_pct == pytest.approx((345.6313 / s.last_close - 1) * 100)
    assert all(v is not None and v > 0 for v in (s.vol10, s.vol20, s.vol30, s.vol50))
    q = quote("AAPL.json")
    assert s.day_change == pytest.approx(q.closes[-1] - q.closes[-2])
    assert s.day_change_pct == pytest.approx((q.closes[-1] / q.closes[-2] - 1) * 100)


def test_no_dividend_scenario():
    s = build_snapshot(Constituent("AMZN", "Amazon", ("sp100",)), quote("AMZN.json"), NOW)
    assert s.dividend_yield == 0
    assert s.ex_dividend_date is None
    assert s.pe is not None


def test_never_fetched_scenario():
    s = identity_snapshot(Constituent("XYZ", "Xyz Corp", ("sp100",)))
    assert s.data_status == "unavailable"
    assert s.name == "Xyz Corp"
    assert s.dividend_yield is None and s.as_of is None and s.last_close is None


def test_missing_peg_scenario():
    s = build_snapshot(Constituent("AAPL", "Apple", ("sp100",)), quote("AAPL.json", trailingPegRatio=None, pegRatio=None), NOW)
    assert s.peg is None
    assert s.pe is not None and s.target_price is not None


def test_earnings_range_scenario():
    p = json.loads((FIXTURES / "AAPL.json").read_text(encoding="utf-8"))
    p["calendar"]["Earnings Date"] = ["2027-01-28", "2027-01-30"]
    s = build_snapshot(Constituent("AAPL", "Apple", ("sp100",)), normalize(p, NOW), NOW)
    assert s.next_earnings_date == date(2027, 1, 28)


def test_name_falls_back_to_universe():
    q = quote("AAPL.json", longName=None, shortName=None)
    assert build_snapshot(Constituent("AAPL", "Apple (CSV)", ("sp100",)), q, NOW).name == "Apple (CSV)"


def test_snapshot_carries_financial_currency():
    s = build_snapshot(Constituent("HSBA.L", "HSBC", ("ftse100",)), quote("HSBA_L.json"), NOW)
    js = s.model_dump(mode="json", by_alias=True)
    assert js["currency"] == "GBp" and js["financialCurrency"] == "USD"


# --- Multiples EV/EBITDA et P/CF ------------------------------------------------------

FX = FxOut(date=date(2026, 11, 26), rates={"USD": 1.25, "GBP": 0.80})


def test_multiples_in_snapshot():
    s = build_snapshot(Constituent("AAPL", "Apple", ("sp100",)),
                       quote("AAPL.json", enterpriseToEbitda=27.4, operatingCashflow=129e9), NOW)
    assert s.ev_to_ebitda == 27.4
    # Flux opérationnel, pas le `freeCashflow` de Yahoo (même devise : pas de taux de change).
    assert s.price_to_cf == pytest.approx(5167353167872 / 129e9)


def test_multiples_absent_from_yahoo():
    s = build_snapshot(Constituent("AAPL", "Apple", ("sp100",)), quote("AAPL.json"), NOW)
    assert s.ev_to_ebitda is None and s.price_to_cf is None


def test_price_to_cf_same_currency():
    assert price_to_cf(1000, "USD", 50, "USD", None) == 20
    assert price_to_cf(1000, "GBp", 50, "GBP", None) == 20  # capitalisation en livres pour une cotation en pence
    assert price_to_cf(1000, "USD", -50, "USD", None) == -20  # flux négatif : multiple négatif, coloré comme le PER


def test_price_to_cf_converts_through_euros():
    # 800 GBP = 1 000 €, 125 USD = 100 € : 10.
    assert price_to_cf(800, "GBp", 125, "USD", FX) == pytest.approx(10)
    assert price_to_cf(800, "GBp", 125, "USD", None) is None
    assert price_to_cf(800, "GBp", 125, "CNY", FX) is None  # taux inconnu


def test_price_to_cf_missing_data():
    assert price_to_cf(None, "USD", 50, "USD", FX) is None
    assert price_to_cf(1000, "USD", None, "USD", FX) is None
    assert price_to_cf(1000, "USD", 0, "USD", FX) is None
    assert price_to_cf(1000, None, 50, "USD", FX) is None
