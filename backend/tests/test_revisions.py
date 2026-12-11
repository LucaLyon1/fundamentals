"""Révisions des analystes (spec analyst-revisions) : variation et score des votes."""
import pytest

from app.models import ConsensusMonth
from app.revisions import month_score_change_pct, vote_changes


def month(period, sb, b, h, s, ss):
    return ConsensusMonth(period=period, strong_buy=sb, buy=b, hold=h, sell=s, strong_sell=ss)


# --- Variation et score des votes --------------------------------------------------

def test_votes_up_scenario():
    [change] = vote_changes([month("-1m", 8, 20, 10, 1, 0), month("0m", 10, 20, 8, 1, 0)])
    assert change.model_dump() == {"since": "-1m", "buy": 2, "hold": -2, "sell": 0,
                                   "score_from": 2.10, "score_to": 2.00, "score_change": -0.10}


def test_votes_order_and_missing_month():
    trend = [month("-3m", 5, 20, 10, 1, 0), month("-1m", 8, 20, 10, 1, 0), month("0m", 10, 20, 8, 1, 0)]
    assert [c.since for c in vote_changes(trend)] == ["-1m", "-3m"]
    assert [c.since for c in vote_changes(trend[1:])] == ["-1m"]
    full = [*trend[:1], month("-2m", 6, 20, 10, 1, 0), *trend[1:]]
    assert [c.since for c in vote_changes(full)] == ["-1m", "-2m", "-3m"]


def test_votes_never_recorded():
    assert vote_changes(None) == []
    assert vote_changes([month("-1m", 8, 20, 10, 1, 0)]) == []


def test_month_without_votes():
    [_, change] = vote_changes([month("-3m", 0, 0, 0, 0, 0), month("-1m", 8, 20, 10, 1, 0),
                                month("0m", 10, 20, 8, 1, 0)])
    assert change.since == "-3m" and change.score_from is None and change.score_change is None
    assert change.score_to == 2.00


# --- Variation du score sur un mois (colonne Consensus du tableau) -----------------

def test_month_score_change_pct():
    trend = [month("-3m", 5, 20, 10, 1, 0), month("-1m", 8, 20, 10, 1, 0), month("0m", 10, 20, 8, 1, 0)]
    assert month_score_change_pct(trend) == pytest.approx(-0.10 / 2.10 * 100)


def test_month_score_change_pct_unavailable():
    assert month_score_change_pct(None) is None
    assert month_score_change_pct([month("-3m", 5, 20, 10, 1, 0), month("0m", 10, 20, 8, 1, 0)]) is None
    assert month_score_change_pct([month("-1m", 0, 0, 0, 0, 0), month("0m", 10, 20, 8, 1, 0)]) is None
