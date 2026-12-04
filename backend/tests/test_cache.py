from datetime import date, datetime, timezone

from app.cache import UNIVERSE_KEY, Cache, db_path
from app.models import FxOut, StockDetails, StockDetailsRecord, StockSnapshot, TargetRange, UniverseQuote

NOW = datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc)


def snap(ticker, status="ok", pe=None):
    return StockSnapshot(ticker=ticker, name=ticker, indices=["sp100"], data_status=status, pe=pe,
                         as_of=NOW if status != "unavailable" else None)


def test_upsert_and_read(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    c.upsert("us", snap("AAPL", pe=30.0))
    c.upsert("us", snap("AAPL", pe=31.0))
    c.upsert("europe", snap("MC.PA"))
    us = c.read_market("us")
    assert list(us) == ["AAPL"]
    assert us["AAPL"].pe == 31.0 and us["AAPL"].as_of == NOW


def test_last_refreshed_at(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    assert c.last_refreshed_at("us") is None
    c.set_last_refreshed_at("us", NOW)
    assert c.last_refreshed_at("us") == NOW
    assert c.last_refreshed_at("asia") is None


def test_persistence_across_reopen(tmp_path):
    path = tmp_path / "c.sqlite3"
    c = Cache(path)
    c.upsert("us", snap("AAPL", pe=30.0))
    c.set_last_refreshed_at("us", NOW)
    reopened = Cache(path)
    assert reopened.read_market("us")["AAPL"].pe == 30.0
    assert reopened.last_refreshed_at("us") == NOW


def test_db_path_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("FUNDAMENTALS_DB", str(tmp_path / "x.sqlite3"))
    assert db_path() == tmp_path / "x.sqlite3"


def details_record(close=100.0):
    from datetime import date

    from app.models import PricePoint, StockDetails, StockDetailsRecord, TargetRange
    return StockDetailsRecord(history=[PricePoint(date=date(2026, 11, 25), close=close)],
                              details=StockDetails(beta=1.1), consensus_trend=[], target_range=TargetRange(low=90))


def test_details_written_with_snapshot(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    assert c.read_details("us", "AAPL") is None
    c.upsert("us", snap("AAPL"), details_record(100.0))
    c.upsert("us", snap("AAPL"))  # sans détails : ceux déjà enregistrés restent
    rec = c.read_details("us", "AAPL")
    assert rec.history[0].close == 100.0 and rec.details.beta == 1.1 and rec.target_range.low == 90
    assert c.read_details("europe", "AAPL") is None


def test_news_round_trip_and_restart_scenario(tmp_path):
    from app.models import NewsItem, NewsRecord
    path = tmp_path / "c.sqlite3"
    c = Cache(path)
    assert c.read_news("AAPL") is None
    item = NewsItem(title="T", publisher="P", published_at=NOW, url="https://x", summary=None)
    c.write_news("AAPL", NewsRecord(items=[item], fetched_at=NOW))
    reopened = Cache(path)  # redémarrage du serveur
    rec = reopened.read_news("AAPL")
    assert rec.fetched_at == NOW and rec.items == [item]


# --- Couche légère de l'univers ---------------------------------------------------

def uq(ticker, pe=None):
    return UniverseQuote(ticker=ticker, name=ticker, market="us", indices=["sp100"], pe=pe, data_status="ok", as_of=NOW)


FX = FxOut(date=date(2026, 11, 27), rates={"USD": 1.1, "GBP": 0.85, "JPY": 175.0})


def test_universe_write_and_read(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    assert c.read_universe() == {}
    assert c.read_fx() == FxOut(date=None, rates={})
    c.write_universe([uq("AAPL", pe=30.0), uq("MSFT")], FX)
    c.write_universe([uq("AAPL", pe=31.0)], FX)
    universe = c.read_universe()
    assert sorted(universe) == ["AAPL", "MSFT"]
    assert universe["AAPL"].pe == 31.0 and universe["AAPL"].as_of == NOW
    assert c.read_fx() == FX


def test_universe_freshness_is_separate_from_markets(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    c.set_last_refreshed_at(UNIVERSE_KEY, NOW)
    assert c.last_refreshed_at(UNIVERSE_KEY) == NOW
    assert c.last_refreshed_at("us") is None


def test_universe_persists_across_reopen(tmp_path):
    path = tmp_path / "c.sqlite3"
    c = Cache(path)
    c.write_universe([uq("AAPL", pe=30.0)], FX)
    c.set_last_refreshed_at(UNIVERSE_KEY, NOW)
    reopened = Cache(path)
    assert reopened.read_universe()["AAPL"].pe == 30.0
    assert reopened.read_fx() == FX
    assert reopened.last_refreshed_at(UNIVERSE_KEY) == NOW


# --- Lectures groupées (Screener) -------------------------------------------------

def beta_details(beta):
    return StockDetailsRecord(history=[], details=StockDetails(beta=beta), consensus_trend=[], target_range=TargetRange())


def test_read_all_snapshots_and_details_across_markets(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    c.upsert("us", snap("AAPL", pe=30.0), beta_details(1.2))
    c.upsert("europe", snap("MC.PA", pe=20.0), beta_details(0.9))
    c.upsert("asia", snap("7203.T", status="stale", pe=9.0))  # fiche sans données approfondies
    snapshots = c.read_all_snapshots()
    assert sorted(snapshots) == ["7203.T", "AAPL", "MC.PA"]
    assert (snapshots["MC.PA"].pe, snapshots["7203.T"].data_status) == (20.0, "stale")
    details = c.read_all_details()
    assert sorted(details) == ["AAPL", "MC.PA"]
    assert details["AAPL"].details.beta == 1.2


def test_read_all_on_empty_cache(tmp_path):
    c = Cache(tmp_path / "c.sqlite3")
    assert c.read_all_snapshots() == {} and c.read_all_details() == {}


def test_read_all_runs_one_query_each(tmp_path, monkeypatch):
    c = Cache(tmp_path / "c.sqlite3")
    for i in range(30):
        c.upsert("us", snap(f"T{i:02d}"), beta_details(1.0))
    queries = []
    connect = c._connect

    def tracing():
        conn = connect()
        conn.set_trace_callback(lambda sql: queries.append(sql) if sql.lstrip().upper().startswith("SELECT") else None)
        return conn

    monkeypatch.setattr(c, "_connect", tracing)
    assert len(c.read_all_snapshots()) == 30 and len(c.read_all_details()) == 30
    assert len(queries) == 2


def test_abandoned_revisions_table_is_dropped(tmp_path):
    # Actions des courtiers et BPA attendus ne sont plus récupérés : leur cache disparaît à l'ouverture.
    import sqlite3
    from contextlib import closing
    path = tmp_path / "old.sqlite3"
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE analyst_revisions (ticker TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    Cache(path)
    with closing(sqlite3.connect(path)) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "analyst_revisions" not in tables
