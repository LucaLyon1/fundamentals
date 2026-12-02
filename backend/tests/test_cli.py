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
