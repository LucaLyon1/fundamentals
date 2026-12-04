from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.macro import (
    ECONOMY_SERIES, NoObservationError, economy_observations, economy_series, identity_economy, net_liquidity,
    shift_months,
)
from app.source_fred import parse_csv

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
BY_ID = {d.id: d for d in ECONOMY_SERIES}
FIXTURES = Path(__file__).parent / "fixtures" / "fred"


def monthly(end: date, values: list[float]) -> list[tuple[date, float]]:
    """Valeurs mensuelles datées du 1er du mois, la dernière en `end`."""
    n = len(values)
    return [(shift_months(end, i - n + 1), v) for i, v in enumerate(values)]


def fixture(series_id: str):
    return parse_csv((FIXTURES / f"{series_id}.csv").read_text(encoding="utf-8"))


def test_cpi_year_over_year():
    # Scénario « Glissement annuel du CPI ».
    s = economy_series(BY_ID["us-cpi"], [(date(2025, 10, 1), 327.0), (date(2026, 10, 1), 337.476)], NOW)
    assert s.last == pytest.approx(3.20, abs=5e-3)
    assert s.period == date(2026, 10, 1)


def test_payrolls_monthly_change():
    # Scénario « Créations d'emplois ».
    s = economy_series(BY_ID["us-payrolls"], [(date(2026, 9, 1), 159128.0), (date(2026, 10, 1), 159293.0)], NOW)
    assert s.last == pytest.approx(165.0)


def test_unemployment_previous_change_and_year_ago():
    # Scénario « Taux de chômage ».
    obs = monthly(date(2026, 10, 1), [4.0] + [4.3] * 11 + [4.2, 4.1])
    assert obs[0] == (date(2025, 9, 1), 4.0)
    obs[1] = (date(2025, 10, 1), 4.0)
    s = economy_series(BY_ID["us-unemployment"], obs, NOW)
    assert (s.last, s.previous, s.year_ago) == (4.1, 4.2, 4.0)
    assert s.change == pytest.approx(-0.1)
    assert s.previous_period == date(2026, 9, 1)
    assert s.data_status == "ok" and s.as_of == NOW


def test_quarterly_gdp_periods():
    # Scénario « PIB trimestriel ».
    obs = [(shift_months(date(2026, 7, 1), -3 * k), float(k)) for k in range(12, -1, -1)]
    s = economy_series(BY_ID["us-gdp"], obs, NOW)
    assert s.period == date(2026, 7, 1)
    assert s.previous_period == date(2026, 4, 1) and s.previous == 1.0
    assert s.year_ago == 4.0  # 4 trimestres plus tôt : 3e trimestre 2025
    assert [p.date for p in s.history][0] == date(2024, 10, 1)
    assert len(s.history) == 8


def test_unemployment_history_is_24_months():
    # Scénario « Courbe du chômage ».
    s = economy_series(BY_ID["us-unemployment"], monthly(date(2026, 10, 1), [4.0] * 40), NOW)
    assert len(s.history) == 24
    assert (s.history[0].date, s.history[-1].date) == (date(2024, 11, 1), date(2026, 10, 1))


def test_missing_month_does_not_shift_others():
    obs = monthly(date(2026, 10, 1), [100.0 + i for i in range(25)])
    del obs[-14]  # septembre 2025 manque : seul le glissement de septembre 2026 disparaît
    s = economy_series(BY_ID["us-cpi"], obs, NOW)
    dates = [p.date for p in s.history]
    assert date(2026, 9, 1) not in dates and date(2026, 10, 1) in dates
    assert s.previous is None and s.change is None
    assert s.last == pytest.approx((124 / 112 - 1) * 100)


def test_m2_year_over_year():
    # Scénario « Glissement annuel de M2 ».
    s = economy_series(BY_ID["us-m2"], [(date(2025, 10, 1), 22400.0), (date(2026, 10, 1), 23532.8)], NOW)
    assert s.last == pytest.approx(5.06, abs=5e-3)
    assert (s.unit, s.frequency) == ("percent", "monthly")


def test_sahm_rule_is_published_value():
    s = economy_series(BY_ID["us-sahm"], monthly(date(2026, 10, 1), [0.30, 0.37]), NOW)
    assert (s.last, s.unit) == (0.37, "points")
    assert s.change == pytest.approx(0.07)


def test_nfci_weekly():
    # Scénario « NFCI » : période = date d'observation, précédente = semaine d'avant, un an = 52 semaines plus tôt.
    obs = [(date(2025, 11, 21), -0.50), (date(2025, 11, 28), -0.520), (date(2026, 11, 20), -0.421),
           (date(2026, 11, 27), -0.407)]
    s = economy_series(BY_ID["us-nfci"], obs, NOW)
    assert (s.last, s.period, s.unit, s.frequency) == (-0.407, date(2026, 11, 27), "index", "weekly")
    assert (s.previous, s.previous_period) == (-0.421, date(2026, 11, 20))
    assert s.change == pytest.approx(0.014)
    assert s.year_ago == -0.520


def test_weekly_history_is_two_years():
    obs = [(date(2026, 11, 27) - timedelta(weeks=k), float(k)) for k in range(150, -1, -1)]
    s = economy_series(BY_ID["us-nfci"], obs, NOW)
    assert len(s.history) == 105  # 731 jours : 104 semaines et l'observation de fin
    assert s.history[-1].date == date(2026, 11, 27)


def test_net_liquidity_weekly():
    # Scénario « Calcul hebdomadaire » : millions − millions − milliards, en milliards.
    d = date(2026, 12, 2)
    fetched = {
        "WALCL": [(d - timedelta(weeks=1), 6_750_000.0), (d, 6_737_773.0)],
        "WTREGEN": [(d - timedelta(weeks=1), 900_000.0), (d, 962_700.0)],
        "RRPONTSYD": [(d - timedelta(days=8), 5.0), (d - timedelta(days=1), 1.2), (d, 0.94)],
    }
    s = economy_series(BY_ID["fed-net-liquidity"], economy_observations(BY_ID["fed-net-liquidity"], fetched), NOW)
    assert s.last == pytest.approx(5774.133) and s.period == d and s.unit == "billions"
    # Semaine précédente : reverse repo au plus tard ce jour-là (5,0, la veille n'existe pas encore).
    assert s.previous == pytest.approx(6_750 - 900 - 5.0)
    assert s.change == pytest.approx(5774.133 - 5845.0)


def test_net_liquidity_skips_dates_without_treasury_or_repo():
    balance = [(date(2026, 11, 18), 7_000_000.0), (date(2026, 11, 25), 7_000_000.0), (date(2026, 12, 2), 7_000_000.0)]
    treasury = [(date(2026, 11, 18), 800_000.0), (date(2026, 12, 2), 800_000.0)]
    rrp = [(date(2026, 11, 20), 1.0)]
    assert net_liquidity(balance, treasury, rrp) == [(date(2026, 12, 2), pytest.approx(6199.0))]


def daily_steps(start: date, steps: list[tuple[int, float]]) -> list[tuple[date, float]]:
    """Série quotidienne : chaque palier `(jours, niveau)` dure `jours` jours."""
    out, d = [], start
    for days, level in steps:
        for _ in range(days):
            out.append((d, level))
            d += timedelta(days=1)
    return out


def test_fed_funds_cut():
    # Scénario « Baisse des Fed funds » : 4,25 % → 4,00 % le 29/10/2026.
    obs = daily_steps(date(2024, 6, 1), [(515, 4.50), (365, 4.25)])
    obs += daily_steps(date(2026, 10, 29), [(33, 4.00)])  # jusqu'au 30/11/2026
    s = economy_series(BY_ID["fed-funds"], obs, NOW)
    assert (s.last, s.previous, s.period) == (4.00, 4.25, date(2026, 10, 29))
    assert s.change == pytest.approx(-25.0)
    assert s.previous_period == date(2025, 10, 29)
    assert s.year_ago == 4.25  # au 30/11/2025
    assert len(s.history) == 24
    assert s.history[-1].date == date(2026, 11, 30) and s.history[-2].date == date(2026, 10, 31)


def test_policy_rate_never_changed():
    obs = daily_steps(date(2026, 1, 1), [(30, 2.0)])
    s = economy_series(BY_ID["ecb-deposit"], obs, NOW)
    assert s.period == date(2026, 1, 1)
    assert s.previous is None and s.change is None and s.previous_period is None


def test_empty_series_raises():
    with pytest.raises(NoObservationError):
        economy_series(BY_ID["us-cpi"], [(date(2026, 10, 1), 1.0)], NOW)  # pas d'année de référence
    with pytest.raises(NoObservationError):
        economy_series(BY_ID["fed-funds"], [], NOW)


def test_identity_economy():
    s = identity_economy(BY_ID["ea-hicp"])
    assert s.data_status == "unavailable" and s.zone == "ea" and s.last is None


# --- Fixtures réelles -------------------------------------------------------------

def test_real_fixtures_are_plausible():
    cpi = economy_series(BY_ID["us-cpi"], fixture("CPIAUCSL"), NOW)
    # Octobre 2025 n'a pas été publié (FRED : valeur vide) : le glissement d'octobre 2026 est incalculable,
    # le dernier glissement connu est celui de septembre 2026.
    assert -5 < cpi.last < 15 and cpi.period == date(2026, 9, 1)
    payrolls = economy_series(BY_ID["us-payrolls"], fixture("PAYEMS"), NOW)
    assert payrolls.last == pytest.approx(165.0)
    unemployment = economy_series(BY_ID["us-unemployment"], fixture("UNRATE"), NOW)
    assert unemployment.last == 4.1 and len(unemployment.history) == 23  # 24 mois, dont octobre 2025 manquant
    assert unemployment.year_ago is None  # octobre 2025 manquant
    gdp = economy_series(BY_ID["us-gdp"], fixture("A191RL1Q225SBEA"), NOW)
    assert gdp.period == date(2026, 7, 1) and gdp.last == 4.3 and len(gdp.history) == 8
    fed = economy_series(BY_ID["fed-funds"], fixture("DFEDTARU"), NOW)
    assert fed.last == 4.0 and fed.previous is not None and fed.period <= date(2026, 11, 30)
