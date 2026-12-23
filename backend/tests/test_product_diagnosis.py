"""Agrégats du panier, risques du worst-of et distributions du Monte Carlo (specs product-diagnosis, -monte-carlo)."""
import pytest

from app.basket import BasketAggregates, CorrelationMatrix
import numpy as np

from app.product_diagnosis import benchmark, basket_summary, monte_carlo_figures, product_profile, worst_of_risk
from app.structurer import (
    MarketInputs, ProductParams, _fair, cashflows, observation_months, resolve_terms, simulate_blocks, simulate_paths,
    stats,
)

CORR = [[1, 0.5, 0.5], [0.5, 1, 0.5], [0.5, 0.5, 1]]


def market(vols: list[float]) -> MarketInputs:
    return MarketInputs(tickers=["A", "B", "C"], vols=vols, dividends=[0.0] * 3, correlation=CORR, rate=0.03)


def terms(**params):
    return resolve_terms(ProductParams(archetype="autocall_phoenix", **params), 3)[0]


def aggregates(mean_correlation: float | None) -> BasketAggregates:
    return BasketAggregates(count=1, currencies=["EUR"], multi_currency=False, mean_vol252=25.0, basket_vol252=None,
                            mean_correlation=mean_correlation, least_correlated=None, most_correlated=None,
                            mean_dividend_yield=None, next_earnings=None, solid_count=0, fragile_count=0)


def risk(vols: list[float], **params):
    t = terms(**params)
    sim = simulate_paths(t, market(vols), keep_assets=True)
    flows = cashflows(t, sim, 0.03)
    return worst_of_risk(t, ["A", "B", "C"], sim, flows, stats(t, flows, _fair(flows)).loss_probability)


# --- Panier -------------------------------------------------------------------------------

def test_potentiel_sur_les_valeurs_connues_et_dividende_absent_a_zero():
    # Scénario « Potentiel inconnu » : une valeur sur quatre sans objectif de cours.
    corr = CorrelationMatrix(tickers=list("ABCD"), matrix=[[1.0] * 4] * 4, method="daily", window="1 an",
                             observations=250)
    out = basket_summary(["Technology", "Technology", "Consumer Cyclical", None], [2.0, None, 1.0, 1.0],
                         [10.0, None, 20.0, 30.0], aggregates(0.4), corr)
    assert (out.mean_upside_pct, out.upside_count) == (20.0, 3)
    assert out.mean_dividend_yield == 1.0
    assert out.sectors == ["Technology", "Consumer Cyclical"]
    assert (out.mean_correlation, out.correlation_method, out.correlation_window) == (0.4, "daily", "1 an")


def test_une_seule_valeur():
    # Scénario « Un seul sous-jacent » : corrélation nulle, un secteur.
    corr = CorrelationMatrix(tickers=["A"], matrix=[[1.0]], method="daily", window="1 an", observations=None)
    out = basket_summary(["Energy"], [3.0], [None], aggregates(None), corr)
    assert out.mean_correlation is None and out.sectors == ["Energy"] and out.upside_count == 0
    assert out.mean_upside_pct is None



def test_panier_avec_un_indice():
    # Scénario « Panier avec un indice » : l'indice ne compte pas dans les secteurs.
    corr = CorrelationMatrix(tickers=["^STOXX50E", "ASML.AS"], matrix=[[1.0, 0.7], [0.7, 1.0]], method="daily",
                             window="1 an", observations=250)
    out = basket_summary([None, "Technology"], [3.1, 0.6], [None, 12.0], aggregates(0.7), corr, ["index", "stock"])
    assert (out.sectors, out.index_count) == (["Technology"], 1)
    assert out.mean_dividend_yield == pytest.approx(1.85) and (out.mean_upside_pct, out.upside_count) == (12.0, 1)

# --- Risques du worst-of ---------------------------------------------------------------------

def test_probabilites_d_etre_la_moins_performante():
    # Scénario « Valeur la plus volatile ».
    out = risk([0.45, 0.20, 0.20])
    worst = [a.worst_probability for a in out.assets]
    assert sum(worst) == pytest.approx(100)
    assert worst[0] == max(worst) and worst[0] > worst[1] + 5


def test_risque_moyen_inferieur_au_risque_du_panier():
    # Scénario « Effet du worst-of » : trois valeurs de même risque, corrélation 0,5.
    out = risk([0.25, 0.25, 0.25])
    below = [a.below_protection_probability for a in out.assets]
    assert out.mean_risk == pytest.approx(sum(below) / 3)
    assert out.worst_below_protection_probability > out.mean_risk
    assert out.loss_probability <= out.worst_below_protection_probability  # le rappel protège


def test_pas_de_risque_worst_of_hors_worst_of():
    t = terms(basket_mode="equally_weighted")
    sim = simulate_paths(t, market([0.25] * 3), keep_assets=True)
    assert worst_of_risk(t, ["A", "B", "C"], sim, cashflows(t, sim, 0.03), 0.0) is None


# --- Face à des placements simples (spec report-benchmark) ------------------------------------

def compared(n: int = 3, coupon: float | None = None, **params):
    t = resolve_terms(ProductParams(archetype="autocall_phoenix", **params), n)[0]
    m = MarketInputs(tickers=list("ABC")[:n], vols=[0.25, 0.30, 0.22][:n], dividends=[0.03, 0.0, 0.02][:n],
                     correlation=[row[:n] for row in CORR[:n]], rate=0.025)
    sim = simulate_paths(t, m, keep_assets=True)
    flows = cashflows(t, sim, m.rate)
    rate = coupon if coupon is not None else _fair(flows)
    return benchmark(t, sim, flows, m, rate), sim, flows, m, rate


def test_compte_a_terme():
    # Scénario « Compte à terme » : 2,5 % en continu, 2,53 % par an sur toutes les trajectoires.
    out = compared()[0]
    assert (out.deposit.p5, out.deposit.p50, out.deposit.p95) == pytest.approx((2.5315,) * 3, abs=1e-4)
    assert out.deposit.loss_probability == 0


def test_produit_rappele_place_au_taux_sans_risque():
    # Scénarios « Rappel anticipé » et « Perte en capital » : sur trois ans, le montant reçu au rappel est placé au
    # taux sans risque jusqu'à l'échéance ; au coupon au pair, le produit vaut 100 % du nominal.
    out, _, flows, m, rate = compared()
    held = (flows.redemption + rate * flows.unit) / 100 * np.exp(m.rate * (3 - flows.life))
    assert (flows.life == 1.0).any()
    assert out.product.loss_probability == pytest.approx((held < 1).mean() * 100)
    assert out.product.p50 == pytest.approx(np.percentile((held ** (1 / 3) - 1) * 100, 50))
    assert out.value_pct == pytest.approx(100)
    assert compared(coupon=rate + 2)[0].value_pct > 100
    assert out.product.p5 < out.product.p50 <= out.product.p95


def test_investissement_direct_a_l_echeance():
    # Dividendes réinvestis, achat équipondéré sans rééquilibrage ; en moyenne actualisée, il vaut le nominal.
    out, sim, _, m, _ = compared()
    direct = (sim.asset_levels[:, -1, :] * np.exp(np.array(m.dividends) * 3)).mean(axis=1)
    assert out.direct.p50 == pytest.approx(np.percentile((direct ** (1 / 3) - 1) * 100, 50))
    assert (direct * np.exp(-m.rate * 3)).mean() == pytest.approx(1, abs=0.02)


def test_une_seule_valeur_et_constats():
    out, sim, flows, m, rate = compared(n=1, basket_mode="single")
    direct = sim.asset_levels[:, -1, 0] * np.exp(0.03 * 3)
    product = (flows.redemption + rate * flows.unit) / 100 * np.exp(m.rate * (3 - flows.life))
    assert out.beats_direct == pytest.approx((product > direct).mean() * 100)
    assert 0 < out.beats_deposit < 100


# --- Monte Carlo ------------------------------------------------------------------------------

def test_figures_du_monte_carlo():
    # Scénarios « Quatre blocs », « Somme des barres » et « Trajectoire rappelée ».
    t = terms()
    run = simulate_blocks(t, market([0.25, 0.30, 0.22]), 20000)
    result = stats(t, run.flows, _fair(run.flows))
    out = monte_carlo_figures(run, observation_months(t), result.reference_coupon_pct)
    assert [p.paths for p in out.convergence] == [5000, 10000, 15000, 20000]
    assert out.convergence[-1].fair_coupon_pct == result.fair_coupon_pct
    assert len(out.life) == 12 and sum(b.probability for b in out.life) == pytest.approx(100)
    assert sum(b.probability for b in out.histogram) == pytest.approx(100)
    assert all(b.high - b.low == 5 and b.low % 5 == 0 for b in out.histogram)
    assert 0 < out.below_nominal_probability < 100
    called = next(i for i, p in enumerate(run.sample) if len(p) == 4 and run.flows.called_at[i] == 3)
    assert len(out.sample[called]) == 4


# --- Profil du produit (spec product-diagnosis, « Profil du produit ») ---------------------------

def levels(profile) -> dict[str, int]:
    return {f.id: f.level for f in profile.factors}


def test_bornes_des_facteurs_moderees():
    # Scénario « Bornes des facteurs ».
    assert levels(product_profile(25.0, 0.3, 25.0, worst_of=True)) == {"volatility": 1, "correlation": 1, "loss": 1}
    assert levels(product_profile(35.0, 0.6, 10.0, worst_of=True)) == {"volatility": 1, "correlation": 0, "loss": 1}
    assert levels(product_profile(24.9, 0.29, 25.1, worst_of=True)) == {"volatility": 0, "correlation": 2, "loss": 2}


def test_correlation_du_panier_equipondere():
    # Scénario « Panier équipondéré corrélé ».
    # Panier équipondéré : la corrélation forte est le risque (moins de diversification).
    assert levels(product_profile(30.0, 0.1, 5.0, worst_of=False)) == {"volatility": 1, "correlation": 0, "loss": 0}
    assert levels(product_profile(30.0, 0.6, 5.0, worst_of=False))["correlation"] == 2
    assert levels(product_profile(30.0, 0.45, 5.0, worst_of=False))["correlation"] == 1
    assert [f.id for f in product_profile(30.0, None, 5.0, worst_of=False).factors] == ["volatility", "loss"]


@pytest.mark.parametrize("vol, corr, loss, label", [
    (39.8, 0.04, 56.4, "aggressive"),  # Scénario « Worst-of volatile et peu corrélé »
    (20.0, 0.7, 6.0, "prudent"),  # Scénario « Produit prudent »
    (22.0, 0.65, 30.0, "aggressive"),  # Scénario « Perte élevée seule »
    (30.0, 0.5, 15.0, "balanced"),  # trois facteurs modérés : 3
    (30.0, 0.7, 5.0, "prudent"),  # 1
    (40.0, 0.5, 15.0, "aggressive"),  # 2 + 1 + 1 = 4
])
def test_profil(vol, corr, loss, label):
    assert product_profile(vol, corr, loss, worst_of=True).label == label
