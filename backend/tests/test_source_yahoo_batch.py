"""Appels groupés de la couche légère, sans réseau : session factice et fixtures enregistrées le 2026-12-01."""
import json
from datetime import date
from pathlib import Path

from app.source_yahoo import QUOTE_URL, SPARK_URL, fetch_quotes, fetch_sparks, parse_spark

FIXTURES = Path(__file__).parent / "fixtures"
FX = ["EURUSD=X", "EURGBP=X", "EURJPY=X"]
STOCKS = ["AAPL", "AMZN", "NVDA", "MC.PA", "SAP.DE", "HSBA.L", "AZN.L", "7203.T", "6758.T", "9984.T"]


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FakeSession:
    """Remplace `YfData` : enregistre les requêtes et renvoie la fixture correspondante."""

    def __init__(self):
        self.requests: list[tuple[str, dict]] = []

    def get_raw_json(self, url, params=None, timeout=30):
        self.requests.append((url, params))
        if url == QUOTE_URL:
            return load("universe_quote.json")
        symbols = params["symbols"].split(",")
        spark = load("universe_spark.json")
        spark["spark"]["result"] = [r for r in spark["spark"]["result"] if r["symbol"] in symbols]
        return spark


def test_quotes_include_fx_in_the_same_request():
    session = FakeSession()
    quotes = fetch_quotes(STOCKS + FX, session=session)
    assert len(session.requests) == 1
    url, params = session.requests[0]
    assert url == QUOTE_URL
    assert params["symbols"].split(",") == STOCKS + FX
    assert params["formatted"] == "false"
    assert set(quotes) == set(STOCKS + FX)
    assert quotes["EURUSD=X"]["regularMarketPrice"] > 1


def test_sparks_are_requested_by_batches_of_20():
    session = FakeSession()
    symbols = [f"S{i:03d}" for i in range(542)]
    fetch_sparks(symbols, session=session)
    assert len(session.requests) == 28
    sizes = [len(p["symbols"].split(",")) for _, p in session.requests]
    assert sizes == [20] * 27 + [2]
    assert all(url == SPARK_URL and p["range"] == "6mo" and p["interval"] == "1d" for url, p in session.requests)
    sent = [s for _, p in session.requests for s in p["symbols"].split(",")]
    assert sent == symbols  # chaque symbole une fois, dans l'ordre


def test_sparks_return_closes_by_symbol():
    closes = fetch_sparks(STOCKS, session=FakeSession())
    assert set(closes) == set(STOCKS)
    assert len(closes["AAPL"]) > 100  # 6 mois de séances


def test_parse_spark_dates_in_exchange_timezone():
    closes = parse_spark(load("universe_spark.json"))
    aapl = closes["AAPL"]
    # Barres datées à l'ouverture locale : 9 h 30 à New York, 9 h à Tokyo.
    assert all(isinstance(c, float) for _, c in aapl)
    assert [d for d, _ in aapl] == sorted(d for d, _ in aapl)
    assert date.fromisoformat(aapl[0][0]).weekday() < 5
    assert date.fromisoformat(closes["7203.T"][-1][0]) <= date(2026, 12, 1)


def test_parse_spark_drops_missing_closes_and_symbols():
    payload = {"spark": {"result": [
        {"symbol": "AAA", "response": [{
            "meta": {"exchangeTimezoneName": "America/New_York"},
            "timestamp": [1780320600, 1780407000, 1780493400],
            "indicators": {"quote": [{"close": [10.0, None, 12.5]}]},
        }]},
        {"symbol": "BBB", "response": []},
    ]}}
    assert parse_spark(payload) == {"AAA": [["2026-06-01", 10.0], ["2026-06-03", 12.5]]}
