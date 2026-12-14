"""Moteur des produits structurés (spec product-structurer)."""
import numpy as np
import pytest

from app.structurer import (
    MarketInputs, Paths, ProductParams, _fair, autocall_barriers, cashflows, final_autocall_level, nearest_correlation,
    observation_months, payoff, payoff_point, resolve_terms, simulate_blocks, simulate_paths, stats, structure,
    term_value,
)

MARKET = MarketInputs(tickers=["A", "B", "C"], vols=[0.25, 0.30, 0.22], dividends=[0.01, 0.02, 0.03],
                      correlation=[[1, 0.6, 0.5], [0.6, 1, 0.55], [0.5, 0.55, 1]], rate=0.035)
SINGLE = MarketInputs(tickers=["A"], vols=[0.25], dividends=[0.02], correlation=[[1]], rate=0.03)


def terms(underlyings: int = 3, **params):
    return resolve_terms(ProductParams(**params), underlyings)[0]


def paths(*levels: list[float], touched: list[bool] | None = None) -> Paths:
    rows = np.array(levels, dtype=float)
    return Paths(levels=rows, touched=np.array(touched if touched is not None else [False] * len(rows)))


# --- Paramètres --------------------------------------------------------------------------

def test_phoenix_par_defaut_et_parametres_nommes():
    t = terms(archetype="autocall_phoenix")
    assert (t.maturity_months, t.observation_frequency, t.autocall_barrier_pct, t.coupon_barrier_pct,
            t.protection_barrier_pct, t.barrier_observation, t.memory_coupon) == (36, "quarterly", 100, 70, 60,
                                                                                   "european", True)
    assert t.basket_mode == "worst_of"
    assert "protection_barrier_pct" in t.defaults and "coupon_rate_annual_pct" not in t.defaults
    assert len(observation_months(t)) == 12


def test_valeur_seule_et_bornes():
    t, notes = resolve_terms(ProductParams(archetype="barrier_reverse_convertible", basket_mode="worst_of",
                                           maturity_months=200, protection_barrier_pct=50), 1)
    assert t.basket_mode == "single" and t.maturity_months == 96 and t.protection_barrier_pct == 50
    assert "protection_barrier_pct" not in t.defaults
    assert any("maturité" in n for n in notes)


def test_maturite_arrondie_aux_periodes_et_champs_sans_objet():
    t, notes = resolve_terms(ProductParams(archetype="athena", maturity_months=30), 3)
    assert t.maturity_months == 24 and any("arrondie" in n for n in notes)
    assert t.coupon_barrier_pct is None and t.memory_coupon is None
    note = terms(archetype="capital_protected_note")
    assert note.observation_frequency is None and note.capital_protection_floor_pct == 100
    assert observation_months(note) == [60]


def test_degressivite():
    t = terms(archetype="autocall_phoenix", autocall_step_down_pct=5, observation_frequency="annual")
    assert autocall_barriers(t) == [100, 95, None]


def test_degressivite_par_constat_et_annuelle():
    # Scénarios « Dégressivité par constat », « Dégressivité annuelle » et « Niveau final de l'Athena ».
    quarterly = terms(archetype="autocall_phoenix", autocall_step_down_pct=2)
    assert quarterly.autocall_step_down_frequency == "observation"
    assert autocall_barriers(quarterly)[:3] == [100, 98, 96]
    annual = terms(archetype="autocall_phoenix", autocall_step_down_pct=2, autocall_step_down_frequency="annual")
    assert autocall_barriers(annual)[:8] == [100, 100, 100, 100, 98, 98, 98, 98]
    athena = terms(archetype="athena", observation_frequency="quarterly", autocall_step_down_pct=5,
                   autocall_step_down_frequency="annual")
    assert final_autocall_level(athena) == 90
    yearly = dict(archetype="athena", autocall_step_down_pct=3, maturity_months=48)
    assert autocall_barriers(terms(**yearly)) == autocall_barriers(terms(**yearly, autocall_step_down_frequency="annual"))
    assert final_autocall_level(terms(**yearly)) == final_autocall_level(
        terms(**yearly, autocall_step_down_frequency="annual"))


def test_frequence_de_degressivite_par_defaut_nommee():
    # Scénario « Fréquence absente ».
    t = terms(archetype="autocall_phoenix", autocall_step_down_pct=2)
    assert "autocall_step_down_frequency" in t.defaults
    assert term_value("autocall_step_down_frequency", t.autocall_step_down_frequency) == "par constat"
    assert terms(archetype="barrier_reverse_convertible").autocall_step_down_frequency is None


# --- Paiements -----------------------------------------------------------------------------

def test_phoenix_rappel_coupon_et_protection():
    t = terms(archetype="autocall_phoenix", observation_frequency="annual", memory_coupon=False)
    flows = cashflows(t, paths([1.05, 1, 1], [0.8, 0.9, 0.95], [0.6, 0.5, 0.5]), rate=0.0)
    assert flows.called_at.tolist() == [0, -1, -1]
    assert flows.redemption.tolist() == [100, 100, 50]
    assert flows.unit.tolist() == [1, 3, 0]  # coupon d'un an : rappel ; trois coupons ; aucun


def test_effet_memoire():
    t = terms(archetype="autocall_phoenix", observation_frequency="annual", maturity_months=48)
    flows = cashflows(t, paths([0.65, 0.6, 0.8, 0.9]), rate=0.0)
    assert flows.coupon_paid[0].tolist() == [False, False, True, True]
    assert flows.unit.tolist() == [4]  # trois coupons à la troisième observation, puis un


def test_athena_coupons_cumules():
    t = terms(archetype="athena")
    flows = cashflows(t, paths([0.9, 1.01, 1], [0.9, 0.9, 1.0], [0.9, 0.9, 0.7]), rate=0.0)
    assert flows.called_at.tolist() == [1, -1, -1]
    assert flows.unit.tolist() == [2, 3, 0] and flows.redemption.tolist() == [100, 100, 100]


def test_brc_barriere_americaine_touchee():
    t = terms(archetype="barrier_reverse_convertible", barrier_observation="american")
    flows = cashflows(t, paths([1, 1, 1, 0.9], [1, 1, 1, 0.9], touched=[True, False]), rate=0.0)
    assert flows.redemption.tolist() == [90, 100]
    assert flows.unit.tolist() == [1, 1]  # quatre coupons trimestriels, sans condition


def test_brc_barriere_europeenne():
    t = terms(archetype="barrier_reverse_convertible")
    flows = cashflows(t, paths([0.5, 0.5, 0.5, 0.65], [1, 1, 1, 0.55]), rate=0.0)
    assert flows.redemption.tolist() == pytest.approx([100, 55])


def test_note_protegee():
    t = terms(archetype="capital_protected_note")
    flows = cashflows(t, paths([1.3], [0.5]), rate=0.0)
    assert flows.redemption.tolist() == [100, 100]
    assert flows.unit.tolist() == pytest.approx([0.3, 0])


# --- Simulation ------------------------------------------------------------------------------

def test_reproductibilite():
    t = terms(archetype="autocall_phoenix")
    a, b = structure(t, MARKET, paths=2000), structure(t, MARKET, paths=2000)
    assert a.model_dump() == b.model_dump()


def test_coupon_au_pair_ramene_le_produit_a_100():
    t = terms(archetype="autocall_phoenix")
    result = structure(t, MARKET, paths=2000)
    central = result.stress[0]
    assert central.id == "central" and central.value_pct == pytest.approx(100, abs=1e-6)
    assert 0 < result.stats.fair_coupon_pct < 50


def test_coupon_donne_et_valeur_du_produit():
    fair = structure(terms(archetype="autocall_phoenix"), MARKET, paths=2000).stats.fair_coupon_pct
    low = structure(terms(archetype="autocall_phoenix", coupon_rate_annual_pct=fair - 4), MARKET, paths=2000).stats
    assert low.reference_coupon_pct == pytest.approx(fair - 4)
    assert low.value_at_coupon_pct < 100


def test_participation_de_la_note():
    result = structure(terms(archetype="capital_protected_note"), MARKET, paths=2000)
    assert result.stats.fair_participation_pct > 0 and result.stats.fair_coupon_pct is None
    assert result.stats.loss_probability == 0
    assert result.stress[0].value_pct == pytest.approx(100, abs=1e-6)


def test_probabilites_de_rappel_totalisent_100():
    stats = structure(terms(archetype="autocall_phoenix"), MARKET, paths=2000).stats
    rows = stats.observations
    assert len(rows) == 12 and rows[-1].maturity and rows[-1].autocall_barrier_pct is None
    assert sum(r.recall_probability for r in rows) == pytest.approx(100)


def test_choc_initial_plus_risque_que_le_central():
    stress = {s.id: s for s in structure(terms(archetype="autocall_phoenix"), MARKET, paths=2000).stress}
    assert [*stress] == ["central", "vol", "correlation", "shock", "rate"]
    assert stress["shock"].loss_probability > stress["central"].loss_probability
    assert stress["shock"].value_pct < stress["central"].value_pct
    assert stress["vol"].value_pct < stress["central"].value_pct


def test_barriere_americaine_plus_souvent_franchie():
    euro = structure(terms(1, archetype="barrier_reverse_convertible"), SINGLE, paths=2000).stats
    amer = structure(terms(1, archetype="barrier_reverse_convertible", barrier_observation="american"), SINGLE,
                     paths=2000).stats
    assert amer.protection_breach_probability > euro.protection_breach_probability
    assert amer.fair_coupon_pct > euro.fair_coupon_pct


def test_worst_of_plus_cher_qu_une_valeur_seule():
    worst = simulate_paths(terms(archetype="autocall_phoenix"), MARKET, paths=2000).levels[:, -1]
    best = simulate_paths(terms(archetype="autocall_phoenix", basket_mode="best_of"), MARKET, paths=2000).levels[:, -1]
    assert np.median(worst) < np.median(best)


def test_matrice_reparee():
    fixed = nearest_correlation(np.array([[1, 0.9, -0.9], [0.9, 1, 0.9], [-0.9, 0.9, 1]]))
    assert np.allclose(np.diag(fixed), 1) and np.linalg.eigvalsh(fixed).min() > -1e-9


# --- Payoff ------------------------------------------------------------------------------------

def test_payoff_brc():
    t = terms(archetype="barrier_reverse_convertible")
    points = {p.performance: p for p in payoff(t, coupon=8.0, participation=None)}
    assert points[-40].redemption == pytest.approx(102)  # 100 % plus le dernier coupon trimestriel (8 % / 4)
    assert points[-42].redemption == pytest.approx(60)
    assert points[20].redemption == pytest.approx(102)
    assert points[-80].performance == -80 and points[60].redemption_touched is None


def test_payoff_americain_seconde_courbe():
    t = terms(archetype="barrier_reverse_convertible", barrier_observation="american")
    point = next(p for p in payoff(t, coupon=8.0, participation=None) if p.performance == -10)
    assert (point.redemption, point.redemption_touched) == pytest.approx((102, 92))


def test_point_de_payoff_identique_a_la_courbe():
    for archetype in ("autocall_phoenix", "athena", "barrier_reverse_convertible", "capital_protected_note"):
        t = terms(archetype=archetype)
        for p in payoff(t, coupon=8.0, participation=62.0):
            assert payoff_point(t, 8.0, 62.0, p.performance) == p


def test_exemple_de_perte_hors_grille_et_barriere_touchee():
    # Spec « Exemple de perte » : 10 points sous la protection, y compris pour une barrière impaire.
    assert payoff_point(terms(archetype="autocall_phoenix"), 8.0, None, -50).redemption == pytest.approx(50)
    assert payoff_point(terms(archetype="autocall_phoenix", protection_barrier_pct=65), 8.0, None,
                        -45).redemption == pytest.approx(55)
    t = terms(archetype="barrier_reverse_convertible", barrier_observation="american")
    assert payoff_point(t, 8.0, None, -50).redemption_touched == pytest.approx(52)  # 50 % plus le dernier coupon


def test_minimum_par_observation_de_la_barriere_americaine():
    t = terms(1, archetype="barrier_reverse_convertible", barrier_observation="american")
    sim = simulate_paths(t, SINGLE)
    assert sim.min_levels.shape == sim.levels.shape
    assert (np.diff(sim.min_levels, axis=1) <= 0).all()  # minimum cumulé
    assert (sim.min_levels <= sim.levels + 1e-12).all()
    assert (sim.touched == (sim.min_levels[:, -1] < 0.6)).all()  # `touched` inchangé
    assert simulate_paths(terms(archetype="autocall_phoenix"), MARKET).min_levels is None


def test_performances_par_valeur_sans_changer_le_tirage():
    t = terms(archetype="autocall_phoenix")
    plain, kept = simulate_paths(t, MARKET), simulate_paths(t, MARKET, keep_assets=True)
    assert plain.asset_levels is None and kept.asset_levels.shape == (5000, 12, 3)
    assert np.array_equal(plain.levels, kept.levels)  # tirage inchangé
    assert np.array_equal(kept.asset_levels.min(axis=2), kept.levels)  # worst-of : le minimum des valeurs


# --- Monte Carlo par blocs (spec product-monte-carlo) -----------------------------------------

def test_un_bloc_redonne_la_simulation_de_reference():
    t = terms(archetype="autocall_phoenix")
    reference = cashflows(t, simulate_paths(t, MARKET), MARKET.rate)
    run = simulate_blocks(t, MARKET, 5000)
    assert stats(t, run.flows, _fair(run.flows)) == stats(t, reference, _fair(reference))
    assert run.convergence == [(5000, _fair(reference))]


def test_blocs_reproductibles_et_convergence():
    t = terms(archetype="autocall_phoenix")
    a, b = simulate_blocks(t, MARKET, 20000), simulate_blocks(t, MARKET, 20000)
    assert stats(t, a.flows, _fair(a.flows)) == stats(t, b.flows, _fair(b.flows)) and a.sample == b.sample
    assert [n for n, _ in a.convergence] == [5000, 10000, 15000, 20000]
    assert a.convergence[-1][1] == _fair(a.flows)
    assert len(a.flows.life) == 20000
    with pytest.raises(ValueError):
        simulate_blocks(t, MARKET, 30001)


def test_echantillon_arrete_a_la_fin_de_vie():
    t = terms(archetype="autocall_phoenix")
    run = simulate_blocks(t, MARKET, 5000)
    assert len(run.sample) == 100
    assert [len(p) for p in run.sample] == run.flows.lived[:100].tolist()
    assert any(len(p) < 12 for p in run.sample)  # des trajectoires rappelées avant l'échéance
