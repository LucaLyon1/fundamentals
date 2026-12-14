"""Agrégats du panier, risques du worst-of et distributions du Monte Carlo (specs product-diagnosis, -monte-carlo)."""
import pytest

from app.basket import BasketAggregates, CorrelationMatrix
from app.product_diagnosis import basket_summary, monte_carlo_figures, product_profile, worst_of_risk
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
