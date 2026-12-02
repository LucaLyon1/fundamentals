import typing

from app.models import StockSnapshot
from app.sorting import SortKey, sort_stocks


def stock(ticker, **fields):
    return StockSnapshot(ticker=ticker, name=fields.pop("name", ticker), indices=["sp100"], data_status="ok", **fields)


def tickers(stocks):
    return [s.ticker for s in stocks]


def test_missing_values_last_in_both_orders_scenario():
    rows = [stock("A", peg=2.0), stock("B"), stock("C", peg=1.0), stock("D", peg=3.0)]
    assert tickers(sort_stocks(rows, "peg", "asc")) == ["C", "A", "D", "B"]
    assert tickers(sort_stocks(rows, "peg", "desc")) == ["D", "A", "C", "B"]


def test_ties_keep_index_order():
    rows = [stock("A", pe=10.0), stock("B", pe=10.0), stock("C", pe=5.0)]
    assert tickers(sort_stocks(rows, "pe", "asc")) == ["C", "A", "B"]
    assert tickers(sort_stocks(rows, "pe", "desc")) == ["A", "B", "C"]


def test_name_ignores_case_and_accents_scenario():
    rows = [stock("1", name="Zurich"), stock("2", name="éléphant"), stock("3", name="Engie"), stock("4", name="apple")]
    assert tickers(sort_stocks(rows, "name")) == ["4", "2", "3", "1"]


def test_every_sort_key_is_a_snapshot_field():
    for key in typing.get_args(SortKey):
        sort_stocks([stock("A")], key)
