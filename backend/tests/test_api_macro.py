"""GET /api/macro et commande `refresh macro` (spec macro-dashboard)."""
import time
from datetime import timedelta

from fastapi.testclient import TestClient

from app.cache import MACRO_KEY, Cache
from app.cli import main
from app.main import create_app
from app.refresh import MacroRefresher
from tests.test_macro_refresh import T0, FakeSources
from tests.test_universe_refresh import UNIVERSE


def setup(tmp_path, sources, now=T0):
    cache = Cache(tmp_path / "c.sqlite3")
    sources.cache = cache
    refresher = MacroRefresher(cache, fetch_quotes=sources.quotes, fetch_sparks=sources.sparks,
                               fetch_fred=sources.fred, fetch_shiller_page=sources.shiller_page,
                               fetch_shiller_file=sources.shiller_xls, sleep=lambda _: None, clock=lambda: now)
    client = TestClient(create_app(UNIVERSE, cache, clock=lambda: now, macro_refresher=refresher))
    return client, cache, refresher


def wait_idle(refresher):
    deadline = time.monotonic() + 10
    while refresher.is_refreshing():
        assert time.monotonic() < deadline, "rafraîchissement trop long"
        time.sleep(0.01)


def get(client):
    r = client.get("/api/macro")
    assert r.status_code == 200
    return r.json()


def all_series(body):
    return [s for g in body["valuation"] + body["markets"] + body["economy"] for s in g["series"]]


def test_first_call_answers_at_once(tmp_path):
    # Scénario « Premier appel ».
    src = FakeSources(block=True)
    client, _, refresher = setup(tmp_path, src)
    body = get(client)
    assert body["refreshing"] is True and body["lastRefreshedAt"] is None
    series = all_series(body)
    assert len(series) == 49
    assert {s["dataStatus"] for s in series} == {"unavailable"}
    assert all(s["last"] is None for s in series)
    src.release.set()
    wait_idle(refresher)


def test_full_response(tmp_path):
    # Scénario « Réponse complète ».
    client, _, refresher = setup(tmp_path, FakeSources())
    refresher.refresh_now()
    body = get(client)
    assert body["refreshing"] is False
    assert [g["label"] for g in body["valuation"]] == ["Valorisation des actions"]
    assert [s["id"] for s in body["valuation"][0]["series"]] == ["cape", "excess-cape-yield", "buffett", "tobin-q",
                                                                  "sp500-m2"]
    assert [g["id"] for g in body["markets"]] == ["equities", "rates", "fx", "commodities", "risk"]
    assert [g["label"] for g in body["economy"]] == ["Croissance et emploi", "Inflation", "Politique monétaire",
                                                     "Liquidité"]
    assert sum(len(g["series"]) for g in body["markets"]) == 30
    assert sum(len(g["series"]) for g in body["economy"]) == 14
    assert {s["dataStatus"] for s in all_series(body)} == {"ok"}
    sp500 = body["markets"][0]["series"][0]
    assert sp500["id"] == "sp500" and sp500["source"] == "yahoo" and sp500["unit"] == "price"
    assert {"change1d", "change1w", "change1m", "changeYtd", "change1y", "history", "lastDate"} <= set(sp500)
    assert body["economy"][2]["series"][0]["frequency"] == "policy"
    # Scénario « CAPE sans estimation ».
    cape = body["valuation"][0]["series"][0]
    assert cape["frequency"] == "monthly" and cape["since"] == "1881-01-01" and cape["estimate"] is None
    assert cape["median"] is not None and cape["percentile"] is not None and cape["decimals"] == 1
    assert cape["sources"] == ["shiller"]
    # Seuils servis, ordonnés autour de la médiane.
    assert cape["decile1"] <= cape["quartile1"] <= cape["median"] <= cape["quartile3"] <= cape["decile9"]


def test_fresh_data_does_not_refresh(tmp_path):
    # Scénario « Données fraîches ».
    src = FakeSources()
    client, cache, _ = setup(tmp_path, src)
    cache.set_last_refreshed_at(MACRO_KEY, T0 - timedelta(hours=3))
    body = get(client)
    assert body["refreshing"] is False and src.quote_calls == [] and src.fred_calls == []


def test_stale_data_triggers_refresh(tmp_path):
    src = FakeSources()
    client, cache, refresher = setup(tmp_path, src)
    cache.set_last_refreshed_at(MACRO_KEY, T0 - timedelta(hours=25))
    get(client)
    wait_idle(refresher)
    assert len(src.quote_calls) == 1
    assert cache.last_refreshed_at(MACRO_KEY) == T0


def test_cli_refresh_macro(tmp_path, capsys):
    # Scénario « Commande manuelle ».
    src = FakeSources()
    cache = Cache(tmp_path / "c.sqlite3")
    refresher = MacroRefresher(cache, fetch_quotes=src.quotes, fetch_sparks=src.sparks, fetch_fred=src.fred,
                               fetch_shiller_page=src.shiller_page, fetch_shiller_file=src.shiller_xls,
                               sleep=lambda _: None, clock=lambda: T0)
    cache.set_last_refreshed_at(MACRO_KEY, T0)  # frais : la commande rafraîchit quand même
    assert main(["refresh", "macro"], macro_refresher=refresher) == 0
    assert capsys.readouterr().out.strip() == "macro : 49 séries réussies, 0 en échec"
    assert len(src.quote_calls) == 1
