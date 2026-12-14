"""Couche légère de l'univers : calculs purs, sur les fixtures enregistrées le 2026-12-01 vers 08:51 UTC."""
import json
import math
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.markets import Constituent, load_universe
from app.models import FxOut
from app.source_yahoo import parse_spark
from app.universe import fx_from_quotes, light_quote, members, parse_rating, to_eur

FIXTURES = Path(__file__).parent / "fixtures"
RECORDED = datetime(2026, 12, 1, 8, 51, tzinfo=timezone.utc)
FX = FxOut(date=date(2026, 12, 1), rates={"USD": 1.10, "GBP": 0.85, "JPY": 175.0})


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


QUOTES = {q["symbol"]: q for q in load("universe_quote.json")["quoteResponse"]["result"]}
CLOSES = parse_spark(load("universe_spark.json"))


def constituent(ticker):
    return Constituent(ticker, f"{ticker} Corp", ("idx",))


def fixture_quote(ticker, market="us"):
    return light_quote(market, constituent(ticker), QUOTES[ticker], CLOSES[ticker], fx_from_quotes(QUOTES, RECORDED.date()), RECORDED)


def synthetic(closes, quote=None, now=RECORDED, fx=FX):
    """Valeur new-yorkaise fictive : une clôture par jour ouvré, la dernière la veille de `now`."""
    days, d = [], now.date() - timedelta(days=1)
    while len(days) < len(closes):
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    rows = [[day.isoformat(), c] for day, c in zip(reversed(days), closes)]
    q = {"exchangeTimezoneName": "America/New_York", "currency": "USD", **(quote or {})}
    return light_quote("us", constituent("XXX"), q, rows, fx, now)


# --- Univers ----------------------------------------------------------------------

def test_universe_size_and_shared_ticker():
    found = members(load_universe())
    assert len(found) == 542
    by_market = {m: sum(1 for market, _ in found if market == m) for m in ("us", "europe", "asia")}
    assert by_market == {"us": 167, "europe": 150, "asia": 225}
    aapl = [(m, c) for m, c in found if c.ticker == "AAPL"]
    assert [(m, c.indices) for m, c in aapl] == [("us", ("sp100", "nasdaq100"))]
    assert [c.ticker for _, c in found] == sorted(c.ticker for _, c in found)


# --- Consensus et dividende -------------------------------------------------------

def test_consensus():
    q = fixture_quote("MC.PA", "europe")
    assert QUOTES["MC.PA"]["averageAnalystRating"] == "2.0 - Buy"
    assert q.recommendation_score == 2.0
    assert q.recommendation_label == "buy"


@pytest.mark.parametrize("value, expected", [("2.0 - Buy", 2.0), ("1.3 - Strong Buy", 1.3), (None, None), ("n/a", None)])
def test_parse_rating(value, expected):
    assert parse_rating(value) == expected


def test_missing_rating_gives_no_consensus():
    q = synthetic([100.0] * 5)
    assert q.recommendation_score is None and q.recommendation_label is None


def test_no_dividend():
    assert synthetic([100.0] * 5).dividend_yield == 0
    assert fixture_quote("AMZN").dividend_yield == 0


def test_dividend_yield_already_in_percent():
    assert fixture_quote("AAPL").dividend_yield == pytest.approx(0.31)


def test_valuation_fields():
    q = fixture_quote("AAPL")
    assert q.pe == pytest.approx(38.901096)
    assert q.forward_pe == pytest.approx(33.482365)
    assert q.price_to_book == pytest.approx(45.896538)
    assert q.currency == "USD"
    assert q.market_cap == 5144392499200


# --- Historique ----------------------------------------------------------------------

def test_perf_one_month():
    closes = [100.0] + [105.0] * 20 + [110.0]  # 22 séances : la dernière face à celle d'il y a 21 séances
    q = synthetic(closes)
    assert q.perf1m == pytest.approx(10.0)
    assert q.perf3m is None


def test_recent_listing():
    q = synthetic([100.0 + i % 3 for i in range(40)])
    assert q.perf1m is not None and q.vol30 is not None
    assert q.perf3m is None and q.vol50 is None


def test_volatilite_un_an():
    # Scénarios « Volatilité 1 an » et « Moins d'un an d'historique » : 252 rendements, soit 253 clôtures.
    closes = [100.0 * (1.01 if i % 2 else 0.99) ** (i % 7) for i in range(300)]
    q = synthetic(closes)
    window = closes[-253:]
    returns = [math.log(b / a) for a, b in zip(window, window[1:])]
    assert q.vol252 == pytest.approx(statistics.stdev(returns) * math.sqrt(252) * 100)
    assert synthetic(closes[:200]).vol252 is None


def test_full_history_fields():
    q = fixture_quote("AAPL")
    assert q.last_close == 354.0
    assert q.last_close_date == date(2026, 11, 30)
    assert q.day_change_pct == pytest.approx((354.0 / 358.54 - 1) * 100)
    assert None not in (q.vol10, q.vol30, q.vol50, q.perf1m, q.perf3m)


def test_session_in_progress_is_dropped():
    paris = fixture_quote("MC.PA", "europe")  # séance du 1er décembre en cours à 9 h 51
    assert paris.last_close_date == date(2026, 11, 30)
    assert paris.last_close == 395.75
    tokyo = fixture_quote("7203.T", "asia")  # séance du 1er décembre terminée
    assert tokyo.last_close_date == date(2026, 12, 1)


def test_no_history():
    q = light_quote("us", constituent("XXX"), {"currency": "USD"}, [], FX, RECORDED)
    assert q.last_close is None and q.perf1m is None and q.from_ma200 is None
    assert q.data_status == "ok"


# --- Écarts aux repères ----------------------------------------------------------------

def test_below_moving_average():
    q = synthetic([95.0, 90.0], {"twoHundredDayAverage": 100.0})
    assert q.from_ma200 == pytest.approx(-10.0)


def test_distance_to_52_week_bounds():
    q = synthetic([95.0, 90.0], {"fiftyTwoWeekHigh": 120.0, "fiftyTwoWeekLow": 60.0})
    assert q.from_high52w == pytest.approx(-25.0)
    assert q.from_low52w == pytest.approx(50.0)
    assert (q.fifty_two_week_high, q.fifty_two_week_low) == (120.0, 60.0)


def test_52_week_bounds_keep_their_sign():
    q = synthetic([95.0, 125.0], {"fiftyTwoWeekHigh": 120.0, "fiftyTwoWeekLow": 130.0})
    assert q.from_high52w == 0 and q.from_low52w == 0


def test_unknown_reference_gives_null():
    q = synthetic([95.0, 90.0])
    assert q.from_high52w is None and q.from_low52w is None and q.from_ma200 is None


# --- Résultats ------------------------------------------------------------------------

def test_past_earnings_date_is_dropped():
    yesterday = int((RECORDED - timedelta(days=1)).timestamp())
    assert synthetic([100.0] * 3, {"earningsTimestampStart": yesterday}).next_earnings_date is None


def test_upcoming_earnings_date_in_exchange_timezone():
    q = fixture_quote("AAPL")
    assert q.next_earnings_date == datetime.fromtimestamp(1801170000, timezone(timedelta(hours=-5))).date()
    assert q.next_earnings_date >= RECORDED.date()


# --- Euros -----------------------------------------------------------------------------

def test_us_stock_in_euros():
    q = synthetic([100.0], {"marketCap": 1_100e9})
    assert q.market_cap_eur == pytest.approx(1_000e9)


def test_london_stock_in_euros():
    q = synthetic([100.0], {"marketCap": 170e9, "currency": "GBp"})
    assert q.market_cap_eur == pytest.approx(200e9)


def test_euro_stock_unchanged_and_unknown_rate():
    assert to_eur(5e9, "EUR", FX) == 5e9
    assert to_eur(5e9, "CHF", FX) is None
    assert to_eur(None, "USD", FX) is None


def test_fx_from_fixture():
    fx = fx_from_quotes(QUOTES, RECORDED.date())
    assert fx.date == date(2026, 12, 1)
    assert set(fx.rates) == {"USD", "GBP", "JPY"}
    assert fx.rates["USD"] == pytest.approx(QUOTES["EURUSD=X"]["regularMarketPrice"])
    hsba = fixture_quote("HSBA.L", "europe")
    assert hsba.market_cap_eur == pytest.approx(QUOTES["HSBA.L"]["marketCap"] / fx.rates["GBP"])
