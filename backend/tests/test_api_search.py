"""GET /api/search (spec ticker-search) : filtre des résultats Yahoo, texte trop court, cache et échec."""
import json
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.cache import Cache
from app.main import create_app
from app.markets import load_universe
from app.source_yahoo import normalize_search
from app.ticker_search import TickerSearch
from app.universe import members
from tests.conftest import FIXTURES

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
UNIVERSE = load_universe()
LVMH = json.loads((FIXTURES / "search_lvmh.json").read_text(encoding="utf-8"))
# Réponse enregistrée le 21 décembre 2026 : l'indice, puis six ETF qui le répliquent.
EURO_STOXX = json.loads((FIXTURES / "search_euro_stoxx_50.json").read_text(encoding="utf-8"))


class FakeSearch:
    """Faux `download_search` : compte les appels par texte ; `fail` lève à chaque appel."""

    def __init__(self, quotes: list[dict], fail: bool = False):
        self.quotes, self.fail, self.calls = quotes, fail, []

    def __call__(self, query: str) -> list[dict]:
        self.calls.append(query)
        if self.fail:
            raise ConnectionError("Yahoo ne répond pas")
        return self.quotes


def make_client(tmp_path, fetch: FakeSearch, clock=lambda: NOW) -> tuple[TestClient, Cache]:
    cache = Cache(tmp_path / "c.sqlite3")
    search = TickerSearch(cache, {c.ticker for _, c in members(UNIVERSE)}, fetch=fetch, sleep=lambda s: None,
                          clock=clock)
    return TestClient(create_app(UNIVERSE, cache, clock=clock, ticker_search=search)), cache


def test_actions_cotees_seulement():
    # Réponse enregistrée le 11 décembre 2026 : LVMUY et LVMHF cotent hors marché (OTC Markets).
    tickers = [r["ticker"] for r in normalize_search(LVMH)]
    assert tickers[0] == "MC.PA" and "MOH.DE" in tickers and "MC.VI" in tickers
    assert "LVMUY" not in tickers and "LVMHF" not in tickers
    funds = [{"symbol": "CAC.PA", "quoteType": "ETF"}, {"symbol": "EURUSD=X", "quoteType": "CURRENCY"},
             {"symbol": "ES=F", "quoteType": "FUTURE"}, {"symbol": "0P0000", "quoteType": "MUTUALFUND"}]
    assert normalize_search(funds + LVMH * 5)[:1] == normalize_search(LVMH)[:1]
    assert len(normalize_search(LVMH * 5)) == 8


def test_recherche_par_nom(tmp_path):
    # Scénario « Recherche par nom ».
    client, _ = make_client(tmp_path, FakeSearch(LVMH))
    found = client.get("/api/search", params={"q": "lvmh"}).json()
    assert found[0] == {"ticker": "MC.PA", "name": "LVMH Moët Hennessy - Louis Vuitton, Société Européenne",
                        "exchange": "Paris", "kind": "stock", "inUniverse": True}
    assert not any(r["ticker"] in ("LVMUY", "LVMHF") for r in found)
    assert {r["ticker"]: r["inUniverse"] for r in found}["MOH.DE"] is False


def test_texte_trop_court_sans_appel(tmp_path):
    # Scénario « Un caractère ».
    fetch = FakeSearch(LVMH)
    client, _ = make_client(tmp_path, fetch)
    for q in ("a", " a ", ""):
        assert client.get("/api/search", params={"q": q}).json() == []
    assert fetch.calls == []


def test_meme_recherche_une_seule_fois(tmp_path):
    # Scénario « Même recherche deux fois » : texte normalisé, cache 24 h.
    fetch = FakeSearch(LVMH)
    client, _ = make_client(tmp_path, fetch)
    first = client.get("/api/search", params={"q": "ASML"}).json()
    assert client.get("/api/search", params={"q": " asml "}).json() == first
    assert fetch.calls == ["asml"]


def test_yahoo_indisponible(tmp_path):
    # Scénario « Yahoo indisponible » : 503 sans cache ; un résultat périmé reste servi.
    client, cache = make_client(tmp_path, FakeSearch(LVMH, fail=True))
    response = client.get("/api/search", params={"q": "lvmh"})
    assert response.status_code == 503 and response.json()["detail"] == "Recherche indisponible, réessayez"
    cache.write_on_demand("search:v2:lvmh", "search", normalize_search(LVMH), NOW - timedelta(days=3))
    assert client.get("/api/search", params={"q": "lvmh"}).json()[0]["ticker"] == "MC.PA"


def test_recherche_d_un_indice(tmp_path):
    # Scénario « Recherche d'un indice » : l'indice est gardé, les ETF qui le répliquent écartés.
    assert [(r["ticker"], r["kind"]) for r in normalize_search(EURO_STOXX)] == [("^STOXX50E", "index")]
    client, _ = make_client(tmp_path, FakeSearch(EURO_STOXX))
    found = client.get("/api/search", params={"q": "euro stoxx 50"}).json()
    assert found == [{"ticker": "^STOXX50E", "name": "EURO STOXX 50 I", "exchange": "Zurich Stock Exchange", "kind": "index",
                      "inUniverse": False}]


def test_ancienne_cle_de_cache_pas_relue(tmp_path):
    # Une recherche gardée sous l'ancienne clé (sans indices ni type) est refaite.
    fetch = FakeSearch(EURO_STOXX)
    client, cache = make_client(tmp_path, fetch)
    cache.write_on_demand("search:euro stoxx 50", "search", [], NOW)
    assert client.get("/api/search", params={"q": "euro stoxx 50"}).json()[0]["ticker"] == "^STOXX50E"
    assert fetch.calls == ["euro stoxx 50"]
