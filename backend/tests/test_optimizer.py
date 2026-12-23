"""Optimisation d'un produit (spec product-optimizer) : grille, contraintes, sélection, vérification de l'objectif."""
import pytest

from app.product_analytics import OptConstraint, optimize, optimizer_axis
from app.product_optimizer import FreeParam, ObjectiveSpec, OptimizerSpec, check
from app.structurer import structure
from tests.test_product_analytics import FLAT, MARKET, terms

PHOENIX_PARAMS = ("protection_barrier_pct", "autocall_barrier_pct", "coupon_barrier_pct", "autocall_step_down_pct",
                  "maturity_months")


def test_pas_elargi():
    # Scénario « Pas élargi ».
    assert optimizer_axis("protection_barrier_pct", 10, 100) == [10, 25, 40, 55, 70, 85, 100]
    assert optimizer_axis("protection_barrier_pct", 50, 70) == [50, 55, 60, 65, 70]
    assert optimizer_axis("maturity_months", 12, 96) == [12, 24, 36, 48, 60, 72, 84, 96]


def test_combinaison_du_produit_egale_au_diagnostic():
    # Scénario « Même chiffre que le Diagnostic ».
    t = terms(3)
    out = optimize(t, MARKET, FLAT, {"protection_barrier_pct": [60.0]}, "fair", "max", [])
    s = structure(t, MARKET).stats
    assert out.best.fair_pct == out.current.fair_pct == s.fair_coupon_pct
    assert out.current.loss_probability == s.loss_probability
    assert out.current.early_recall_probability == s.early_recall_probability
    assert out.current.expected_life_years == pytest.approx(s.expected_life_years)


def test_coupon_maximal_sous_contrainte_de_perte():
    # Scénario « Coupon sous contraintes ».
    t = terms(3)
    axes = {"protection_barrier_pct": optimizer_axis("protection_barrier_pct", 50, 80)}
    loose = optimize(t, MARKET, FLAT, axes, "fair", "max", [])
    capped = optimize(t, MARKET, FLAT, axes, "fair", "max", [OptConstraint(metric="loss_probability", op="max", value=20)])
    assert loose.best.params["protection_barrier_pct"] == 80  # sans contrainte : la protection la plus haute paie le plus
    assert capped.met and capped.best.loss_probability <= 20 < loose.best.loss_probability
    assert all(a.fair_pct <= capped.best.fair_pct and a.loss_probability <= 20 for a in capped.alternatives)
    assert capped.tried == 7 and capped.feasible == len(capped.alternatives) + 1


def test_contraintes_impossibles_la_plus_proche():
    # Scénario « Perte inatteignable ».
    t = terms(3)
    axes = {"protection_barrier_pct": optimizer_axis("protection_barrier_pct", 40, 70)}
    out = optimize(t, MARKET, FLAT, axes, "fair", "max", [OptConstraint(metric="loss_probability", op="max", value=0.01)])
    assert not out.met and out.feasible == 0
    assert out.best.params["protection_barrier_pct"] == 40  # la perte la plus basse : la barrière la plus basse
    assert out.best.violation == pytest.approx(out.best.loss_probability - 0.01)


def test_maturite_et_combinaisons_impossibles():
    t = terms(3)
    axes = {"maturity_months": [24.0, 36.0], "coupon_barrier_pct": [90.0, 110.0]}  # 110 > rappel 100 : impossible
    out = optimize(t, MARKET, FLAT, axes, "loss_probability", "min", [])
    assert out.tried == 2 and {p["coupon_barrier_pct"] for p in [out.best.params]} == {90.0}


def spec(**kw):
    return OptimizerSpec(**{"objective": {"metric": "fair", "direction": "max"}, "free": [], "constraints": [],
                            "understood": "…", **kw})


def test_verification_de_l_objectif():
    t = terms(3)
    checked = check(spec(free=[FreeParam(param="protection_barrier_pct", min=60, max=120),
                               FreeParam(param="cap_pct", min=100, max=130)],
                         constraints=[{"metric": "loss_probability", "op": "max", "value": 10},
                                      {"metric": "volatility", "op": "max", "value": 20}]), t, PHOENIX_PARAMS)
    assert checked.axes == {"protection_barrier_pct": [60, 65, 70, 75, 80, 85, 90, 95, 100]}
    assert [c.metric for c in checked.constraints] == ["loss_probability"]
    assert checked.unsupported == ["cap", "volatility ≤ 20"]


def test_parametre_sans_objet_refus():
    # Scénario « Paramètre sans objet ».
    t = terms(1, archetype="barrier_reverse_convertible")
    out = check(spec(free=[FreeParam(param="coupon_barrier_pct", min=50, max=80)],
                     objective=ObjectiveSpec(metric="early_recall_probability", direction="max")), t,
                ("protection_barrier_pct", "maturity_months"))
    assert isinstance(out, tuple)
    reason, unsupported = out
    assert "aucun paramètre libre" in reason
    assert "barrière de coupon" in unsupported and "rappel anticipé" in " ".join(unsupported)
