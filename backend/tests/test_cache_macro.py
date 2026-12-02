import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone

from app.cache import Cache
from app.models import EconomySeriesOut, MacroOut, MacroPoint, MarketSeriesOut

NOW = datetime(2026, 12, 1, 8, 30, tzinfo=timezone.utc)


def market(**kw) -> MarketSeriesOut:
    return MarketSeriesOut(id="us10y", label="10 ans", source="yahoo", unit="rate", last=4.92,
                           last_date=date(2026, 11, 30), change_1d=-3.0, change_ytd=12.0,
                           history=[MacroPoint(date=date(2026, 11, 30), value=4.92)],
                           data_status="ok", as_of=NOW, **kw)


def economy() -> EconomySeriesOut:
    return EconomySeriesOut(id="us-unemployment", label="Taux de chômage", zone="us", frequency="monthly",
                            unit="percent", last=4.1, period=date(2026, 10, 1), previous=4.2,
                            previous_period=date(2026, 9, 1), change=-0.1, year_ago=4.0, data_status="ok", as_of=NOW)


def test_write_and_read_both_kinds(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    assert c.read_macro() == ({}, {})
    c.write_macro_series(market())
    c.write_macro_series(economy())
    markets, eco = c.read_macro()
    assert markets == {"us10y": market()}
    assert eco == {"us-unemployment": economy()}


def test_rewrite_replaces_series(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    c.write_macro_series(market())
    c.write_macro_series(market().model_copy(update={"data_status": "stale"}))
    assert c.read_macro()[0]["us10y"].data_status == "stale"


def test_json_names():
    data = market().model_dump(by_alias=True, mode="json")
    for key in ("lastDate", "change1d", "change1w", "change1m", "changeYtd", "change1y", "dataStatus", "asOf"):
        assert key in data
    eco = economy().model_dump(by_alias=True, mode="json")
    for key in ("previousPeriod", "yearAgo", "period", "frequency", "zone"):
        assert key in eco
    out = MacroOut(last_refreshed_at=None, refreshing=True, markets=[], economy=[]).model_dump(by_alias=True)
    assert list(out) == ["lastRefreshedAt", "refreshing", "markets", "economy"]


def test_table_created_on_existing_database(tmp_path):
    path = tmp_path / "old.sqlite3"
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE market_refresh (market TEXT PRIMARY KEY, last_refreshed_at TEXT NOT NULL)")
    c = Cache(path)
    c.write_macro_series(market())
    assert "us10y" in c.read_macro()[0]
