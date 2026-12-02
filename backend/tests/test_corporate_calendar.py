from datetime import date

from app.corporate_calendar import horizon, upcoming_events
from app.models import StockSnapshot

TODAY = date(2026, 11, 30)


def stock(ticker, **fields):
    return StockSnapshot(ticker=ticker, name=ticker, indices=["sp100"], data_status="ok", **fields)


def summary(events):
    return [(e.date.isoformat(), e.type, e.stock.ticker) for e in events]


def test_earnings_within_horizon_scenario():
    events = upcoming_events([stock("AAPL", next_earnings_date=date(2026, 12, 3))], TODAY, 7)
    assert summary(events) == [("2026-12-03", "earnings", "AAPL")]


def test_past_ex_dividend_ignored_scenario():
    assert upcoming_events([stock("MSFT", ex_dividend_date=date(2026, 11, 14))], TODAY, 30) == []


def test_two_events_same_day_scenario():
    s = stock("XOM", next_earnings_date=date(2026, 12, 2), ex_dividend_date=date(2026, 12, 2))
    assert summary(upcoming_events([s], TODAY, 7)) == [("2026-12-02", "earnings", "XOM"), ("2026-12-02", "exDividend", "XOM")]


def test_same_day_sorted_by_market_cap_scenario():
    day = date(2026, 12, 1)
    rows = [stock("SMALL", market_cap=50e9, next_earnings_date=day), stock("NONE", next_earnings_date=day),
            stock("BIG", market_cap=300e9, next_earnings_date=day)]
    assert [e.stock.ticker for e in upcoming_events(rows, TODAY, 7)] == ["BIG", "SMALL", "NONE"]


def test_events_sorted_by_date_first():
    rows = [stock("LATE", market_cap=900e9, next_earnings_date=date(2026, 12, 5)),
            stock("SOON", market_cap=1e9, ex_dividend_date=date(2026, 12, 1))]
    assert [e.stock.ticker for e in upcoming_events(rows, TODAY, 7)] == ["SOON", "LATE"]


def test_horizon_bounds_for_seven_days():
    assert horizon(TODAY, 7) == (TODAY, date(2026, 12, 6))
    rows = [stock("TODAY", next_earnings_date=TODAY), stock("J6", next_earnings_date=date(2026, 12, 6)),
            stock("J7", next_earnings_date=date(2026, 12, 7)), stock("YESTERDAY", next_earnings_date=date(2026, 11, 29))]
    assert [e.stock.ticker for e in upcoming_events(rows, TODAY, 7)] == ["TODAY", "J6"]


def test_unknown_dates_ignored():
    assert upcoming_events([stock("A")], TODAY, 90) == []
