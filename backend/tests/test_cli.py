from datetime import datetime, timezone

import pytest

from app.cache import UNIVERSE_KEY, Cache
from app.cli import main
from app.refresh import Refresher, UniverseRefresher
from app.source_yahoo import batches
from tests.conftest import FakeFetch, make_universe
from tests.test_universe_refresh import TICKERS, UNIVERSE, FakeSource

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


def make(tmp_path, fetch):
    cache = Cache(tmp_path / "c.sqlite3")
    return Refresher(make_universe(["AAA", "BBB", "CCC"]), cache, fetch=fetch, sleep=lambda s: None, clock=lambda: NOW)


def test_refresh_market_prints_counts(tmp_path, base_quote, capsys):
    fetch = FakeFetch(base_quote, failures={"CCC": [ValueError()]})
    r = make(tmp_path, fetch)
    code = main(["refresh", "us"], refresher=r)
    assert capsys.readouterr().out.strip() == "us : 2 valeurs réussies, 1 en échec"
    assert code == 1
    assert r.cache.last_refreshed_at("us") == NOW


def test_refresh_ignores_freshness(tmp_path, base_quote, capsys):
    fetch = FakeFetch(base_quote)
    r = make(tmp_path, fetch)
    r.cache.set_last_refreshed_at("us", NOW)  # cache frais
    assert main(["refresh", "us"], refresher=r) == 0
    assert fetch.calls == {"AAA": 1, "BBB": 1, "CCC": 1}


def test_refresh_all(tmp_path, base_quote, capsys):
    assert main(["refresh", "all"], refresher=make(tmp_path, FakeFetch(base_quote))) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == ["us : 3 valeurs réussies, 0 en échec", "europe : 0 valeurs réussies, 0 en échec",
                   "asia : 0 valeurs réussies, 0 en échec"]


def test_unknown_market_is_rejected():
    with pytest.raises(SystemExit):
        main(["refresh", "mars"])


def test_refresh_universe(tmp_path, capsys):
    failing = batches(TICKERS, 20)[0]
    source = FakeSource(spark_errors={failing[0]: [ValueError("boom")]})
    cache = Cache(tmp_path / "c.sqlite3")
    cache.set_last_refreshed_at(UNIVERSE_KEY, NOW)  # univers frais : la commande l'ignore
    ur = UniverseRefresher(UNIVERSE, cache, fetch_quotes=source.quotes, fetch_sparks=source.sparks,
                           sleep=lambda s: None, clock=lambda: NOW)
    code = main(["refresh", "universe"], universe_refresher=ur)
    assert capsys.readouterr().out.strip() == "universe : 522 valeurs réussies, 20 en échec"
    assert code == 1
    assert (len(source.quote_calls), len(source.spark_calls)) == (1, 28)
    assert len(cache.read_universe()) == 522


# --- Évaluation du routage (spec ai-terminal) ---------------------------------------------------

class FakeSystemOne:
    """Faux moteur : répond `basket` à toute demande de panier, `comparison` sinon ; garde toutes les cartes."""

    def __init__(self, up=True):
        self.up, self.calls = up, 0

    @property
    def configured(self):
        return True

    def available(self):
        return self.up

    async def decide(self, state, questions):
        import json
        from app.ai_clients import JevAnswers
        self.calls += 1
        request = json.loads(state)["request"]
        answers = JevAnswers()
        answers.choices["intent"] = "basket" if "panier" in request.lower() else "comparison"
        for q in questions:
            if q.startswith("keep_card_"):
                answers.nouls[q] = 0.9
        return answers


def test_eval_routing_reports_rates_and_errors(capsys):
    engine = FakeSystemOne()
    code = main(["eval-routing"], system_one=engine)
    out = capsys.readouterr().out
    assert code == 0 and engine.calls == 52
    assert out.startswith("Demandes : 52\nIntentions correctes : ")
    # Toutes les cartes sont gardées : juste pour les suivis, le screening structuré depuis son tableau et les demandes
    # d'explication d'un produit affiché, faux pour les deux changements de sujet (4 cartes).
    assert "Maintien des cartes correct : 21/25 (84%)" in out
    assert "« Compare NVDA et AMD sur la valorisation »" not in out  # comparaison bien classée
    assert "- « Un panier de valeurs qui ont baissé sans raison » · intent : attendu general, obtenu basket" in out
    assert "Durée moyenne par appel" in out


def test_eval_routing_without_engine_fails_readably(capsys):
    code = main(["eval-routing"], system_one=FakeSystemOne(up=False))
    err = capsys.readouterr().err
    assert code == 2 and "lancez « laya-serve »" in err
