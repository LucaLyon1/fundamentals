from app.filtering import filter_stocks, index_sectors
from app.models import StockSnapshot


def stock(ticker, **fields):
    return StockSnapshot(ticker=ticker, name=fields.pop("name", ticker), indices=["sp100"], data_status="ok", **fields)


def tickers(stocks):
    return [s.ticker for s in stocks]


ROWS = [
    stock("AAPL", name="Apple Inc.", sector="Technology", recommendation_label="buy", upside_pct=8.4),
    stock("MSFT", name="Microsoft Corporation", sector="Technology", recommendation_label="strong_buy", upside_pct=12.0),
    stock("GLE.PA", name="Société Générale", sector="Financial Services", recommendation_label="hold", upside_pct=0.0),
    stock("XOM", name="Exxon Mobil", sector="Energy", recommendation_label="hold", upside_pct=-3.0),
    stock("NEW", name="Nouvelle valeur"),
]


def test_no_filter_keeps_everything():
    assert tickers(filter_stocks(ROWS)) == tickers(ROWS)


def test_search_on_name_scenario():
    assert tickers(filter_stocks(ROWS, q="apple")) == ["AAPL"]


def test_search_on_ticker_ignores_case_scenario():
    assert tickers(filter_stocks(ROWS, q="msft")) == ["MSFT"]


def test_search_ignores_accents_scenario():
    assert tickers(filter_stocks(ROWS, q="societe")) == ["GLE.PA"]
    assert tickers(filter_stocks(ROWS, q="SOCIÉTÉ")) == ["GLE.PA"]


def test_search_trims_spaces():
    assert tickers(filter_stocks(ROWS, q="  exxon ")) == ["XOM"]


def test_empty_search_is_no_filter():
    assert tickers(filter_stocks(ROWS, q="")) == tickers(ROWS)
    assert tickers(filter_stocks(ROWS, q="   ")) == tickers(ROWS)


def test_two_sectors_or_scenario():
    assert tickers(filter_stocks(ROWS, sectors=["Technology", "Energy"])) == ["AAPL", "MSFT", "XOM"]


def test_unknown_sector_gives_empty_list_scenario():
    assert filter_stocks(ROWS, sectors=["Utilities"]) == []


def test_two_consensus_labels_or_scenario():
    assert tickers(filter_stocks(ROWS, labels=["strong_buy", "buy"])) == ["AAPL", "MSFT"]


def test_positive_upside_excludes_zero_and_unknown_scenario():
    assert tickers(filter_stocks(ROWS, positive_upside=True)) == ["AAPL", "MSFT"]


def test_sector_and_consensus_combine_and_scenario():
    assert tickers(filter_stocks(ROWS, sectors=["Technology"], labels=["buy"])) == ["AAPL"]


def test_index_sectors_sorted_with_counts_and_unknown_excluded():
    sectors = index_sectors(ROWS + [stock("Z", sector="énergie renouvelable")])
    assert [(s.name, s.count) for s in sectors] == [
        ("énergie renouvelable", 1), ("Energy", 1), ("Financial Services", 1), ("Technology", 2),
    ]


def test_index_sectors_empty_on_cold_start_scenario():
    assert index_sectors([stock("A"), stock("B")]) == []
