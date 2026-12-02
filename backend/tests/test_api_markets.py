from fastapi.testclient import TestClient

from app.main import create_app

client = TestClient(create_app())


def test_list_markets():
    r = client.get("/api/markets")
    assert r.status_code == 200
    markets = r.json()
    assert [m["id"] for m in markets] == ["us", "europe", "asia"]
    us = markets[0]
    assert us["label"] == "États-Unis"
    assert us["indices"] == [
        {"id": "sp100", "label": "S&P 100", "count": 101, "currency": "USD"},
        {"id": "nasdaq100", "label": "Nasdaq 100", "count": 101, "currency": "USD"},
    ]


def test_market_without_index_is_404():
    assert client.get("/api/markets/us/stocks").status_code == 404


def test_unknown_market_is_404():
    r = client.get("/api/markets/mars/indices/sp100/stocks")
    assert r.status_code == 404
    assert "Marché inconnu" in r.json()["detail"]


def test_index_outside_market_is_404():
    r = client.get("/api/markets/us/indices/ftse100/stocks")
    assert r.status_code == 404
    assert "n'appartient pas au marché" in r.json()["detail"]


def test_reference_currencies():
    currencies = {i["id"]: i["currency"] for m in client.get("/api/markets").json() for i in m["indices"]}
    assert currencies == {"sp100": "USD", "nasdaq100": "USD", "eurostoxx50": "EUR", "ftse100": "GBp", "nikkei225": "JPY"}
