"""Révisions des analystes (spec analyst-revisions) : calculs purs et récupération à la demande."""
import threading
import time
from datetime import date, datetime, timedelta, timezone

from yfinance.exceptions import YFRateLimitError

from app.cache import Cache
from app.models import BrokerActionRecord, ConsensusMonth, EpsTrendRecord, RevisionsRecord
from app.revisions import RevisionsFetcher, action_windows, eps_rows, recent_actions, vote_changes

TODAY = date(2026, 12, 3)
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def month(period, sb, b, h, s, ss):
    return ConsensusMonth(period=period, strong_buy=sb, buy=b, hold=h, sell=s, strong_sell=ss)


def act(days_ago, code="up", prior=None, target=None, firm="Morgan Stanley"):
    return BrokerActionRecord(date=TODAY - timedelta(days=days_ago), firm=firm, action=code,
                              from_grade="Equal-Weight", to_grade="Overweight", prior_target=prior, target=target)


def eps(period="0y", current=6.2, ago7d=None, ago30d=None, ago90d=None):
    return EpsTrendRecord(period=period, current=current, ago7d=ago7d, ago30d=ago30d, ago90d=ago90d,
                          up_last30d=5, down_last30d=1, currency="USD")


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


# --- Actions des courtiers -------------------------------------------------------

def test_windows_scenario():
    actions = [act(5), act(20), act(60), act(45, "down"), act(10, "main"), act(70, "reit")]
    w30, w90 = action_windows(actions, TODAY)
    assert (w30.days, w30.upgrades, w30.downgrades) == (30, 2, 0)
    assert (w90.days, w90.upgrades, w90.downgrades, w90.maintained) == (90, 3, 1, 2)


def test_target_raised_on_maintain_scenario():
    w30, w90 = action_windows([act(10, "main", prior=140, target=165)], TODAY)
    assert (w30.maintained, w30.target_raised, w90.target_raised) == (1, 1, 1)


def test_target_lowered_and_unknown_prior_target():
    w30, _ = action_windows([act(3, "down", prior=165, target=140), act(4, "init", target=150)], TODAY)
    assert (w30.target_lowered, w30.target_raised, w30.initiations) == (1, 0, 1)


def test_upgrade_listed_scenario():
    [a] = recent_actions([BrokerActionRecord(date=date(2026, 11, 12), firm="Morgan Stanley", action="up",
                                             from_grade="Equal-Weight", to_grade="Overweight",
                                             prior_target=140, target=165)])
    assert a.model_dump(by_alias=True) == {"date": date(2026, 11, 12), "firm": "Morgan Stanley", "action": "upgrade",
                                           "fromGrade": "Equal-Weight", "toGrade": "Overweight",
                                           "priorTarget": 140, "target": 165}


def test_more_than_ten_actions_scenario():
    actions = [act(d) for d in range(80, 5, -3)]  # 25 actions, de la plus ancienne à la plus récente
    assert len(actions) == 25
    recent = recent_actions(actions)
    assert len(recent) == 10 and recent[0].date == TODAY - timedelta(days=8)
    assert [r.date for r in recent] == sorted((r.date for r in recent), reverse=True)
    assert action_windows(actions, TODAY)[1].upgrades == 25


def test_no_action_scenario():
    assert recent_actions([]) == []
    for w in action_windows([], TODAY):
        assert (w.upgrades, w.downgrades, w.initiations, w.maintained, w.target_raised, w.target_lowered) == (0,) * 6


def test_action_names():
    names = [a.action for a in recent_actions([act(i, c) for i, c in enumerate(("up", "down", "init", "main", "reit"))])]
    assert names == ["upgrade", "downgrade", "init", "maintain", "reiterate"]


# --- Révisions de BPA ------------------------------------------------------------

def test_eps_rise_scenario():
    [row] = eps_rows([eps(ago30d=6.0)])
    assert row.change30d == 3.33 and (row.up_last30d, row.down_last30d, row.currency) == (5, 1, "USD")


def test_eps_shrinking_loss_scenario():
    assert eps_rows([eps(current=-0.8, ago90d=-1.0)])[0].change90d == 20.0


def test_eps_previous_zero_or_unknown_scenario():
    [row] = eps_rows([eps(ago7d=0.0)])
    assert row.change7d is None and row.change30d is None


# --- Récupération à la demande ----------------------------------------------------

RAW = {
    "ticker": "MSFT",
    "actions": [{"date": "2026-11-12", "Firm": "Morgan Stanley", "ToGrade": "Overweight",
                 "FromGrade": "Equal-Weight", "Action": "up", "priorPriceTarget": 140.0, "currentPriceTarget": 165.0}],
    "eps_trend": {"0y": {"current": 6.2, "7daysAgo": 6.2, "30daysAgo": 6.0, "90daysAgo": 5.8, "currency": "USD"}},
    "eps_revisions": {"0y": {"upLast30days": 5, "downLast30days": 1}},
}
EMPTY = {"ticker": "9984.T", "actions": [], "eps_trend": {}, "eps_revisions": {}}
TREND = [month("-1m", 8, 20, 10, 1, 0), month("0m", 10, 20, 8, 1, 0)]


class FakeSource:
    def __init__(self, failures=(), block=False, payload=RAW):
        self.calls = 0
        self.failures = list(failures)
        self.release = threading.Event()
        self.block, self.payload = block, payload
        self._lock = threading.Lock()

    def __call__(self, ticker):
        with self._lock:
            self.calls += 1
            error = self.failures.pop(0) if self.failures else None
        if self.block:
            self.release.wait(timeout=10)
        if error:
            raise error
        return self.payload


def fetcher(tmp_path, fake, clock=lambda: NOW):
    return RevisionsFetcher(Cache(tmp_path / "c.sqlite3"), fetch=fake, sleep=lambda s: None, clock=clock)


def wait_idle(f, ticker="MSFT"):
    deadline = time.monotonic() + 10
    while f.is_fetching(ticker):
        assert time.monotonic() < deadline
        time.sleep(0.01)


def cached(fetched_at):
    return RevisionsRecord(actions=[act(10, "main", prior=140, target=165)], eps=[eps(ago30d=6.0)],
                           fetched_at=fetched_at)


def test_first_opening_scenario(tmp_path):
    fake = FakeSource(block=True)
    f = fetcher(tmp_path, fake)
    out = f.revisions_for("MSFT", TREND)
    assert out.actions is None and out.eps is None and out.fetched_at is None and out.refreshing is True
    assert [v.since for v in out.votes] == ["-1m"]  # les votes ne dépendent pas de la récupération
    fake.release.set()
    wait_idle(f)
    out = f.revisions_for("MSFT", TREND)
    assert out.refreshing is False and out.fetched_at == NOW
    assert out.actions.recent[0].action == "upgrade" and out.actions.windows[0].target_raised == 1
    assert out.eps[0].period == "0y" and out.eps[0].change30d == 3.33


def test_recent_cache_scenario(tmp_path):
    fake = FakeSource()
    f = fetcher(tmp_path, fake)
    f.cache.write_revisions("MSFT", cached(NOW - timedelta(hours=10)))
    out = f.revisions_for("MSFT", TREND)
    assert out.refreshing is False and out.fetched_at == NOW - timedelta(hours=10)
    assert out.actions.windows[0].maintained == 1
    assert fake.calls == 0


def test_stale_cache_triggers_fetch(tmp_path):
    fake = FakeSource()
    f = fetcher(tmp_path, fake)
    f.cache.write_revisions("MSFT", cached(NOW - timedelta(hours=25)))
    f.revisions_for("MSFT", TREND)
    wait_idle(f)
    assert fake.calls == 1


def test_simultaneous_requests_scenario(tmp_path):
    fake = FakeSource(block=True)
    f = fetcher(tmp_path, fake)
    for _ in range(5):
        f.revisions_for("MSFT", TREND)
    fake.release.set()
    wait_idle(f)
    assert fake.calls == 1


def test_rate_limit_is_retried(tmp_path):
    fake = FakeSource(failures=[YFRateLimitError()])
    f = fetcher(tmp_path, fake)
    f.revisions_for("MSFT", TREND)
    wait_idle(f)
    assert fake.calls == 2 and f.cache.read_revisions("MSFT") is not None


def test_yahoo_unavailable_scenario(tmp_path):
    fake = FakeSource(failures=[YFRateLimitError()] * 3)
    yesterday = NOW - timedelta(days=1, hours=1)
    f = fetcher(tmp_path, fake)
    f.cache.write_revisions("MSFT", cached(yesterday))
    f.revisions_for("MSFT", TREND)
    wait_idle(f)
    assert fake.calls == 3  # tentatives épuisées
    out = f.revisions_for("MSFT", TREND)  # interrogation suivante : pas de nouvel appel, on sert la veille
    assert out.refreshing is False and out.fetched_at == yesterday and out.actions.windows[0].maintained == 1
    assert fake.calls == 3


def test_retry_after_failure_scenario(tmp_path):
    now = [NOW]
    fake = FakeSource(failures=[ValueError("boom")])
    f = fetcher(tmp_path, fake, clock=lambda: now[0])
    f.revisions_for("MSFT", TREND)
    wait_idle(f)
    f.revisions_for("MSFT", TREND)
    assert fake.calls == 1
    now[0] = NOW + timedelta(minutes=15)
    f.revisions_for("MSFT", TREND)
    wait_idle(f)
    assert fake.calls == 2 and f.cache.read_revisions("MSFT") is not None


def test_stock_without_coverage_scenario(tmp_path):
    f = fetcher(tmp_path, FakeSource(payload=EMPTY))
    f.revisions_for("9984.T", None)
    wait_idle(f, "9984.T")
    out = f.revisions_for("9984.T", None)
    assert out.actions.recent == [] and out.eps == [] and out.fetched_at == NOW and out.votes == []


def test_restart_scenario(tmp_path):
    f = fetcher(tmp_path, FakeSource())
    f.revisions_for("AAPL", TREND)
    wait_idle(f, "AAPL")
    fake = FakeSource()
    reopened = fetcher(tmp_path, fake, clock=lambda: NOW + timedelta(hours=1))
    out = reopened.revisions_for("AAPL", TREND)
    assert out.fetched_at == NOW and out.actions.recent[0].firm == "Morgan Stanley" and fake.calls == 0
