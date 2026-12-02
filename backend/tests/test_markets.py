from app.markets import MARKETS, load_universe


def test_three_markets_five_indices():
    assert [m.id for m in MARKETS] == ["us", "europe", "asia"]
    assert [i.id for m in MARKETS for i in m.indices] == [
        "sp100", "nasdaq100", "eurostoxx50", "ftse100", "nikkei225",
    ]


def test_nasdaq100_constituents():
    nq = load_universe().index_members["nasdaq100"]
    assert "AAPL" in nq and "ASML" in nq
    assert "JPM" not in nq


def test_common_value_lists_both_indices():
    aapl = load_universe().market_members["us"]["AAPL"]
    assert aapl.indices == ("sp100", "nasdaq100")


def test_us_market_is_deduplicated():
    u = load_universe()
    us = u.market_members["us"]
    assert 100 <= len(us) <= 200
    assert set(us) == set(u.index_members["sp100"]) | set(u.index_members["nasdaq100"])


def test_index_sizes():
    sizes = {k: len(v) for k, v in load_universe().index_members.items()}
    assert sizes == {"sp100": 101, "nasdaq100": 101, "eurostoxx50": 50, "ftse100": 100, "nikkei225": 225}


def test_market_suffixes():
    u = load_universe()
    assert "MC.PA" in u.index_members["eurostoxx50"]
    assert "HSBA.L" in u.index_members["ftse100"]
    assert all(t.endswith(".T") for t in u.index_members["nikkei225"])


def test_dedup_with_fixture(tmp_path):
    for name, body in {
        "sp100.csv": "# commentaire\nticker,name\nAAA,Alpha\nBBB,Beta\n",
        "nasdaq100.csv": "ticker,name\nBBB,Beta Corp\nCCC,Gamma\n",
        "eurostoxx50.csv": "ticker,name\n",
        "ftse100.csv": "ticker,name\n",
        "nikkei225.csv": "ticker,name\n",
    }.items():
        (tmp_path / name).write_text(body, encoding="utf-8")
    us = load_universe(tmp_path).market_members["us"]
    assert list(us) == ["AAA", "BBB", "CCC"]
    assert us["BBB"].indices == ("sp100", "nasdaq100")
    assert us["BBB"].name == "Beta"
