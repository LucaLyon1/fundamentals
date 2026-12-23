"""Optimiseur d'un produit (spec product-optimizer) : l'IA traduit l'objectif écrit par le structureur ; ce module
vérifie la traduction (paramètres permis, bornes, indicateurs) avant que `product_analytics.optimize` cherche."""
import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app.ai_clients import LLMProvider
from app.product_analytics import OptConstraint, OptMetric, optimizer_axis
from app.structurer import ARCHETYPE_LABELS, BOUNDS, FIELD_LABELS, MEASURES, ProductTerms

MAX_FREE = 3
MAX_OBJECTIVE = 500
FAIR_LABELS = {"coupon": ("coupon au pair", "% par an"), "participation": ("participation au pair", "%"),
               "price": ("prix juste", "% du nominal")}
METRIC_LABELS = {"loss_probability": ("probabilité de perte en capital", "%, de 0 à 100"),
                 "early_recall_probability": ("probabilité de rappel anticipé", "%, de 0 à 100"),
                 "expected_life_years": ("durée de vie espérée", "années")}


class FreeParam(BaseModel):
    param: str
    min: float | None = None
    max: float | None = None


class ObjectiveSpec(BaseModel):
    metric: str = Field(description="fair, loss_probability, early_recall_probability ou expected_life_years")
    direction: Literal["max", "min"]


class SpecConstraint(BaseModel):
    metric: str
    op: Literal["min", "max"] = Field(description="min : au moins ; max : au plus")
    value: float


class OptimizerSpec(BaseModel):
    objective: ObjectiveSpec
    free: list[FreeParam] = Field(default_factory=list, description="un à trois paramètres libres")
    constraints: list[SpecConstraint] = Field(default_factory=list)
    understood: str = Field(description="l'objectif reformulé en une phrase, en français")
    unsupported: list[str] = Field(default_factory=list, description="parties de l'objectif hors de portée")


@dataclass
class CheckedSpec:
    metric: OptMetric
    direction: Literal["max", "min"]
    axes: dict[str, list[float]]
    constraints: list[OptConstraint]
    unsupported: list[str]


def metric_labels(terms: ProductTerms) -> dict[str, tuple[str, str]]:
    """Indicateurs permis pour le mécanisme : le rappel anticipé seulement avec une barrière de rappel."""
    labels = {"fair": FAIR_LABELS[MEASURES[terms.archetype]], **METRIC_LABELS}
    if terms.autocall_barrier_pct is None:
        del labels["early_recall_probability"]
    return labels


def system_prompt(terms: ProductTerms, allowed: tuple[str, ...]) -> str:
    params = "\n".join(f"- {p} : {FIELD_LABELS[p]}, actuel {getattr(terms, p):g}, bornes {BOUNDS[p][0]:g} à "
                       f"{BOUNDS[p][1]:g} ({'mois' if p == 'maturity_months' else '%'})" for p in allowed)
    metrics = "\n".join(f"- {k} : {label} ({unit})" for k, (label, unit) in metric_labels(terms).items())
    return (
        "Tu traduis l'objectif d'un structureur pour son produit structuré en une optimisation. Tu ne calcules rien : "
        "une recherche sur le pricer trouvera les valeurs.\n"
        f"Mécanisme : {ARCHETYPE_LABELS[terms.archetype]}.\n"
        f"Paramètres que la recherche peut faire varier (param, bornes min et max dans l'unité donnée) :\n{params}\n"
        f"Indicateurs (objective.metric, constraints.metric) :\n{metrics}\n"
        "objective : l'indicateur à maximiser (max) ou minimiser (min). free : un à trois paramètres libres ; une "
        "condition sur un paramètre (« protection d'au moins 60 % ») est une borne de ce paramètre libre. "
        "constraints : conditions sur les indicateurs, op min (au moins) ou max (au plus), 10 % s'écrit 10. "
        "Ce qui ne correspond à aucun paramètre ou indicateur va dans unsupported. "
        "understood : l'objectif reformulé en une phrase courte, en français."
    )


async def translate(llm: LLMProvider, objective: str, terms: ProductTerms,
                    allowed: tuple[str, ...]) -> OptimizerSpec | str:
    """Traduction de l'IA, ou la raison de son indisponibilité."""
    if not llm.configured:
        return "clé API Anthropic absente"
    try:
        return await llm.structured("fast", system_prompt(terms, allowed),
                                    json.dumps({"objectif": objective}, ensure_ascii=False), OptimizerSpec)
    except Exception as e:  # l'optimiseur est accessoire : le produit reste modifiable à la main
        return f"la traduction a échoué ({type(e).__name__})"


def check(spec: OptimizerSpec, terms: ProductTerms, allowed: tuple[str, ...]) -> CheckedSpec | tuple[str, list[str]]:
    """Traduction vérifiée ; un élément invalide est non couvert. Rend (motif, non couvert) d'un refus."""
    labels = metric_labels(terms)
    unsupported = list(spec.unsupported)
    metric = spec.objective.metric if spec.objective.metric in labels else None
    if metric is None:
        unsupported.append(METRIC_LABELS.get(spec.objective.metric, (spec.objective.metric,))[0])
    axes: dict[str, list[float]] = {}
    for f in spec.free:
        if f.param not in allowed or f.param in axes or len(axes) == MAX_FREE:
            unsupported.append(FIELD_LABELS.get(f.param, f.param))
            continue
        lo, hi = BOUNDS[f.param]
        a, b = max(lo, f.min if f.min is not None else lo), min(hi, f.max if f.max is not None else hi)
        if a > b:
            unsupported.append(f"{FIELD_LABELS[f.param]} de {f.min:g} à {f.max:g}")
            continue
        axes[f.param] = optimizer_axis(f.param, a, b)
    constraints = []
    for c in spec.constraints:
        if c.metric in labels:
            constraints.append(OptConstraint(metric=c.metric, op=c.op, value=c.value))
        else:
            unsupported.append(f"{c.metric} {'≥' if c.op == 'min' else '≤'} {c.value:g}")
    reasons = [r for r, bad in (("objectif sans indicateur reconnu", metric is None),
                                ("aucun paramètre libre valide pour ce mécanisme", not axes)) if bad]
    if reasons:
        return " ; ".join(reasons), unsupported
    return CheckedSpec(metric=metric, direction=spec.objective.direction, axes=axes, constraints=constraints,
                       unsupported=unsupported)
