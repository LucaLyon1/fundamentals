"""Analyses d'un produit structuré (spec product-analytics) : grille, solveur, sensibilités, backtest."""
from datetime import date, timedelta

import numpy as np
import pytest

from app.product_analytics import (
    IMPOSSIBLE_COUPON_BARRIER, MIN_LAUNCHES, add_months, backtest, grid_axis, launch_schedule, paths_by_maturity,
    pricing_grid, sensitivities, sensitivity_grid,
    solve, solve_refusal,
)
from app.structurer import MarketInputs, ProductParams, resolve_terms, simulate_paths, structure

MARKET = MarketInputs(tickers=["A", "B", "C"], vols=[0.25, 0.30, 0.22], dividends=[0.01, 0.02, 0.03],
                      correlation=[[1, 0.6, 0.5], [0.6, 1, 0.55], [0.5, 0.55, 1]], rate=0.035)
SINGLE = MarketInputs(tickers=["A"], vols=[0.25], dividends=[0.02], correlation=[[1]], rate=0.03)
MONTHS = range(1, 97)
FLAT = {m: MARKET.rate for m in MONTHS}
# Taux USD : Trésor 2 ans jusqu'à 42 mois, 5 ans au-delà (deux groupes de taux).
USD = {m: 0.035 if m <= 42 else 0.04 for m in MONTHS}


def terms(underlyings: int = 3, **params):
    return resolve_terms(ProductParams(**params), underlyings)[0]


def fair(t, market):
    s = structure(t, market).stats
    return s.fair_participation_pct if t.archetype == "capital_protected_note" else s.fair_coupon_pct


# --- Grille ---------------------------------------------------------------------------------

def test_axes_glissants():
    assert grid_axis(60, 5, 10, 100) == [50, 55, 60, 65, 70]
    assert grid_axis(100, 5, 10, 100) == [80, 85, 90, 95, 100]
    assert grid_axis(12, 12, 12, 96) == [12, 24, 36, 48, 60]
    assert grid_axis(18, 12, 12, 96) == [18, 30, 42, 54, 66]  # la maturité du produit reste dans l'axe


def test_grille_du_phoenix_par_defaut():
    g = pricing_grid(terms(archetype="autocall_phoenix"), MARKET, FLAT, paths=1_000)
    assert (g.rows, g.maturities, g.measure) == ([50, 55, 60, 65, 70], [12, 24, 36, 48, 60], "coupon")
    assert len(g.cells) == 5 and all(len(line) == 5 for line in g.cells)


def test_axes_decales():
    g = pricing_grid(terms(1, archetype="barrier_reverse_convertible", protection_barrier_pct=100), SINGLE,
                     {m: SINGLE.rate for m in MONTHS}, paths=1_000)
    assert (g.rows, g.maturities) == ([80, 85, 90, 95, 100], [12, 24, 36, 48, 60])


@pytest.mark.parametrize("params", [
    {"archetype": "autocall_phoenix"},
    {"archetype": "barrier_reverse_convertible", "barrier_observation": "american"},
    {"archetype": "athena", "observation_frequency": "semi_annual", "maturity_months": 18},
])
def test_case_du_produit_egale_a_la_term_sheet(params):
    t = terms(**params)
    g = pricing_grid(t, MARKET, USD)
    cell = g.cells[g.rows.index(g.product_row)][g.maturities.index(g.product_maturity)]
    assert cell.fair_pct == fair(t, MARKET)  # au bit près


def test_colonne_d_un_autre_taux_egale_a_la_term_sheet_de_cette_maturite():
    t = terms(archetype="autocall_phoenix")  # 36 mois : groupe à 3,5 %
    g = pricing_grid(t, MARKET, USD)
    cell = g.cells[g.rows.index(60)][g.maturities.index(60)]
    assert cell.fair_pct == fair(t.model_copy(update={"maturity_months": 60}), MARKET.model_copy(update={"rate": 0.04}))


# --- Matrice de sensibilité (spec product-sensitivity) ----------------------------------------------

def product_cell(g):
    return g.cells[g.rows.index(g.product_row)][g.columns.index(g.product_column)]


def test_lignes_centrees_puis_decalees():
    g = sensitivity_grid(terms(archetype="autocall_phoenix", protection_barrier_pct=15), MARKET, FLAT,
                         "protection_barrier_pct", "maturity_months", paths=1_000)
    assert (g.rows, g.columns) == ([10, 15, 20, 25, 30], [12, 24, 36, 48, 60])


@pytest.mark.parametrize("row, column", [
    ("protection_barrier_pct", "coupon_barrier_pct"), ("autocall_step_down_pct", "autocall_barrier_pct"),
    ("coupon_barrier_pct", "vol"), ("vol", "maturity_months"),
])
def test_case_du_produit_egale_au_coupon_au_pair(row, column):
    t = terms(archetype="autocall_phoenix")
    g = sensitivity_grid(t, MARKET, FLAT, row, column)
    assert product_cell(g).fair_pct == fair(t, MARKET)  # au bit près


def test_axe_de_volatilite():
    t = terms(archetype="autocall_phoenix")
    g = sensitivity_grid(t, MARKET, FLAT, "protection_barrier_pct", "vol", paths=2_000)
    assert g.columns == [-4, -2, 0, 2, 4] and g.product_column == 0
    line = [c.fair_pct for c in g.cells[g.rows.index(g.product_row)]]
    assert line == sorted(line)  # plus de volatilité, coupon au pair plus haut


def test_combinaison_impossible():
    t = terms(archetype="autocall_phoenix", coupon_barrier_pct=95, autocall_barrier_pct=100)
    g = sensitivity_grid(t, MARKET, FLAT, "coupon_barrier_pct", "autocall_barrier_pct", paths=1_000)
    cell = g.cells[g.rows.index(105)][g.columns.index(90)]
    assert (cell.fair_pct, cell.loss_probability, cell.reason) == (None, None, IMPOSSIBLE_COUPON_BARRIER)
    assert product_cell(g).reason is None


def test_troncature_identique_a_une_simulation_directe():
    t = terms(1, archetype="barrier_reverse_convertible", barrier_observation="american", maturity_months=60)
    sims = paths_by_maturity(t, SINGLE, {m: SINGLE.rate for m in MONTHS}, [24, 60])
    direct = simulate_paths(t.model_copy(update={"maturity_months": 24}), SINGLE)
    assert np.array_equal(sims[24].levels, direct.levels)
    assert np.array_equal(sims[24].min_levels, direct.min_levels)
    assert np.array_equal(sims[24].touched, direct.touched)


def test_tiret_sans_participation_positive():
    negative = SINGLE.model_copy(update={"rate": -0.02})  # plancher actualisé au-dessus du nominal
    g = pricing_grid(terms(1, archetype="capital_protected_note"), negative, {m: -0.02 for m in MONTHS}, paths=1_000)
    assert g.measure == "participation" and g.rows == [80, 85, 90, 95, 100]
    assert g.cells[-1][0].fair_pct is None


# --- Solveur ----------------------------------------------------------------------------------

def test_barriere_trouvee_puis_term_sheet_au_meme_coupon():
    t = terms(archetype="autocall_phoenix")
    target = fair(t.model_copy(update={"protection_barrier_pct": 66.0}), MARKET) - 1e-6
    r = solve(t, MARKET, FLAT, "protection_barrier_pct", target)
    assert r.value is not None and r.value <= 66 and r.fair_pct >= target
    assert fair(t.model_copy(update={"protection_barrier_pct": r.value}), MARKET) == r.fair_pct
    lower = fair(t.model_copy(update={"protection_barrier_pct": r.value - 1}), MARKET)
    assert lower < target  # la plus basse qui atteint la cible


def test_maturite_qui_change_de_groupe_de_taux():
    t = terms(archetype="autocall_phoenix")
    target = fair(t.model_copy(update={"maturity_months": 60}), MARKET.model_copy(update={"rate": 0.04})) - 1e-6
    r = solve(t, MARKET, USD, "maturity_months", target)
    assert r.value is not None and r.value % 3 == 0
    m = int(r.value)
    assert fair(t.model_copy(update={"maturity_months": m}), MARKET.model_copy(update={"rate": USD[m]})) == r.fair_pct


def test_cible_hors_d_atteinte():
    r = solve(terms(archetype="autocall_phoenix"), MARKET, FLAT, "protection_barrier_pct", 99.0)
    assert r.value is None and r.best_value is not None and r.best_fair_pct < 99


def test_barriere_de_coupon_plafonnee_a_la_barriere_de_rappel():
    t = terms(archetype="autocall_phoenix", autocall_barrier_pct=80, coupon_barrier_pct=60)
    assert solve(t, MARKET, FLAT, "coupon_barrier_pct", 1.0, paths=500).high == 80


def test_plancher_de_la_note_le_plus_haut():
    t = terms(1, archetype="capital_protected_note")
    r = solve(t, SINGLE, {m: SINGLE.rate for m in MONTHS}, "capital_protection_floor_pct", 1.0, paths=1_000)
    assert r.value == 100 and r.measure == "participation"


def test_parametre_sans_objet():
    assert solve_refusal(terms(1, archetype="barrier_reverse_convertible"), "coupon_barrier_pct") == \
        "le mécanisme Reverse convertible à barrière n'a pas de barrière de coupon"
    assert solve_refusal(terms(archetype="autocall_phoenix"), "maturity_months") is None


# --- Sensibilités -------------------------------------------------------------------------------

def test_central_egal_a_la_term_sheet_et_valeur_au_pair():
    t = terms(archetype="autocall_phoenix")
    central = fair(t, MARKET)
    s = sensitivities(t, MARKET, central)
    assert s.central_fair_pct == central
    assert s.central_value_pct == pytest.approx(100, abs=1e-9)
    assert [r.id for r in s.rows] == ["correlation_down", "correlation_up", "vol_down", "vol_up", "dividend_down",
                                      "dividend_up"]


def test_correlation_plus_basse_plus_chere_pour_un_worst_of():
    t = terms(archetype="autocall_phoenix")
    s = sensitivities(t, MARKET, fair(t, MARKET), paths=2_000)
    rows = {r.id: r for r in s.rows}
    assert rows["correlation_down"].fair_change > 0 > rows["correlation_up"].fair_change
    assert rows["vol_up"].fair_change > 0


def test_sous_jacent_qui_fait_le_prix():
    market = MARKET.model_copy(update={"vols": [0.20, 0.45, 0.20],
                                       "correlation": [[1, 0.5, 0.5], [0.5, 1, 0.5], [0.5, 0.5, 1]]})
    t = terms(archetype="autocall_phoenix")
    s = sensitivities(t, market, fair(t, market), paths=2_000)
    assert s.driver == "B" and s.underlyings[0].ticker == "B"
    changes = [abs(u.fair_change) for u in s.underlyings]
    assert changes == sorted(changes, reverse=True)


def test_valeur_seule_sans_sensibilite_par_sous_jacent():
    t = terms(1, archetype="barrier_reverse_convertible")
    s = sensitivities(t, SINGLE, fair(t, SINGLE), paths=500)
    assert s.underlyings == [] and s.driver is None


# --- Backtest ------------------------------------------------------------------------------------

def business_days(start: date, end: date) -> list[date]:
    out, d = [], start
    while d <= end:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def walk(days: int, n: int = 3, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.015, (days, n)), axis=0))


def test_dates_d_observation_de_mars_2008():
    dates = business_days(date(2007, 1, 1), date(2012, 12, 31))
    months = list(range(3, 37, 3))
    launches, schedule = launch_schedule(dates, months)
    k = launches.index(dates.index(date(2008, 3, 3)))  # lundi : premier jour de sa semaine
    obs = [dates[i] for i in schedule[k]]
    assert obs[0] == date(2008, 6, 3) and obs[-1] == date(2011, 3, 3)
    assert add_months(date(2008, 1, 31), 1) == date(2008, 2, 29)
    # Lundi 25 février 2008 + 3 mois = dimanche 25 mai : première séance à partir de cette date, le lundi 26.
    k = launches.index(dates.index(date(2008, 2, 25)))
    assert dates[schedule[k][0]] == date(2008, 5, 26)


def test_lancement_trop_recent_exclu():
    dates = business_days(date(2015, 1, 1), date(2020, 6, 30))
    launches, _ = launch_schedule(dates, list(range(3, 37, 3)))
    last = dates[launches[-1]]
    assert add_months(last, 36) <= dates[-1]
    assert add_months(last + timedelta(days=7), 36) > dates[-1]


def test_barriere_americaine_franchie_en_seance():
    dates = business_days(date(2015, 1, 1), date(2018, 12, 31))
    closes = np.full((len(dates), 1), 100.0)
    dip = dates.index(date(2017, 3, 15))
    closes[dip] = 58.0
    closes[dip + 1:] = 95.0
    t = terms(1, archetype="barrier_reverse_convertible", barrier_observation="american")
    stats = structure(t, SINGLE).stats
    b = backtest(t, dates, closes, 5.0, stats)
    by_launch = {p.launch: p for p in b.points}
    hit = by_launch[date(2016, 10, 3)]  # lancé à 100, barrière touchée le 15 mars 2017, fin à 95
    assert hit.outcome == "loss" and hit.total_pct == pytest.approx(95 + 5.0)
    european = backtest(t.model_copy(update={"barrier_observation": "european"}), dates, closes, 5.0, stats)
    assert {p.launch: p for p in european.points}[date(2016, 10, 3)].total_pct == pytest.approx(105)


def test_degressivite_annuelle_dans_le_backtest():
    # Lancé à 100, la valeur tombe à 98,5 avant la première observation et y reste. Par constat (2 points), la
    # barrière de 98 % du 2e constat rappelle le produit au mois 6 ; annuelle, il faut attendre le mois 15.
    dates = business_days(date(2015, 1, 1), date(2020, 12, 31))
    closes = np.full((len(dates), 1), 100.0)
    closes[dates.index(date(2016, 10, 10)):] = 98.5
    launch = date(2016, 10, 3)
    for frequency, total in (("observation", 100 + 2 * 2.0), ("annual", 100 + 5 * 2.0)):
        t = terms(1, archetype="autocall_phoenix", autocall_step_down_pct=2, autocall_step_down_frequency=frequency)
        b = backtest(t, dates, closes, 8.0, structure(t, SINGLE).stats)
        point = {p.launch: p for p in b.points}[launch]
        assert point.outcome == "called" and point.total_pct == pytest.approx(total)


def test_frequences_et_indicateurs_du_phoenix():
    dates = business_days(date(2005, 1, 3), date(2020, 12, 31))
    t = terms(archetype="autocall_phoenix")
    b = backtest(t, dates, walk(len(dates)), 8.0, structure(t, MARKET).stats)
    assert len(b.observations) == 12
    assert sum(o.frequency for o in b.observations) == pytest.approx(100)
    assert b.maturity_frequency == b.observations[-1].frequency
    assert b.launches == len(b.points) >= MIN_LAUNCHES
    assert b.comparison.loss_historical == b.loss_frequency
    assert b.worst_total_pct == min(p.total_pct for p in b.points)
    assert backtest(t, dates, walk(len(dates)), 8.0, structure(t, MARKET).stats) == b  # reproductible


def test_motif_sous_52_lancements():
    dates = business_days(date(2015, 1, 1), date(2020, 6, 30))  # 5 ans et demi
    t = terms(archetype="autocall_phoenix", maturity_months=60)
    out = backtest(t, dates, walk(len(dates)), 8.0, structure(t, MARKET).stats)
    assert isinstance(out, str) and "maturité de 5 ans" in out and "lancements" in out


def test_grille_et_backtest_participation_et_certificats():
    # Note protégée à plancher 95 % : la case centrale de la grille reprend exactement la perte de la term sheet.
    note_t = terms(1, archetype="capital_protected_note", capital_protection_floor_pct=95)
    note_stats = structure(note_t, SINGLE).stats
    g = pricing_grid(note_t, SINGLE, {m: SINGLE.rate for m in MONTHS})
    cell = g.cells[g.rows.index(95)][g.maturities.index(60)]
    assert cell.fair_pct == note_stats.fair_participation_pct
    assert cell.loss_probability == pytest.approx(note_stats.loss_probability)
    # Backtest d'un shark fin américain et d'un discount.
    dates = business_days(date(2015, 1, 1), date(2018, 12, 31))
    closes = np.full((len(dates), 1), 100.0)
    spike = dates.index(date(2017, 3, 15))
    closes[spike] = 145.0
    closes[spike + 1:] = 110.0
    shark_t = terms(1, archetype="shark_fin", barrier_observation="american", knock_out_barrier_pct=140, rebate_pct=2)
    shark_b = backtest(shark_t, dates, closes, 100.0, structure(shark_t, SINGLE).stats)
    assert {p.launch: p for p in shark_b.points}[date(2016, 10, 3)].total_pct == pytest.approx(102.0)
    disc_t = terms(1, archetype="discount_certificate")
    disc_b = backtest(disc_t, dates, np.full((len(dates), 1), 100.0), 92.0, structure(disc_t, SINGLE).stats)
    assert disc_b.loss_frequency == 0.0 and disc_b.worst_total_pct == pytest.approx(100 * 100 / 92.0)
