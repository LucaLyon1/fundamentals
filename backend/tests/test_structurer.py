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


# --- Non-régression des mécanismes existants (change add-product-families, tâche 1.1) ------------

GOLDEN = {  # (coupon au pair, participation, perte, rappel, durée de vie, protection franchie, P50), 2 000 trajectoires
    "phoenix": ({"archetype": "autocall_phoenix"},
                (14.510582338703914, None, 22.4, 58.0, 1.685, 22.4, 107.25529116935196)),
    "athena": ({"archetype": "athena", "autocall_step_down_pct": 5, "autocall_step_down_frequency": "annual"},
               (30.590738240721084, None, 28.05, 36.65, 2.3985, 28.05, 100.0)),
    "brc_eu": ({"archetype": "barrier_reverse_convertible"},
               (6.762297590043258, None, 7.15, None, 1.0, 7.15, 106.76229759004326)),
    "brc_am": ({"archetype": "barrier_reverse_convertible", "barrier_observation": "american",
                "observation_frequency": "monthly"},
               (8.66528375526857, None, 12.3, None, 1.0, 12.3, 108.66528375526858)),
    "note": ({"archetype": "capital_protected_note", "capital_protection_floor_pct": 95},
             (None, 322.1004576907382, 79.8, None, 5.0, None, 95.0)),
}


@pytest.mark.parametrize("name", GOLDEN)
def test_mecanismes_existants_inchanges(name):
    params, expected = GOLDEN[name]
    s = structure(terms(**params), MARKET, paths=2000).stats
    got = (s.fair_coupon_pct, s.fair_participation_pct, s.loss_probability, s.early_recall_probability,
           s.expected_life_years, s.protection_breach_probability, s.repayment_p50)
    assert [None if v is None else pytest.approx(v, rel=1e-9) for v in expected] == list(got)


# --- Nouveaux mécanismes (spec product-mechanisms) ------------------------------------------------

def test_shark_fin_par_defaut_et_champs_sans_objet():
    t = terms(archetype="shark_fin", protection_barrier_pct=60, coupon_rate_annual_pct=8)
    assert (t.maturity_months, t.capital_protection_floor_pct, t.knock_out_barrier_pct, t.barrier_observation,
            t.rebate_pct) == (24, 100, 140, "european", 2)
    assert t.observation_frequency is None and t.protection_barrier_pct is None and t.coupon_rate_annual_pct is None
    assert t.cap_pct is None and t.bonus_level_pct is None and observation_months(t) == [24]


def test_certificats_par_defaut_et_cap_ramene_au_bonus():
    d = terms(archetype="discount_certificate")
    assert (d.maturity_months, d.cap_pct, d.protection_barrier_pct) == (12, 100, None)
    b, notes = resolve_terms(ProductParams(archetype="bonus_certificate", cap_pct=110), 3)
    assert (b.maturity_months, b.protection_barrier_pct, b.barrier_observation, b.bonus_level_pct) == (
        24, 70, "american", 115)
    assert b.cap_pct == 115 and "cap ramené au bonus" in notes
    assert resolve_terms(ProductParams(archetype="discount_certificate", maturity_months=20), 1)[0].maturity_months == 20


def test_barriere_continue_sans_frequence_suivie_chaque_semaine():
    # « Observation à l'échéance seulement » : 104 sous-pas pour un bonus de 24 mois, minimum et maximum suivis.
    bonus = terms(1, archetype="bonus_certificate")
    sim = simulate_paths(bonus, SINGLE, paths=4000)
    assert sim.levels.shape == (4000, 1) and sim.min_levels is not None and sim.max_levels is None
    # Touchée en cours de vie mais finie au-dessus : seule une barrière suivie pas à pas le voit.
    assert (sim.touched & (sim.levels[:, -1] >= 0.7)).any()
    shark = terms(1, archetype="shark_fin", barrier_observation="american")
    up = simulate_paths(shark, SINGLE, paths=4000)
    assert up.max_levels is not None and ((up.max_levels[:, -1] >= 1.3) & (up.levels[:, -1] < 1.3)).any()
    assert not up.touched.any()  # pas de barrière basse
    assert simulate_paths(terms(1, archetype="shark_fin"), SINGLE, paths=10).max_levels is None


def maturity_paths(*finals: float, touched: list[bool] | None = None, maxima: list[float] | None = None) -> Paths:
    levels = np.array([[f] for f in finals])
    return Paths(levels=levels, touched=np.array(touched if touched is not None else [False] * len(finals)),
                 max_levels=None if maxima is None else np.array([[m] for m in maxima]))


# Shark fin des scénarios de la spec, indépendant des défauts.
SHARK = {"archetype": "shark_fin", "maturity_months": 36, "knock_out_barrier_pct": 130, "rebate_pct": 5}


def test_paiements_du_shark_fin():
    # Scénarios « Barrière non touchée », « Barrière touchée » et « Barrière continue touchée puis retombée ».
    t = terms(**SHARK)
    flows = cashflows(t, maturity_paths(1.25, 1.40, 0.80), 0.0)
    assert list(flows.redemption + 80 * flows.unit) == pytest.approx([120, 105, 100])
    assert list(flows.knocked_out) == [False, True, False]
    am = terms(**SHARK, barrier_observation="american")
    flows = cashflows(am, maturity_paths(1.10, 1.10, maxima=[1.35, 1.20]), 0.0)
    assert list(flows.redemption + 80 * flows.unit) == pytest.approx([105, 108])
    assert list(flows.life) == [3.0, 3.0] and not flows.breached.any()


def test_paiements_du_discount_et_du_bonus():
    discount = cashflows(terms(archetype="discount_certificate"), maturity_paths(1.15, 0.70), 0.0)
    assert list(discount.redemption) == pytest.approx([100, 70]) and not discount.unit.any()
    bonus = terms(archetype="bonus_certificate")  # barrière 70 % continue, bonus 115 %, cap 130 %
    flows = cashflows(bonus, maturity_paths(0.90, 1.45, 1.10, 0.50, touched=[False, False, True, True]), 0.0)
    assert list(flows.redemption) == pytest.approx([115, 130, 110, 50])
    assert list(flows.breached) == [False, False, True, True]
    european = terms(archetype="bonus_certificate", barrier_observation="european")
    flows = cashflows(european, maturity_paths(0.75, 0.65), 0.0)
    assert list(flows.redemption) == pytest.approx([115, 65])


def test_prix_juste_du_discount_face_a_black_scholes():
    # PV(min(S_T, K)) = S0·e^(−qT) − Call(K) : le moteur doit le retrouver à 3 erreurs-types près.
    from math import erf, exp, log, sqrt
    t = terms(1, archetype="discount_certificate")  # 12 mois, cap 100 %
    flows = cashflows(t, simulate_paths(t, SINGLE), SINGLE.rate)
    s = stats(t, flows, _fair(flows))
    vol, q, r, k = 0.25, 0.02, 0.03, 1.0
    d1 = (log(1 / k) + (r - q + vol ** 2 / 2)) / vol
    n = lambda x: (1 + erf(x / sqrt(2))) / 2  # noqa: E731
    call = exp(-q) * n(d1) - k * exp(-r) * n(d1 - vol)
    expected = 100 * (exp(-q) - call)
    error = flows.redemption_pv.std() / sqrt(len(flows.redemption_pv))
    assert abs(s.fair_price_pct - expected) < 3 * error
    assert s.fair_coupon_pct is None and s.fair_participation_pct is None and not s.no_fair_value
    assert s.coupon_ratio is None and s.protection_breach_probability is None and s.early_recall_probability is None


def test_shark_fin_egal_a_la_note_hors_desactivation():
    # Mêmes trajectoires : sans désactivation, le shark fin paie comme la note ; désactivé, plancher plus rebate.
    note_t = terms(archetype="capital_protected_note", maturity_months=36)
    shark_t = terms(archetype="shark_fin", maturity_months=36, knock_out_barrier_pct=150, rebate_pct=5)
    sim = simulate_paths(shark_t, MARKET, paths=2000)
    note, shark = cashflows(note_t, sim, MARKET.rate), cashflows(shark_t, sim, MARKET.rate)
    ko = shark.knocked_out
    assert 0 < ko.mean() < 0.5
    assert (shark.unit[~ko] == note.unit[~ko]).all() and (shark.unit[ko] == 0).all()
    assert (shark.redemption[ko] == 105).all() and (shark.redemption[~ko] == 100).all()
    s = stats(shark_t, shark, _fair(shark))
    assert s.knock_out_probability == pytest.approx(ko.mean() * 100) and s.fair_coupon_pct is None
    assert s.fair_participation_pct > stats(note_t, note, _fair(note)).fair_participation_pct


def test_perte_des_certificats_pour_100_investis():
    # « Discount remboursé sous son prix » : prix juste 92 %, remboursement 87,4 % → 95 pour 100 investis.
    t = terms(archetype="discount_certificate")
    flows = cashflows(t, maturity_paths(0.874, 0.966), 0.0)
    s = stats(t, flows, _fair(flows))
    assert s.fair_price_pct == pytest.approx(92)
    assert s.loss_probability == 50 and s.mean_loss_pct == pytest.approx(5)
    assert (s.repayment_p10, s.repayment_p90) == (pytest.approx(96), pytest.approx(104))


def test_prime_du_bonus_gardee():
    # Un bonus peut valoir plus que le nominal : son prix juste reste affiché.
    t = terms(archetype="bonus_certificate")
    flows = cashflows(t, maturity_paths(1.10, 1.20), 0.0)
    assert stats(t, flows, _fair(flows)).fair_price_pct == pytest.approx(117.5)


def test_payoff_des_nouveaux_mecanismes():
    shark = terms(**SHARK)
    assert payoff_point(shark, 0, 80, 25).redemption == pytest.approx(120)
    assert payoff_point(shark, 0, 80, 40).redemption == pytest.approx(105)
    assert payoff_point(shark, 0, 80, 40).redemption_touched is None
    am = terms(**SHARK, barrier_observation="american")
    assert payoff_point(am, 0, 80, 10).redemption_touched == pytest.approx(105)
    bonus = terms(archetype="bonus_certificate")
    assert [payoff_point(bonus, 0, None, p).redemption for p in (-10, 45, -40)] == pytest.approx([115, 130, 60])
    assert payoff_point(bonus, 0, None, -10).redemption_touched == pytest.approx(90)
    discount = terms(archetype="discount_certificate")
    assert [payoff_point(discount, 0, None, p).redemption for p in (15, -30)] == pytest.approx([100, 70])
    assert len(structure(terms(archetype="bonus_certificate"), MARKET, paths=500).payoff) == len(payoff(bonus, 0, None))


def test_perte_en_capital_participation_et_stress():
    note = structure(terms(1, archetype="capital_protected_note", capital_protection_floor_pct=95), SINGLE, paths=1000)
    assert 0 < note.stats.loss_probability < 100
    assert note.stress[0].loss_probability == pytest.approx(note.stats.loss_probability)
    assert note.stress[3].loss_probability > note.stress[0].loss_probability  # choc -20 % augmente la perte
    shark = structure(terms(1, archetype="shark_fin", capital_protection_floor_pct=90, rebate_pct=2), SINGLE, paths=1000)
    assert 0 < shark.stats.loss_probability < 100
    disc = structure(terms(1, archetype="discount_certificate"), SINGLE, paths=1000)
    assert disc.stress[0].loss_probability == pytest.approx(disc.stats.loss_probability)


def test_degressivite_bornee_a_zero():
    t = terms(1, archetype="autocall_phoenix", observation_frequency="monthly", maturity_months=24,
              autocall_barrier_pct=100, autocall_step_down_pct=10)
    barriers = autocall_barriers(t)
    assert barriers[10] == 0.0 and barriers[-2] == 0.0 and all(b >= 0 for b in barriers[:-1])


def test_panier_sans_une_valeur_sur_les_memes_tirages():
    # Apport d'une valeur (spec basket-contribution) : `drop` calcule le panier sans elle, avec les mêmes tirages.
    from app.structurer import MarketInputs, ProductParams, resolve_terms, simulate_paths
    terms, _ = resolve_terms(ProductParams(barrier_observation="american"), 2)
    market = MarketInputs(tickers=["A", "B"], vols=[0.2, 0.3], correlation=[[1, 0.5], [0.5, 1]], dividends=[0.0, 0.0],
                          rate=0.02)
    full = simulate_paths(terms, market, keep_assets=True, paths=500)
    alone = simulate_paths(terms, market, drop=1, paths=500)
    assert np.allclose(alone.levels, full.asset_levels[:, :, 0])
    assert (alone.min_levels >= full.min_levels - 1e-12).all()  # sans la valeur B, le minimum du worst-of ne baisse pas
