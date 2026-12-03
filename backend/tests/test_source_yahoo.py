"""Normalisation des payloads Yahoo, sur fixtures enregistrées le 2026-11-27 vers 10:55 UTC (sans réseau)."""
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from app.source_yahoo import NoDataError, completed_sessions, normalize, normalize_revisions

FIXTURES = Path(__file__).parent / "fixtures"
RECORDED = datetime(2026, 11, 27, 10, 56, tzinfo=timezone.utc)


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_us_stock():
    q = normalize(load("AAPL.json"), RECORDED)
    assert q.name == "Apple Inc."
    assert q.currency == "USD"
    assert q.pe == pytest.approx(39.59688)
    assert q.eps == pytest.approx(8.98)
    assert q.peg == pytest.approx(2.8397)  # trailingPegRatio prioritaire sur pegRatio
    assert q.dividend_yield == pytest.approx(0.3)  # déjà en %
    assert q.ex_dividend_date == date(2026, 11, 12)
    assert q.recommendation_score == pytest.approx(2.17778)
    assert q.analyst_count == 39
    assert q.breakdown == {"strongBuy": 6, "buy": 20, "hold": 13, "sell": 3, "strongSell": 3}
    assert q.target_price == pytest.approx(345.6313)
    # Le 26/11 (Thanksgiving) est férié : la dernière séance terminée est le 25/11.
    assert q.last_close_date == date(2026, 11, 25)
    assert q.next_earnings_date == date(2027, 1, 28)
    assert len(q.closes) >= 51


def test_london_stock_in_pence_excludes_open_session():
    q = normalize(load("HSBA_L.json"), RECORDED)
    assert q.currency == "GBp"
    assert q.dividend_yield == pytest.approx(2.45)
    # Séance du 27/11 en cours à Londres à 10:56 UTC : on garde la clôture du 26/11.
    assert q.last_close_date == date(2026, 11, 26)
    assert q.last_close == pytest.approx(1245.4, abs=0.01)


def test_tokyo_stock_keeps_closed_session():
    q = normalize(load("7203_T.json"), RECORDED)
    assert q.currency == "JPY"
    # Tokyo a clôturé à 15:30 JST (06:30 UTC) : la séance du 27/11 est terminée.
    assert q.last_close_date == date(2026, 11, 27)
    assert q.last_close == 3384.0
    assert q.ex_dividend_date == date(2027, 3, 30)


def test_no_dividend_stock():
    q = normalize(load("AMZN.json"), RECORDED)
    assert q.dividend_yield == 0.0
    assert q.ex_dividend_date is None


def test_missing_dividend_fields_mean_zero():
    p = load("AMZN.json")
    p["info"].update(dividendYield=None, dividendRate=None, trailingAnnualDividendRate=None)
    assert normalize(p, RECORDED).dividend_yield == 0.0


def test_unknown_yield_with_dividend_is_null():
    p = load("AAPL.json")
    p["info"]["dividendYield"] = None
    assert normalize(p, RECORDED).dividend_yield is None


def test_earnings_range_takes_first_future_date():
    p = load("AAPL.json")
    p["calendar"]["Earnings Date"] = ["2027-01-28", "2027-01-30"]
    p["info"].update(earningsTimestampStart=None, earningsTimestamp=None)
    assert normalize(p, RECORDED).next_earnings_date == date(2027, 1, 28)


def test_past_earnings_only_is_null():
    p = load("AAPL.json")
    p["calendar"]["Earnings Date"] = ["2026-10-30"]
    p["info"].update(earningsTimestampStart=None, earningsTimestamp=None)
    assert normalize(p, RECORDED).next_earnings_date is None


def test_breakdown_missing():
    p = load("AAPL.json")
    p["recommendations"] = []
    assert normalize(p, RECORDED).breakdown is None


def test_no_history_raises():
    p = load("AAPL.json")
    p["closes"] = []
    with pytest.raises(NoDataError):
        normalize(p, RECORDED)


def test_session_kept_after_close_margin():
    closes = [["2026-11-26", 1.0], ["2026-11-27", 2.0]]
    before = datetime(2026, 11, 27, 16, 40, tzinfo=timezone.utc)  # 16:40 Londres < 16:50
    after = datetime(2026, 11, 27, 16, 55, tzinfo=timezone.utc)
    assert completed_sessions(closes, "Europe/London", before)[-1][0] == date(2026, 11, 26)
    assert completed_sessions(closes, "Europe/London", after)[-1][0] == date(2026, 11, 27)


def test_financial_currency():
    assert normalize(load("HSBA_L.json"), RECORDED).financial_currency == "USD"
    assert normalize(load("AAPL.json"), RECORDED).financial_currency == "USD"
    assert normalize(load("7203_T.json"), RECORDED).financial_currency == "JPY"


def test_market_cap_of_pence_quoted_stock_is_in_pounds():
    q = normalize(load("HSBA_L.json"), RECORDED)
    assert q.currency == "GBp"
    # ~17,4 Md d'actions × 12,45 £ ≈ 2,2 × 10¹¹ £ ; en pence ce serait ~2 × 10¹³
    assert 1e11 <= q.market_cap < 1e12


def test_details_percentages_scenario():
    q = normalize(load("AAPL.json"), RECORDED)
    assert q.details["operating_margin"] == pytest.approx(33.009997)
    assert q.details["revenue_growth"] == pytest.approx(11.7)
    assert q.details["return_on_equity"] == pytest.approx(142.257)
    assert q.details["total_revenue"] == pytest.approx(478833999872)
    assert q.details["fifty_two_week_high"] == pytest.approx(360.83)


def test_debt_to_equity_ratio_scenario():
    q = normalize(load("AAPL.json"), RECORDED)
    assert q.details["debt_to_equity"] == pytest.approx(0.84286)


def test_missing_detail_is_none():
    q = normalize(load("HSBA_L.json"), RECORDED)  # banque : pas de dette / fonds propres chez Yahoo
    assert q.details["debt_to_equity"] is None


def test_four_months_of_votes_scenario():
    q = normalize(load("AAPL.json"), RECORDED)
    assert [m["period"] for m in q.consensus_trend] == ["-3m", "-2m", "-1m", "0m"]
    assert q.consensus_trend[-1] == {"period": "0m", "strongBuy": 6, "buy": 20, "hold": 13, "sell": 3, "strongSell": 3}


def test_full_target_range_scenario():
    q = normalize(load("AAPL.json"), RECORDED)
    assert q.target_range == {"low": 250.0, "mean": pytest.approx(345.6313), "median": 355.0, "high": 425.0}


def test_sessions_are_dated():
    q = normalize(load("AAPL.json"), RECORDED)
    assert q.sessions[-1] == (q.last_close_date, q.last_close)
    assert q.closes == [c for _, c in q.sessions]


# --- Révisions des analystes (spec analyst-revisions) ----------------------------

TODAY = date(2026, 12, 3)


def action(day, code="up", **extra):
    return {"date": day, "Firm": "Morgan Stanley", "ToGrade": "Overweight", "FromGrade": "Equal-Weight",
            "Action": code, **extra}


def eps_payload(periods=("+1y", "0y", "+1q", "0q")):
    return {
        "eps_trend": {p: {"current": 6.2, "7daysAgo": 6.1, "30daysAgo": 6.0, "60daysAgo": 5.9, "90daysAgo": 5.8,
                          "currency": "USD"} for p in periods},
        "eps_revisions": {p: {"upLast7days": 1, "upLast30days": 5, "downLast7days": 0, "downLast30days": 1}
                          for p in periods},
    }


def test_revision_actions_older_than_90_days_are_dropped():
    out = normalize_revisions({"actions": [action("2026-11-12"), action("2026-08-05")]}, TODAY)
    assert [a["date"] for a in out["actions"]] == [date(2026, 11, 12)]


def test_revision_actions_with_unknown_code_are_dropped():
    out = normalize_revisions({"actions": [action("2026-11-12", "xyz"), action("2026-11-10", "reit")]}, TODAY)
    assert [a["action"] for a in out["actions"]] == ["reit"]


def test_revision_action_targets():
    out = normalize_revisions({"actions": [
        action("2026-11-12", priorPriceTarget=140.0, currentPriceTarget=165.0),
        action("2026-11-20", "init", FromGrade="", priorPriceTarget=0.0, currentPriceTarget=150.0),
    ]}, TODAY)
    init, up = out["actions"]  # de la plus récente à la plus ancienne
    assert up == {"date": date(2026, 11, 12), "firm": "Morgan Stanley", "action": "up", "from_grade": "Equal-Weight",
                  "to_grade": "Overweight", "prior_target": 140.0, "target": 165.0}
    assert init["from_grade"] is None and init["prior_target"] is None and init["target"] == 150.0


def test_revision_payload_without_target_columns():
    out = normalize_revisions({"actions": [action("2026-11-12")]}, TODAY)
    assert out["actions"][0]["prior_target"] is None and out["actions"][0]["target"] is None


def test_empty_revision_history():
    assert normalize_revisions({"actions": [], "eps_trend": {}, "eps_revisions": {}}, TODAY) == {"actions": [], "eps": []}


def test_eps_periods_in_order():
    out = normalize_revisions(eps_payload(), TODAY)
    assert [e["period"] for e in out["eps"]] == ["0q", "+1q", "0y", "+1y"]
    assert out["eps"][2] == {"period": "0y", "current": 6.2, "ago7d": 6.1, "ago30d": 6.0, "ago90d": 5.8,
                             "up_last30d": 5, "down_last30d": 1, "currency": "USD"}


def test_eps_period_without_current_is_dropped():
    payload = eps_payload(("0q", "0y"))
    payload["eps_trend"]["0q"]["current"] = float("nan")
    assert [e["period"] for e in normalize_revisions(payload, TODAY)["eps"]] == ["0y"]


def test_download_revisions_with_empty_history(monkeypatch):
    import pandas as pd
    from yfinance.exceptions import YFDataException

    from app import source_yahoo

    class FakeTicker:
        def __init__(self, ticker):
            pass

        @property
        def upgrades_downgrades(self):
            raise YFDataException("No upgrade/downgrade history found")

        def get_eps_trend(self):
            return pd.DataFrame()

        def get_eps_revisions(self):
            return pd.DataFrame()

    monkeypatch.setattr(source_yahoo.yf, "Ticker", FakeTicker)
    assert source_yahoo.download_revisions("9984.T") == {
        "ticker": "9984.T", "actions": [], "eps_trend": {}, "eps_revisions": {}}
