from datetime import date, datetime, timedelta, timezone

import pytest

from app.macro import (
    ECONOMY_GROUPS, ECONOMY_SERIES, MARKET_GROUPS, MARKET_SERIES, NoObservationError, closed_observations,
    identity_market, market_series, on_or_before, shift_months,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
BY_ID = {d.id: d for d in MARKET_SERIES}


def labels(group: str) -> list[str]:
    return [d.label for d in MARKET_SERIES if d.group == group]


def daily(start: date, values: list[float]) -> list[tuple[date, float]]:
    return [(start + timedelta(days=i), v) for i, v in enumerate(values)]


# --- Catalogue ----------------------------------------------------------------

def test_catalog_sizes_and_unique_ids():
    assert len(MARKET_SERIES) == 30 and len(ECONOMY_SERIES) == 14
    ids = [d.id for d in MARKET_SERIES] + [d.id for d in ECONOMY_SERIES]
    assert len(ids) == len(set(ids))
    assert sum(d.source == "yahoo" for d in MARKET_SERIES) == 23
    assert sum(d.source == "fred" for d in MARKET_SERIES) + len(ECONOMY_SERIES) == 21


def test_group_order():
    assert list(MARKET_GROUPS) == ["equities", "rates", "fx", "commodities", "risk"]
    assert list(MARKET_GROUPS.values()) == ["Indices actions", "Taux américains", "Devises et crypto",
                                            "Matières premières", "Risque"]
    assert list(ECONOMY_GROUPS.values()) == ["Croissance et emploi", "Inflation", "Politique monétaire", "Liquidité"]
    # Les séries d'un groupe sont contiguës, dans l'ordre des groupes.
    assert [d.group for d in MARKET_SERIES] == sorted((d.group for d in MARKET_SERIES), key=list(MARKET_GROUPS).index)
    assert [d.group for d in ECONOMY_SERIES] == sorted((d.group for d in ECONOMY_SERIES),
                                                       key=list(ECONOMY_GROUPS).index)


def test_series_order_per_spec():
    assert labels("equities") == ["S&P 500", "Nasdaq 100", "Euro Stoxx 50", "CAC 40", "DAX", "FTSE 100", "Nikkei 225"]
    assert labels("rates") == ["3 mois", "2 ans", "5 ans", "10 ans", "30 ans", "Pente 10 ans – 2 ans",
                               "Pente 10 ans – 3 mois", "Taux réel 10 ans (TIPS)", "Point mort d'inflation 10 ans"]
    assert [d.source for d in MARKET_SERIES if d.group == "rates"] == ["yahoo", "fred", "yahoo", "yahoo", "yahoo"] + [
        "fred"] * 4
    assert labels("fx") == ["Dollar Index", "EUR/USD", "GBP/USD", "USD/JPY", "Bitcoin"]
    assert labels("commodities") == ["Pétrole WTI", "Pétrole Brent", "Gaz naturel", "Or", "Argent", "Cuivre"]
    assert labels("risk") == ["VIX", "Écart high yield US", "Écart investment grade US"]
    assert [d.source for d in MARKET_SERIES if d.group == "risk"] == ["yahoo", "fred", "fred"]
    assert [d.id for d in ECONOMY_SERIES if d.group == "growth"] == [
        "us-gdp", "us-payrolls", "us-unemployment", "us-sahm", "us-sentiment"]
    assert [d.id for d in ECONOMY_SERIES if d.group == "liquidity"] == ["fed-net-liquidity", "us-m2", "us-nfci"]
    assert [d.zone for d in ECONOMY_SERIES] == ["us"] * 8 + ["ea", "us", "ea"] + ["us"] * 3


# --- Dates ----------------------------------------------------------------------

def test_shift_months_clamps_to_month_end():
    assert shift_months(date(2026, 3, 31), -1) == date(2026, 2, 28)
    assert shift_months(date(2024, 3, 31), -1) == date(2024, 2, 29)
    assert shift_months(date(2024, 2, 29), -12) == date(2023, 2, 28)
    assert shift_months(date(2026, 1, 15), -1) == date(2025, 12, 15)


def test_on_or_before():
    obs = [(date(2026, 1, 2), 1.0), (date(2026, 1, 5), 2.0)]
    assert on_or_before(obs, date(2026, 1, 4)) == (date(2026, 1, 2), 1.0)
    assert on_or_before(obs, date(2026, 1, 5)) == (date(2026, 1, 5), 2.0)
    assert on_or_before(obs, date(2026, 1, 1)) is None


# --- Variations -------------------------------------------------------------------

def test_one_month_change():
    # Scénario « Variation sur un mois » : or à 3 700 le 30/11, 3 500 au 30/10.
    obs = [(date(2026, 10, 29), 3400.0), (date(2026, 10, 30), 3500.0), (date(2026, 11, 2), 3600.0),
           (date(2026, 11, 30), 3700.0)]
    s = market_series(BY_ID["gold"], obs, NOW)
    assert s.change_1m == pytest.approx(5.714, abs=1e-3)
    assert s.change_1d == pytest.approx((3700 / 3600 - 1) * 100)
    assert s.last == 3700 and s.last_date == date(2026, 11, 30)
    assert s.data_status == "ok" and s.as_of == NOW


def test_ytd_change():
    obs = [(date(2025, 12, 30), 5575.42), (date(2026, 1, 2), 5600.0), (date(2026, 12, 1), 6132.96)]
    s = market_series(BY_ID["eurostoxx50"], obs, NOW)
    assert s.change_ytd == pytest.approx(10.0, abs=1e-3)


def test_rate_change_in_basis_points():
    obs = [(date(2026, 11, 27), 4.95), (date(2026, 11, 30), 4.92)]
    s = market_series(BY_ID["us10y"], obs, NOW)
    assert s.change_1d == pytest.approx(-3.0)


def test_spread_change_in_basis_points():
    obs = [(date(2026, 11, 26), 3.77), (date(2026, 11, 27), 3.68)]
    s = market_series(BY_ID["hy-spread"], obs, NOW)
    assert s.last == 3.68
    assert s.change_1d == pytest.approx(-9.0)


def test_inverted_10y3m_slope():
    # Scénario « Pente 10 ans – 3 mois inversée » : le niveau reste en points de % (−0,42 → « −42 pb » à l'écran),
    # unité `spread`, variation en pb.
    obs = [(date(2026, 11, 26), -0.40), (date(2026, 11, 27), -0.42)]
    s = market_series(BY_ID["us10y3m"], obs, NOW)
    assert (s.unit, s.source, s.last) == ("spread", "fred", -0.42)
    assert s.change_1d == pytest.approx(-2.0)


def test_missing_reference_gives_null():
    obs = daily(date(2026, 11, 20), [100.0 + i for i in range(10)])
    s = market_series(BY_ID["sp500"], obs, NOW)
    assert s.change_1w is not None
    assert s.change_1m is None and s.change_1y is None and s.change_ytd is None


def test_history_covers_one_year():
    obs = daily(date(2025, 6, 1), [1.0] * 549)  # jusqu'au 01/12/2026
    s = market_series(BY_ID["sp500"], obs, NOW)
    assert s.history[0].date == date(2025, 12, 1)
    assert s.history[-1].date == date(2026, 12, 1)
    assert s.change_1y == 0.0


def test_no_observation_raises():
    with pytest.raises(NoObservationError):
        market_series(BY_ID["sp500"], [], NOW)


def test_identity_market_is_unavailable():
    s = identity_market(BY_ID["vix"])
    assert s.data_status == "unavailable" and s.last is None and s.unit == "index"


# --- Séances closes -------------------------------------------------------------

def test_session_in_progress_is_dropped():
    # Scénario « Séance en cours » : 15:00 à New York, la barre du jour est écartée.
    now = datetime(2026, 11, 30, 20, 0, tzinfo=timezone.utc)
    closes = [["2026-11-27", 7300.0], ["2026-11-30", 7344.0]]
    assert closed_observations(BY_ID["sp500"], closes, "America/New_York", now) == [(date(2026, 11, 27), 7300.0)]


def test_continuous_quotes_drop_current_day_only():
    now = datetime(2026, 12, 1, 23, 0, tzinfo=timezone.utc)  # après la clôture des actions de Londres
    closes = [["2026-11-30", 1.09], ["2026-12-01", 1.092]]
    assert closed_observations(BY_ID["eurusd"], closes, "Europe/London", now) == [(date(2026, 11, 30), 1.09)]
    btc = [["2026-11-30", 60000.0], ["2026-12-01", 61000.0]]
    assert closed_observations(BY_ID["bitcoin"], btc, "UTC", now) == [(date(2026, 11, 30), 60000.0)]
    after_midnight = datetime(2026, 12, 2, 0, 5, tzinfo=timezone.utc)
    assert closed_observations(BY_ID["bitcoin"], btc, "UTC", after_midnight)[-1] == (date(2026, 12, 1), 61000.0)
