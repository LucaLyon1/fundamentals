"""Tables du Terminal : cache à la demande et vues sauvegardées (spec ai-terminal)."""
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from app.cache import Cache

T0 = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)


def test_migration_keeps_existing_data(tmp_path):
    # Une base créée avant le Terminal (sans ses tables) est complétée à l'ouverture, sans perte.
    path = tmp_path / "old.sqlite3"
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE news (ticker TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        conn.execute("INSERT INTO news VALUES ('AAPL', '{\"items\": [], \"fetchedAt\": \"2026-12-01T00:00:00Z\"}')")
    cache = Cache(path)
    with closing(sqlite3.connect(path)) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"on_demand_cache", "terminal_views", "snapshots"} <= tables
    assert cache.read_news("AAPL") is not None
    assert cache.list_terminal_views() == []


def test_on_demand_round_trip(tmp_path):
    cache = Cache(tmp_path / "c.sqlite3")
    assert cache.read_on_demand("financials:AAPL") is None
    payload = {"periods": ["2025-09-30"], "income": {"TotalRevenue": [416.2e9]}, "note": None}
    cache.write_on_demand("financials:AAPL", "financials", payload, T0)
    entry = cache.read_on_demand("financials:AAPL")
    assert entry.kind == "financials" and entry.payload == payload and entry.as_of == T0
    # Une nouvelle récupération remplace l'ancienne.
    cache.write_on_demand("financials:AAPL", "financials", {"periods": []}, T0 + timedelta(days=1))
    entry = cache.read_on_demand("financials:AAPL")
    assert entry.payload == {"periods": []} and entry.as_of == T0 + timedelta(days=1)


def test_views_crud(tmp_path):
    cache = Cache(tmp_path / "c.sqlite3")
    payload = {"messages": [{"role": "user", "content": "Semis EU ?"}], "cards": [{"id": "c1", "pinned": True}]}
    cache.create_terminal_view("v1", "Thèse Semis EU", payload, T0)
    cache.create_terminal_view("v2", "Macro US", {"messages": [], "cards": []}, T0 + timedelta(minutes=1))

    # Liste : la plus récemment modifiée d'abord, sans contenu.
    views = cache.list_terminal_views()
    assert [v.id for v in views] == ["v2", "v1"] and views[0].payload is None

    view = cache.read_terminal_view("v1")
    assert view.title == "Thèse Semis EU" and view.payload == payload and view.created_at == T0

    later = T0 + timedelta(hours=1)
    assert cache.update_terminal_view("v1", later, title="Semis Europe")
    view = cache.read_terminal_view("v1")
    assert view.title == "Semis Europe" and view.payload == payload and view.updated_at == later
    assert [v.id for v in cache.list_terminal_views()] == ["v1", "v2"]

    assert cache.update_terminal_view("v1", later, payload={"messages": [], "cards": []})
    assert cache.read_terminal_view("v1").payload == {"messages": [], "cards": []}

    assert cache.delete_terminal_view("v1")
    assert cache.read_terminal_view("v1") is None
    assert not cache.delete_terminal_view("v1")
    assert not cache.update_terminal_view("absent", later, title="x")
