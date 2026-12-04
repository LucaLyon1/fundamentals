import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone

from app.cache import Cache
from app.models import EconomySeriesOut, MacroOut, MacroPoint, MarketSeriesOut, ValuationEstimate, ValuationSeriesOut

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


def valuation() -> ValuationSeriesOut:
    return ValuationSeriesOut(id="buffett", label="Indicateur de Buffett", sources=["fred"], unit="percent",
                              frequency="quarterly", decimals=1, last=252.4, period=date(2026, 4, 1), median=85.0,
                              percentile=100, since=date(1945, 10, 1),
                              estimate=ValuationEstimate(value=268.7, date=date(2026, 11, 30)),
                              history=[MacroPoint(date=date(2026, 4, 1), value=252.4)], data_status="ok", as_of=NOW)


def test_write_and_read_all_kinds(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    assert c.read_macro() == ({}, {}, {})
    c.write_macro_series(market())
    c.write_macro_series(economy())
    c.write_macro_series(valuation())
    markets, eco, val = c.read_macro()
    assert markets == {"us10y": market()}
    assert eco == {"us-unemployment": economy()}
    assert val == {"buffett": valuation()}
    with closing(sqlite3.connect(tmp_path / "c.sqlite3")) as conn:
        assert conn.execute("SELECT kind FROM macro_series WHERE id = 'buffett'").fetchone() == ("valuation",)


def test_unknown_kind_is_ignored(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    with closing(sqlite3.connect(tmp_path / "c.sqlite3")) as conn, conn:
        conn.execute("INSERT INTO macro_series (id, kind, payload, as_of) VALUES ('x', 'autre', '{}', NULL)")
    assert c.read_macro() == ({}, {}, {})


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
    out = MacroOut(last_refreshed_at=None, refreshing=True, valuation=[], markets=[], economy=[]).model_dump(
        by_alias=True)
    assert list(out) == ["lastRefreshedAt", "refreshing", "valuation", "markets", "economy"]
    val = valuation().model_dump(by_alias=True, mode="json")
    for key in ("frequency", "period", "median", "percentile", "since", "estimate", "decimals", "sources"):
        assert key in val
    assert val["estimate"] == {"value": 268.7, "date": "2026-11-30"}


def test_table_created_on_existing_database(tmp_path):
    path = tmp_path / "old.sqlite3"
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE market_refresh (market TEXT PRIMARY KEY, last_refreshed_at TEXT NOT NULL)")
    c = Cache(path)
    c.write_macro_series(market())
    assert "us10y" in c.read_macro()[0]


def test_history_points_are_rounded():
    # Six chiffres significatifs : le bruit des flottants disparaît, la valeur utile reste.
    assert MacroPoint(date=date(2026, 11, 30), value=7344.72998046875).value == 7344.73
    assert MacroPoint(date=date(2026, 11, 30), value=5596.099999999999).value == 5596.1
    assert MacroPoint(date=date(2026, 11, 30), value=1.0834512).value == 1.08345
    assert MacroPoint(date=date(2026, 11, 30), value=-0.4071234).value == -0.407123
    assert MacroPoint(date=date(2026, 11, 30), value=91234.567).value == 91234.6
