from datetime import date, datetime, timezone

from app.models import Breakdown, IndexStocksOut, StockSnapshot
from app.summary import index_summary

SPEC_FIELDS = {
    "ticker", "name", "sector", "currency", "financialCurrency", "indices",
    "pe", "eps", "peg", "evToEbitda", "priceToCf", "marketCap",
    "dividendYield", "exDividendDate",
    "recommendationScore", "recommendationLabel", "analystCount", "recommendationBreakdown", "recommendationScoreChangePct",
    "targetPrice", "lastClose", "lastCloseDate", "dayChange", "dayChangePct", "upside", "upsidePct",
    "vol10", "vol20", "vol30", "vol50", "vol252",
    "nextEarningsDate",
    "dataStatus", "asOf",
}


def test_snapshot_field_names_match_spec():
    s = StockSnapshot(ticker="AAPL", name="Apple", indices=["sp100"], data_status="unavailable")
    assert set(s.model_dump(by_alias=True)) == SPEC_FIELDS


def test_breakdown_and_response_field_names():
    b = Breakdown(strong_buy=10, buy=20, hold=8, sell=1, strong_sell=0)
    assert b.model_dump(by_alias=True) == {"strongBuy": 10, "buy": 20, "hold": 8, "sell": 1, "strongSell": 0}
    r = IndexStocksOut(market="us", index="sp100", last_refreshed_at=None, refreshing=True, total=0, ok_count=0,
                       last_close_date=None, summary=index_summary([]), sectors=[], match_count=0, stocks=[])
    assert set(r.model_dump(by_alias=True)) == {
        "market", "index", "lastRefreshedAt", "refreshing", "total", "okCount", "lastCloseDate", "summary",
        "sectors", "matchCount", "stocks",
    }
    assert set(r.summary.model_dump(by_alias=True)) == {
        "pe", "dividendYield", "recommendationScore", "recommendationLabel", "buyCount", "vol30", "upsidePct",
    }


def test_iso_serialization():
    s = StockSnapshot(
        ticker="AAPL", name="Apple", indices=["sp100"], data_status="ok",
        ex_dividend_date=date(2027, 2, 14), as_of=datetime(2026, 11, 27, 9, 30, tzinfo=timezone.utc),
    )
    js = s.model_dump(mode="json", by_alias=True)
    assert js["exDividendDate"] == "2027-02-14"
    assert js["asOf"] == "2026-11-27T09:30:00Z"
