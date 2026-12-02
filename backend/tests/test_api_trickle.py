"""Compte-gouttes dans le serveur : cycle de vie, couverture `deep` de /api/universe, fiches servies au Dashboard."""
import time
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.markets import load_universe
from app.models import StockSnapshot
from app.refresh import Refresher
from app.trickle import DeepTrickle
from app.universe import members
from tests.conftest import FakeFetch

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
UNIVERSE = load_universe()
MEMBERS = members(UNIVERSE)


def seed(cache, tickers, age=timedelta(hours=1)):
    for market, c in MEMBERS:
        if c.ticker in tickers:
            cache.upsert(market, StockSnapshot(ticker=c.ticker, name=c.name, indices=list(c.indices),
                                               data_status="ok", as_of=NOW - age))


def make(tmp_path, fetch, trickle_enabled=None):
    cache = Cache(tmp_path / "c.sqlite3")
    refresher = Refresher(UNIVERSE, cache, fetch=fetch, sleep=lambda s: None, clock=lambda: NOW)
    trickle = None
    if trickle_enabled is not None:
        trickle = DeepTrickle(UNIVERSE, cache, refresher, enabled=trickle_enabled, clock=lambda: NOW)
    app = create_app(UNIVERSE, cache, refresher, clock=lambda: NOW, trickle=trickle)
    return app, cache, refresher, trickle


def deep(client):
    r = client.get("/api/universe")
    assert r.status_code == 200
    return r.json()["deep"]


def test_test_server_never_starts_the_trickle(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    app, cache, _, _ = make(tmp_path, fetch)  # réglages lus dans l'environnement : FUNDAMENTALS_TRICKLE=off
    cache.set_last_refreshed_at("universe", NOW)  # univers frais : pas de rafraîchissement groupé
    with TestClient(app) as client:  # le `with` déclenche le lifespan
        time.sleep(0.2)
        assert deep(client) == {"fresh": 0, "total": 542, "running": False}
    assert fetch.calls == {}


def test_first_pass_in_progress(tmp_path, base_quote):
    fetch = FakeFetch(base_quote, block_after=0)  # le pas en cours reste bloqué sur sa requête
    app, cache, _, trickle = make(tmp_path, fetch, trickle_enabled=True)
    seed(cache, {c.ticker for _, c in MEMBERS[:120]})
    cache.set_last_refreshed_at("universe", NOW)
    try:
        with TestClient(app) as client:
            assert fetch.reached.wait(timeout=5)
            assert deep(client) == {"fresh": 120, "total": 542, "running": True}
            fetch.release.set()
        assert trickle.running is False  # arrêté avec le serveur
    finally:
        fetch.release.set()
        trickle.stop()


def test_trickled_stock_is_served_by_the_dashboard(tmp_path, base_quote):
    fetch = FakeFetch(base_quote)
    app, cache, refresher, _ = make(tmp_path, fetch)
    seed(cache, {c.ticker for _, c in MEMBERS} - {"SAP.DE"})
    cache.set_last_refreshed_at("europe", NOW - timedelta(hours=1))  # le marché Europe n'est pas rafraîchi
    trickle = DeepTrickle(UNIVERSE, cache, refresher, clock=lambda: NOW)

    step = trickle.step()
    assert (step.ticker, step.outcome) == ("SAP.DE", "ok")

    body = TestClient(app).get("/api/markets/europe/indices/eurostoxx50/stocks").json()
    sap = next(s for s in body["stocks"] if s["ticker"] == "SAP.DE")
    assert sap["dataStatus"] == "ok"
    assert sap["asOf"].startswith("2026-12-01T09:00")
    assert sap["pe"] is not None
    assert fetch.calls == {"SAP.DE": 1}
    assert cache.read_details("europe", "SAP.DE") is not None  # données approfondies écrites avec la fiche
