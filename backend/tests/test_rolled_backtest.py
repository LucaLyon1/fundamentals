"""Backtest roulé (spec product-backtest) : un investissement relancé, mêmes termes, à chaque rappel ou échéance."""
from datetime import date

import numpy as np
import pytest

from app.product_analytics import rolled_backtest
from app.structurer import cashflows, simulate_paths
from tests.test_product_analytics import MARKET, business_days, terms, walk


def flat(dates, level=100.0, n=1):
    return np.full((len(dates), n), level)


def test_rappel_puis_relance_et_rendement_annualise():
    # Panier immobile à 100 : le Phoenix (rappel 100 %) est rappelé à chaque première observation trimestrielle.
    dates = business_days(date(2016, 1, 4), date(2026, 1, 2))
    t = terms(1)
    b = rolled_backtest(t, dates, flat(dates), 8.0, 5)
    assert b.start == date(2021, 1, 4)  # première séance à partir du 2 janvier 2021 (dernière séance − 5 ans)
    assert all(r.outcome in ("called", "running") for r in b.rolls) and b.rolls[0].observation == 1
    assert b.rolls[1].launch == b.rolls[0].end  # relancé à la séance même du rappel
    n = b.rolls_done
    assert b.product.final_value == pytest.approx(100 * 1.02 ** n)  # 8 % par an, 2 % par trimestre, réinvestis
    days = (b.end - b.start).days
    assert b.product.annual_return_pct == pytest.approx((1.02 ** n) ** (365.25 / days) * 100 - 100)
    assert b.product.max_drawdown_pct == 0 and b.basket.final_value == pytest.approx(100)
    assert b.called == n and b.losses == 0 and b.history_start is None
    assert rolled_backtest(t, dates, flat(dates), 8.0, 5) == b  # reproductible


def test_echeance_avec_perte_reinvestit_le_total():
    dates = business_days(date(2018, 1, 1), date(2020, 6, 30))
    closes = flat(dates)
    closes[1:] = 62.0
    t = terms(1, archetype="barrier_reverse_convertible", protection_barrier_pct=70.0)
    b = rolled_backtest(t, dates, closes, 4.0, "max")
    first = b.rolls[0]
    assert first.outcome == "loss" and first.total_pct == pytest.approx(62 + 4)
    assert first.value == pytest.approx(66)
    assert b.rolls[1].launch == first.end
    # Coupons datés : un palier par trimestre (1 % du nominal), puis le remboursement à l'échéance.
    assert [round(p.value, 6) for p in b.product_curve[:5]] == [100, 101, 102, 103, 66]


def test_barriere_americaine_touchee_puis_remontee():
    dates = business_days(date(2018, 1, 1), date(2019, 12, 31))
    closes = flat(dates)
    dip = dates.index(date(2018, 5, 15))
    closes[dip] = 58.0
    closes[dip + 1:] = 90.0
    t = terms(1, archetype="barrier_reverse_convertible", barrier_observation="american")
    first = rolled_backtest(t, dates, closes, 5.0, "max").rolls[0]
    assert first.outcome == "loss" and first.total_pct == pytest.approx(90 + 5)


def test_roll_en_cours_et_historique_plus_court_que_l_horizon():
    dates = business_days(date(2019, 1, 1), date(2024, 8, 30))
    closes = flat(dates)  # sous la barrière de rappel de 110 % : chaque Phoenix va à son échéance de 3 ans
    closes[-1] = 90.0
    b = rolled_backtest(terms(1, autocall_barrier_pct=110.0), dates, closes, 8.0, 20)
    assert b.history_start == date(2019, 1, 1) and b.start == date(2019, 1, 1)
    assert [r.outcome for r in b.rolls] == ["matured", "running"]
    running = b.rolls[-1]
    assert running.launch == b.end and running.basket_level_pct == pytest.approx(90.0)
    assert b.product_curve[-1].date == b.end and b.basket_curve[-1].date == b.end


def test_crises_traversees_et_duree_de_vie():
    # Covid : le panier tombe à 55 du 20 février au 23 mars 2020, puis reste à 90 ; barrière américaine à 60 touchée.
    dates = business_days(date(2019, 1, 1), date(2023, 12, 29))
    closes = flat(dates)
    closes[dates.index(date(2020, 2, 20)):dates.index(date(2020, 3, 23)) + 1] = 55.0
    closes[dates.index(date(2020, 3, 24)):] = 90.0
    t = terms(1, archetype="barrier_reverse_convertible", barrier_observation="american")
    b = rolled_backtest(t, dates, closes, 5.0, "max")
    assert [c.name for c in b.crises] == ["Covid-19", "Inflation et hausse des taux"]
    covid, rates = b.crises
    assert (covid.start, covid.end) == (date(2020, 2, 19), date(2020, 3, 23))
    assert covid.basket_change_pct == pytest.approx(-45)
    assert (covid.rolls, covid.losses, covid.worst_total_pct) == (1, 1, pytest.approx(95))
    # Du début de la crise (105 après le premier roll) à la fin du roll touché (105 × 95 %) ; panier de 100 à 90.
    assert covid.product_through_pct == pytest.approx(-5) and covid.basket_through_pct == pytest.approx(-10)
    assert (rates.rolls, rates.losses, rates.basket_change_pct) == (1, 0, pytest.approx(0))
    assert (b.crisis_rolls, b.crisis_losses) == (2, 1)
    assert b.average_life_years == pytest.approx(1, abs=0.02)


def test_aucun_roll_termine():
    dates = business_days(date(2023, 1, 2), date(2025, 6, 30))
    out = rolled_backtest(terms(1, autocall_barrier_pct=110.0), dates, flat(dates), 8.0, 10)
    assert isinstance(out, str) and "02/01/2023" in out and "3 ans" in out


def test_bonus_achete_au_prix_juste():
    dates = business_days(date(2018, 1, 1), date(2021, 6, 30))
    b = rolled_backtest(terms(1, archetype="bonus_certificate"), dates, flat(dates), 96.0, "max")
    assert b.rolls[0].total_pct == pytest.approx(115 * 100 / 96)
    assert len(b.product_curve) == 1 + b.rolls_done  # aucun coupon : un point par fin de roll


@pytest.mark.parametrize("params", [
    {}, {"memory_coupon": False}, {"archetype": "athena"}, {"archetype": "barrier_reverse_convertible"},
])
def test_coupons_dates_egaux_au_total_du_moteur(params):
    t = terms(3, **params)
    flows = cashflows(t, simulate_paths(t, MARKET, paths=2000), MARKET.rate)
    assert flows.unit_at.sum(axis=1) == pytest.approx(flows.unit)


def test_marche_aleatoire_courbe_coherente_avec_les_rolls():
    dates = business_days(date(2006, 1, 2), date(2026, 1, 2))
    t = terms(3, basket_mode="worst_of")
    b = rolled_backtest(t, dates, walk(len(dates)), 9.0, 20)
    done = [r for r in b.rolls if r.outcome != "running"]
    for prev, cur in zip([100.0] + [r.value for r in done], done):
        assert cur.value == pytest.approx(prev * cur.total_pct / 100)
    assert b.product.final_value == pytest.approx(done[-1].value)
    assert b.called + b.matured + b.losses == b.rolls_done == len(done)
    assert b.end == done[-1].end
