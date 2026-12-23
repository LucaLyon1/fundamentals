"""Produits structurés (spec product-structurer) : paramètres, paiements, simulation et coupon au pair.

Module pur : il reçoit les données de marché du panier (volatilités, dividendes, corrélations, taux) et ne lit aucun
cache. La simulation est un Monte Carlo neutre au risque, corrélé par Cholesky, à graine fixe : mêmes entrées,
mêmes chiffres. Les montants sont en % du nominal, les barrières en % du niveau initial, les probabilités en %.
"""
import math
from dataclasses import dataclass, fields
from typing import Literal

import numpy as np

from app.models import ApiModel

TerminalArchetype = Literal["autocall_phoenix", "athena", "barrier_reverse_convertible", "capital_protected_note"]
Archetype = Literal[TerminalArchetype, "shark_fin", "discount_certificate", "bonus_certificate"]
BasketMode = Literal["single", "worst_of", "equally_weighted", "best_of"]
Frequency = Literal["monthly", "quarterly", "semi_annual", "annual"]
BarrierObservation = Literal["european", "american"]
StepDownFrequency = Literal["observation", "annual"]

SEED = 42
PATHS = 5_000
WEEKS_PER_YEAR = 52
FALLBACK_RATE = 3.0  # taux sans risque de repli, en %
PER_YEAR: dict[str, int] = {"monthly": 12, "quarterly": 4, "semi_annual": 2, "annual": 1}
PAYOFF_RANGE = range(-80, 61, 2)  # performance finale du panier, en %

ARCHETYPE_LABELS = {
    "autocall_phoenix": "Autocall Phoenix", "athena": "Athena",
    "barrier_reverse_convertible": "Reverse convertible à barrière", "capital_protected_note": "Note à capital protégé",
    "shark_fin": "Shark fin", "discount_certificate": "Discount", "bonus_certificate": "Bonus",
}


class TerminalProductParams(ApiModel):
    """Paramètres lus dans la demande par le modèle léger ; un champ nul prend la valeur par défaut du mécanisme.
    Le Terminal (en pause) garde ses quatre mécanismes : son schéma reste dans la taille admise par l'API."""
    archetype: TerminalArchetype | None = None
    basket_mode: BasketMode | None = None
    maturity_months: int | None = None
    observation_frequency: Frequency | None = None
    autocall_barrier_pct: float | None = None
    autocall_step_down_pct: float | None = None
    autocall_step_down_frequency: StepDownFrequency | None = None
    coupon_barrier_pct: float | None = None
    memory_coupon: bool | None = None
    protection_barrier_pct: float | None = None
    barrier_observation: BarrierObservation | None = None
    coupon_rate_annual_pct: float | None = None
    capital_protection_floor_pct: float | None = None


class ProductParams(TerminalProductParams):
    """Paramètres du formulaire du sous-onglet Produit : les sept mécanismes (spec product-mechanisms)."""
    archetype: Archetype | None = None
    cap_pct: float | None = None
    bonus_level_pct: float | None = None
    knock_out_barrier_pct: float | None = None
    rebate_pct: float | None = None
    # Dividende saisi par sous-jacent (ticker → % par an), qui remplace l'estimation (spec product-builder) ; hors des
    # `ProductTerms`, il entre dans les données de marché.
    dividends: dict[str, float] | None = None


class ProductTerms(ApiModel):
    """Paramètres complets d'un produit ; les champs sans objet pour le mécanisme sont nuls."""
    archetype: Archetype
    basket_mode: BasketMode
    maturity_months: int
    observation_frequency: Frequency | None = None  # nul : note protégée, observée à maturité seulement
    autocall_barrier_pct: float | None = None
    autocall_step_down_pct: float | None = None
    # Dégressivité « par constat » (à chaque observation) ou « annuelle » (une fois par an).
    autocall_step_down_frequency: StepDownFrequency | None = None
    coupon_barrier_pct: float | None = None
    memory_coupon: bool | None = None
    protection_barrier_pct: float | None = None
    barrier_observation: BarrierObservation | None = None
    coupon_rate_annual_pct: float | None = None  # coupon donné par l'utilisateur ; nul : coupon au pair seulement
    capital_protection_floor_pct: float | None = None
    cap_pct: float | None = None  # discount et bonus : remboursement plafonné, en % du niveau initial
    bonus_level_pct: float | None = None
    # Shark fin : barrière désactivante (observée selon `barrier_observation`) et rebate versé à l'échéance si touchée.
    knock_out_barrier_pct: float | None = None
    rebate_pct: float | None = None
    defaults: list[str] = []  # champs pris par défaut, dans l'ordre des champs


# Valeurs par défaut par mécanisme (design, décision 2). Un champ absent est sans objet pour le mécanisme.
DEFAULTS: dict[str, dict[str, object]] = {
    "autocall_phoenix": {
        "maturity_months": 36, "observation_frequency": "quarterly", "autocall_barrier_pct": 100.0,
        "autocall_step_down_pct": 0.0, "autocall_step_down_frequency": "observation", "coupon_barrier_pct": 70.0, "memory_coupon": True,
        "protection_barrier_pct": 60.0, "barrier_observation": "european"},
    "athena": {
        "maturity_months": 36, "observation_frequency": "annual", "autocall_barrier_pct": 100.0,
        "autocall_step_down_pct": 0.0, "autocall_step_down_frequency": "observation", "protection_barrier_pct": 60.0,
        "barrier_observation": "european"},
    "barrier_reverse_convertible": {
        "maturity_months": 12, "observation_frequency": "quarterly", "protection_barrier_pct": 60.0,
        "barrier_observation": "european"},
    "capital_protected_note": {"maturity_months": 60, "capital_protection_floor_pct": 100.0},
    # Change add-product-families : observés à l'échéance seulement (pas de fréquence).
    # 24 mois, désactivation à 140 % : participation proche de 100 % sur une valeur (vol. 25 %, taux 2,5 %).
    "shark_fin": {"maturity_months": 24, "capital_protection_floor_pct": 100.0, "knock_out_barrier_pct": 140.0,
                  "barrier_observation": "european", "rebate_pct": 2.0},
    "discount_certificate": {"maturity_months": 12, "cap_pct": 100.0},
    "bonus_certificate": {"maturity_months": 24, "protection_barrier_pct": 70.0, "barrier_observation": "american",
                          "bonus_level_pct": 115.0, "cap_pct": 130.0},
}
COUPON_ARCHETYPES = ("autocall_phoenix", "athena", "barrier_reverse_convertible")
# Mesure au pair de chaque mécanisme (spec product-mechanisms) : coupon annuel, participation à la hausse, ou prix juste
# (valeur actualisée du remboursement, en % du niveau initial).
Measure = Literal["coupon", "participation", "price"]
MEASURES: dict[str, Measure] = {
    **{a: "coupon" for a in COUPON_ARCHETYPES}, "capital_protected_note": "participation", "shark_fin": "participation",
    "discount_certificate": "price", "bonus_certificate": "price",
}
BOUNDS: dict[str, tuple[float, float]] = {
    "maturity_months": (12, 96), "autocall_barrier_pct": (50, 150), "autocall_step_down_pct": (0, 10),
    "coupon_barrier_pct": (10, 150), "protection_barrier_pct": (10, 100), "coupon_rate_annual_pct": (0, 50),
    "capital_protection_floor_pct": (50, 100), "cap_pct": (50, 200), "bonus_level_pct": (100, 200),
    "knock_out_barrier_pct": (101, 200), "rebate_pct": (0, 30),
}
FIELD_LABELS = {
    "basket_mode": "mode de panier", "maturity_months": "maturité", "observation_frequency": "fréquence d'observation",
    "autocall_barrier_pct": "barrière de rappel", "autocall_step_down_pct": "dégressivité",
    "autocall_step_down_frequency": "fréquence de la dégressivité", "coupon_barrier_pct": "barrière de coupon", "memory_coupon": "effet mémoire",
    "protection_barrier_pct": "barrière de protection", "barrier_observation": "observation de la barrière",
    "capital_protection_floor_pct": "plancher", "coupon_rate_annual_pct": "coupon", "cap_pct": "cap",
    "bonus_level_pct": "bonus", "knock_out_barrier_pct": "barrière désactivante", "rebate_pct": "rebate",
}


def resolve_terms(params: TerminalProductParams, underlyings: int) -> tuple[ProductTerms, list[str]]:
    """Paramètres complets : ceux de la demande, bornés, puis les défauts du mécanisme. Rend aussi les notes des
    valeurs corrigées (hors bornes, maturité arrondie à un nombre entier de périodes)."""
    archetype = params.archetype or "autocall_phoenix"
    defaults = DEFAULTS[archetype]
    notes: list[str] = []
    values: dict[str, object] = {"archetype": archetype}
    taken: list[str] = []
    if underlyings == 1:
        values["basket_mode"] = "single"
    else:
        values["basket_mode"] = params.basket_mode if params.basket_mode not in (None, "single") else "worst_of"
    if params.basket_mode is None:
        taken.append("basket_mode")
    for name in ProductParams.model_fields:
        if name in ("archetype", "basket_mode"):
            continue
        given = getattr(params, name, None)  # Terminal : sans les champs des nouveaux mécanismes
        if name == "coupon_rate_annual_pct":
            relevant = archetype in COUPON_ARCHETYPES
        else:
            relevant = name in defaults
        if not relevant:
            continue
        if given is None:
            values[name] = defaults.get(name)
            if name in defaults:
                taken.append(name)
            continue
        if name in BOUNDS:
            lo, hi = BOUNDS[name]
            bounded = min(max(given, lo), hi)
            if bounded != given:
                notes.append(f"{FIELD_LABELS[name]} : valeur retenue {term_value(name, bounded)}, dans les bornes "
                             f"de {_fmt(lo)} à {_fmt(hi)}")
            given = int(bounded) if name == "maturity_months" else float(bounded)
        values[name] = given
    frequency = values.get("observation_frequency")
    if frequency is not None:  # maturité : un nombre entier de périodes
        period = 12 // PER_YEAR[frequency]
        months = max(1, round(values["maturity_months"] / period)) * period
        if months != values["maturity_months"]:
            notes.append(f"maturité arrondie à {months} mois, un nombre entier de périodes")
            values["maturity_months"] = months
    if archetype == "autocall_phoenix" and values["coupon_barrier_pct"] > values["autocall_barrier_pct"]:
        values["coupon_barrier_pct"] = values["autocall_barrier_pct"]
        notes.append("barrière de coupon ramenée à la barrière de rappel")
    if archetype == "bonus_certificate" and values["cap_pct"] < values["bonus_level_pct"]:
        values["cap_pct"] = values["bonus_level_pct"]
        notes.append("cap ramené au bonus")
    return ProductTerms(**values, defaults=taken), notes


def _fmt(v: float) -> str:
    return f"{v:g}".replace(".", ",")


MODE_LABELS = {"single": "valeur seule", "worst_of": "worst-of", "best_of": "best-of",
               "equally_weighted": "équipondéré"}
FREQUENCY_LABELS = {"monthly": "mensuelle", "quarterly": "trimestrielle", "semi_annual": "semestrielle",
                    "annual": "annuelle"}
OBSERVATION_LABELS = {"european": "à maturité", "american": "continue"}
STEP_DOWN_FREQUENCY_LABELS = {"observation": "par constat", "annual": "annuelle"}


def term_value(name: str, value: object) -> str:
    """Valeur d'un paramètre en clair, pour les réponses et les cartes."""
    if value is None:
        return "—"
    if name == "archetype":
        return ARCHETYPE_LABELS[value]
    if name == "basket_mode":
        return MODE_LABELS[value]
    if name == "observation_frequency":
        return FREQUENCY_LABELS[value]
    if name == "barrier_observation":
        return OBSERVATION_LABELS[value]
    if name == "autocall_step_down_frequency":
        return STEP_DOWN_FREQUENCY_LABELS[value]
    if name == "memory_coupon":
        return "oui" if value else "non"
    if name == "maturity_months":
        return f"{value} mois"
    return f"{_fmt(value)} %"


def maturity_label(months: int) -> str:
    if months % 12:
        return f"{months} mois"
    years = months // 12
    return f"{years} an{'s' if years > 1 else ''}"


def term_changes(old: ProductTerms, new: ProductTerms) -> list[str]:
    """Paramètres modifiés, en clair : « barrière de protection : 60 % → 50 % »."""
    labels = {"archetype": "mécanisme", **FIELD_LABELS}
    out = []
    for name in labels:
        a, b = getattr(old, name), getattr(new, name)
        if a != b:
            out.append(f"{labels[name]} : {term_value(name, a)} → {term_value(name, b)}")
    return out


def explicit_params(terms: ProductTerms) -> ProductParams:
    """Paramètres d'un produit affiché, sans ceux pris par défaut : un ajustement les laisse suivre le mécanisme."""
    return ProductParams(**{name: getattr(terms, name) for name in ProductParams.model_fields
                            if name in ProductTerms.model_fields and name not in terms.defaults
                            and getattr(terms, name) is not None})


# --- Échéancier --------------------------------------------------------------------------

def observation_months(terms: ProductTerms) -> list[int]:
    """Mois des observations ; la dernière est la maturité."""
    if terms.observation_frequency is None:
        return [terms.maturity_months]
    period = 12 // PER_YEAR[terms.observation_frequency]
    return list(range(period, terms.maturity_months + 1, period))


def _step_downs(terms: ProductTerms, k: int, month: int) -> int:
    """Nombre de baisses de la barrière de rappel à l'observation `k` (de 0), au mois `month` : une par constat, ou une
    par année entamée après la première (le constat du mois 12 appartient encore à la première année)."""
    return (month - 1) // 12 if terms.autocall_step_down_frequency == "annual" else k


def _autocall_level(terms: ProductTerms, k: int, month: int) -> float:
    return max(0.0, terms.autocall_barrier_pct - _step_downs(terms, k, month) * (terms.autocall_step_down_pct or 0.0))


def autocall_barriers(terms: ProductTerms) -> list[float | None]:
    """Barrière de rappel de chaque observation ; nulle à maturité et pour les mécanismes sans rappel."""
    months = observation_months(terms)
    if terms.autocall_barrier_pct is None:
        return [None] * len(months)
    return [_autocall_level(terms, k, m) for k, m in enumerate(months[:-1])] + [None]


def final_autocall_level(terms: ProductTerms) -> float | None:
    """Niveau de la barrière de rappel prolongé à maturité (coupon cumulé de l'Athena)."""
    if terms.autocall_barrier_pct is None:
        return None
    months = observation_months(terms)
    return _autocall_level(terms, len(months) - 1, months[-1])


# --- Données de marché et corrélation ------------------------------------------------------

class MarketInputs(ApiModel):
    """Données de marché du produit : une entrée par sous-jacent, dans l'ordre du panier ; décimales."""
    tickers: list[str]
    vols: list[float]  # volatilités annualisées (0,25 pour 25 %)
    dividends: list[float]  # rendements du dividende (0,03 pour 3 %)
    correlation: list[list[float]]
    rate: float  # taux sans risque continu (0,04 pour 4 %)


def nearest_correlation(matrix: np.ndarray) -> np.ndarray:
    """Matrice de corrélation définie positive la plus proche : valeurs propres négatives ramenées à zéro, puis
    diagonale remise à 1 (les corrélations sont calculées paire par paire, sur des dates communes différentes)."""
    sym = (matrix + matrix.T) / 2
    values, vectors = np.linalg.eigh(sym)
    fixed = vectors @ np.diag(np.clip(values, 1e-10, None)) @ vectors.T
    scale = np.sqrt(np.diag(fixed))
    out = fixed / np.outer(scale, scale)
    np.fill_diagonal(out, 1.0)
    return out


def _cholesky(correlation: list[list[float]], shift: float = 0.0) -> np.ndarray:
    matrix = np.array(correlation, dtype=float)
    if shift:
        off = ~np.eye(len(matrix), dtype=bool)
        matrix[off] = np.clip(matrix[off] + shift, -0.95, 0.99)
    matrix = nearest_correlation(matrix)
    return np.linalg.cholesky(matrix + 1e-12 * np.eye(len(matrix)))


# --- Simulation ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Paths:
    """Performances du panier simulées : aux observations (trajectoires × observations) et barrière franchie."""
    levels: np.ndarray
    touched: np.ndarray  # minimum de la trajectoire sous la protection (barrière américaine) ; False sinon
    # Barrière américaine : minimum du panier depuis le départ, à chaque observation (trajectoires × observations).
    # Les analyses (spec product-analytics) y testent d'autres barrières et des maturités plus courtes.
    min_levels: np.ndarray | None = None
    # Performance de chaque valeur aux observations (trajectoires × observations × valeurs), sur demande
    # (`keep_assets`) : les risques du worst-of du diagnostic (spec product-diagnosis) en ont besoin.
    asset_levels: np.ndarray | None = None
    # Barrière désactivante continue (shark fin) : maximum du panier depuis le départ, à chaque observation ; None
    # sinon. Comme `min_levels`, il permet de tester d'autres barrières sur les mêmes trajectoires.
    max_levels: np.ndarray | None = None


def _aggregate(perf: np.ndarray, mode: BasketMode) -> np.ndarray:
    if mode in ("worst_of", "best_of"):
        # Colonne par colonne : même résultat que `min(axis=1)`, bien plus rapide sur des lignes de 2 à 10 valeurs.
        pick = np.minimum if mode == "worst_of" else np.maximum
        out = perf[:, 0].copy()
        for i in range(1, perf.shape[1]):
            pick(out, perf[:, i], out=out)
        return out
    if mode == "equally_weighted":
        return perf.mean(axis=1)
    return perf[:, 0]


def _basket_level(log_perf: np.ndarray, mode: BasketMode) -> np.ndarray:
    """Niveau du panier depuis les log-performances. Worst-of et best-of : l'exponentielle du minimum (du maximum),
    identique au bit près au minimum des exponentielles (fonction croissante), sans exponentier tout le panier."""
    if mode in ("worst_of", "best_of"):
        return np.exp(_aggregate(log_perf, mode))
    if mode == "single":
        return np.exp(log_perf[:, 0])
    return _aggregate(np.exp(log_perf), mode)


def simulate_paths(terms: ProductTerms, market: MarketInputs, *, seed: int = SEED, paths: int = PATHS,
                   vol_mult: float = 1.0, corr_shift: float = 0.0, rate_shift: float = 0.0,
                   shock: float = 0.0, keep_assets: bool = False, drop: int | None = None) -> Paths:
    """Trajectoires neutres au risque, pas à pas : aux observations, avec des sous-pas hebdomadaires pour une
    barrière américaine. Le tirage aléatoire ne dépend que de la graine et de la grille : les scénarios de stress
    partagent les mêmes chocs que le central. `drop` : le panier sans cette valeur, sur les mêmes tirages (apport
    d'une valeur, spec basket-contribution)."""
    months = observation_months(terms)
    n = len(market.tickers)
    vols = np.array(market.vols) * vol_mult
    drift_rate = market.rate + rate_shift - np.array(market.dividends) - vols ** 2 / 2
    chol = _cholesky(market.correlation, corr_shift)
    knock_out = terms.barrier_observation == "american" and terms.knock_out_barrier_pct is not None
    american = terms.barrier_observation == "american" and terms.protection_barrier_pct is not None or knock_out
    if not american:
        sub = 1
    elif terms.observation_frequency:
        sub = math.ceil(WEEKS_PER_YEAR / PER_YEAR[terms.observation_frequency])
    else:  # observé à l'échéance seulement : sous-pas hebdomadaires sur toute la maturité
        sub = math.ceil(WEEKS_PER_YEAR * terms.maturity_months / 12)
    rng = np.random.default_rng(seed)
    log_perf = np.full((paths, n), math.log(1 + shock))
    barrier = (terms.protection_barrier_pct or 0) / 100
    kept = [i for i in range(n) if i != drop]

    def basket(lp: np.ndarray) -> np.ndarray:
        return _basket_level(lp if drop is None else lp[:, kept], terms.basket_mode)
    running_min = basket(log_perf)
    running_max = running_min.copy()
    levels = np.empty((paths, len(months)))
    min_levels = np.empty((paths, len(months))) if american else None
    max_levels = np.empty((paths, len(months))) if knock_out else None
    asset_levels = np.empty((paths, len(months), n)) if keep_assets else None
    previous = 0
    for k, month in enumerate(months):
        dt = (month - previous) / 12 / sub
        previous = month
        for _ in range(sub):
            shocks = rng.standard_normal((paths, n)) @ chol.T
            log_perf += drift_rate * dt + vols * math.sqrt(dt) * shocks
            if american:
                level = basket(log_perf)
                running_min = np.minimum(running_min, level)
                if knock_out:
                    running_max = np.maximum(running_max, level)
        levels[:, k] = basket(log_perf)
        if american:
            min_levels[:, k] = running_min
        if knock_out:
            max_levels[:, k] = running_max
        if keep_assets:
            asset_levels[:, k, :] = np.exp(log_perf)
    touched = running_min < barrier if american else np.zeros(paths, dtype=bool)
    return Paths(levels=levels, touched=touched, min_levels=min_levels, asset_levels=asset_levels,
                 max_levels=max_levels)


@dataclass(frozen=True)
class Cashflows:
    """Flux par trajectoire : remboursement et coupons unitaires (un coupon de 1 % par an), actualisés ou non."""
    redemption_pv: np.ndarray
    unit_pv: np.ndarray  # valeur actualisée d'un coupon de 1 % par an (participation de 1 % pour la note)
    redemption: np.ndarray  # remboursement non actualisé
    unit: np.ndarray  # coupons unitaires non actualisés
    life: np.ndarray  # durée de vie, en années
    called_at: np.ndarray  # indice de l'observation du rappel ; -1 sans rappel
    coupon_paid: np.ndarray  # trajectoires × observations : coupon versé
    lived: np.ndarray  # nombre d'observations vécues
    breached: np.ndarray  # protection perdue à maturité (sans rappel) ; barrière du bonus touchée
    knocked_out: np.ndarray | None = None  # shark fin : barrière désactivante touchée ; None pour les autres
    # Coupons unitaires versés à chaque observation (trajectoires × observations) ; None quand tout est payé à
    # l'échéance. Le backtest roulé (spec product-backtest) en date les paiements.
    unit_at: np.ndarray | None = None


def cashflows(terms: ProductTerms, sim: Paths, rate: float) -> Cashflows:
    """Paiements du mécanisme (design, décision 3) sur des trajectoires simulées."""
    levels = sim.levels
    count, obs = levels.shape
    months = observation_months(terms)
    times = np.array(months) / 12
    period = times[0] if obs else 0.0
    discount = np.exp(-rate * times)
    final = levels[:, -1]
    called_at = np.full(count, -1)
    coupon_paid = np.zeros((count, obs), dtype=bool)
    unit_pv = np.zeros(count)
    unit = np.zeros(count)
    alive = np.ones(count, dtype=bool)
    barriers = autocall_barriers(terms)
    archetype = terms.archetype
    protection = (terms.protection_barrier_pct or 0) / 100

    def at_maturity(redemption: np.ndarray, unit: np.ndarray, breached: np.ndarray | None = None,
                    knocked_out: np.ndarray | None = None) -> Cashflows:
        """Mécanismes observés à l'échéance seulement : tout est payé au dernier pas."""
        return Cashflows(redemption_pv=redemption * discount[-1], unit_pv=unit * discount[-1], redemption=redemption,
                         unit=unit, life=np.full(count, times[-1]), called_at=called_at, coupon_paid=coupon_paid,
                         lived=np.ones(count, dtype=int),
                         breached=breached if breached is not None else np.zeros(count, dtype=bool),
                         knocked_out=knocked_out)

    if archetype in ("capital_protected_note", "shark_fin"):
        upside = np.maximum(final - 1, 0)
        redemption = np.full(count, terms.capital_protection_floor_pct or 100.0)
        if archetype == "capital_protected_note":
            return at_maturity(redemption, upside)
        ko_level = terms.knock_out_barrier_pct / 100
        ko = sim.max_levels[:, -1] >= ko_level if terms.barrier_observation == "american" else final >= ko_level
        return at_maturity(redemption + terms.rebate_pct * ko, np.where(ko, 0.0, upside), knocked_out=ko)

    if archetype in ("discount_certificate", "bonus_certificate"):
        cap = terms.cap_pct / 100
        if archetype == "discount_certificate":
            return at_maturity(100 * np.minimum(final, cap), np.zeros(count))
        touched = sim.touched if terms.barrier_observation == "american" else final < protection
        level = np.where(touched, final, np.maximum(final, terms.bonus_level_pct / 100))
        return at_maturity(100 * np.minimum(level, cap), np.zeros(count), breached=touched)

    missed = np.zeros(count)
    unit_at = np.zeros((count, obs))
    for k in range(obs):
        level = levels[:, k]
        call = alive & (level >= barriers[k] / 100) if barriers[k] is not None else np.zeros(count, dtype=bool)
        if archetype == "autocall_phoenix":
            paid = alive & (call | (level >= terms.coupon_barrier_pct / 100))
            coupons = np.where(paid, 1 + (missed if terms.memory_coupon else 0), 0)
            missed = np.where(paid, 0, missed + alive)
        elif archetype == "athena":
            at_maturity = k == obs - 1
            final_level = final_autocall_level(terms) / 100
            paid = call | (alive & at_maturity & (level >= final_level))
            coupons = np.where(paid, k + 1, 0)
        else:  # reverse convertible : coupon sans condition
            paid = alive.copy()
            coupons = paid.astype(float)
        coupon_paid[:, k] = paid
        unit_at[:, k] = coupons * period
        unit += coupons * period
        unit_pv += coupons * period * discount[k]
        called_at = np.where(call, k, called_at)
        alive &= ~call

    touched = sim.touched if terms.barrier_observation == "american" else final < protection
    breached = alive & touched
    redemption = np.where(breached, 100 * np.minimum(final, 1), 100.0)
    called = called_at >= 0
    index = np.where(called, called_at, obs - 1)
    return Cashflows(redemption_pv=redemption * discount[index], unit_pv=unit_pv, redemption=redemption, unit=unit,
                     life=times[index], called_at=called_at, coupon_paid=coupon_paid, lived=index + 1,
                     breached=breached, unit_at=unit_at)


# --- Résultats ---------------------------------------------------------------------------------

class ObservationRow(ApiModel):
    index: int
    month: int
    maturity: bool
    autocall_barrier_pct: float | None = None
    coupon_barrier_pct: float | None = None
    recall_probability: float | None = None  # rappel à cette date ; à maturité : probabilité d'y arriver
    coupon_probability: float | None = None


class ProductStats(ApiModel):
    fair_coupon_pct: float | None = None  # coupon annuel au pair ; nul pour la note
    fair_participation_pct: float | None = None  # participation au pair de la note et du shark fin
    fair_price_pct: float | None = None  # prix juste du discount et du bonus, en % du niveau initial
    no_fair_value: bool = False  # aucun coupon (ou participation) positif ne ramène le produit au pair
    reference_coupon_pct: float | None = None  # coupon des chiffres ci-dessous : celui de l'utilisateur, sinon au pair
    value_at_coupon_pct: float | None = None  # valeur du produit au coupon de l'utilisateur, en % du nominal
    early_recall_probability: float | None = None
    expected_life_years: float
    loss_probability: float
    mean_loss_pct: float | None = None  # perte moyenne en cas de perte, en % du nominal
    protection_breach_probability: float | None = None  # barrière de protection, ou du bonus, franchie
    knock_out_probability: float | None = None  # shark fin : barrière désactivante touchée
    coupon_ratio: float | None = None  # coupons reçus sur coupons possibles pendant la vie du produit, en %
    repayment_p10: float
    repayment_p50: float
    repayment_p90: float
    observations: list[ObservationRow]


class StressRow(ApiModel):
    id: Literal["central", "vol", "correlation", "shock", "rate"]
    label: str
    value_pct: float  # valeur du produit au coupon (ou à la participation) de référence
    early_recall_probability: float | None = None
    loss_probability: float
    expected_life_years: float


class PayoffPoint(ApiModel):
    performance: float  # performance finale du panier, en %
    redemption: float  # remboursement final, dernier coupon compris
    redemption_touched: float | None = None  # barrière américaine touchée pendant la vie du produit


class ProductResult(ApiModel):
    terms: ProductTerms
    stats: ProductStats
    stress: list[StressRow]
    payoff: list[PayoffPoint]


def _pct(mask: np.ndarray) -> float:
    return float(mask.mean() * 100)


def _fair_of(redemption_pv: np.ndarray, unit_pv: np.ndarray) -> float | None:
    unit = float(unit_pv.mean())
    if unit <= 0:
        return None
    return (100 - float(redemption_pv.mean())) / unit


def _fair(flows: Cashflows) -> float | None:
    return _fair_of(flows.redemption_pv, flows.unit_pv)


def _measure_of(terms: ProductTerms, redemption_pv: np.ndarray, unit_pv: np.ndarray) -> float | None:
    """Mesure au pair brute : le prix juste se lit directement, coupon et participation se résolvent."""
    if MEASURES[terms.archetype] == "price":
        return float(redemption_pv.mean())
    return _fair_of(redemption_pv, unit_pv)


def measure_value(terms: ProductTerms, flows: Cashflows) -> float | None:
    """Mesure au pair affichée : le prix juste, ou le coupon (la participation) s'il est positif, sinon nul."""
    value = _measure_of(terms, flows.redemption_pv, flows.unit_pv)
    if MEASURES[terms.archetype] == "price":
        return value
    return value if value is not None and value > 0 else None


def capital_repayment(terms: ProductTerms, flows: Cashflows, reference: float = 0.0,
                      price: float | None = None) -> np.ndarray:
    """Montant retenu pour mesurer la perte en capital (en % du montant investi) : hors coupons pour les produits à
    coupon, participation comprise pour les notes protégées et shark fin, et ramené à 100 investis au prix juste pour
    les certificats."""
    measure = MEASURES[terms.archetype]
    if measure == "price":
        return flows.redemption * 100 / price if price and price > 0 else flows.redemption
    if measure == "participation":
        return flows.redemption + reference * flows.unit
    return flows.redemption


def stats(terms: ProductTerms, flows: Cashflows, fair: float | None) -> ProductStats:
    """Indicateurs simulés au coupon de référence : celui de l'utilisateur, sinon le coupon au pair."""
    measure = MEASURES[terms.archetype]
    note = measure == "participation"
    coupon = measure == "coupon"
    price = measure_value(terms, flows) if measure == "price" else None
    positive = price is not None or fair is not None and fair > 0
    user = terms.coupon_rate_annual_pct
    reference = user if user is not None else (fair if positive and price is None else 0.0)
    if price is not None:  # certificat acheté à son prix juste : chiffres pour 100 investis
        repayment = flows.redemption * 100 / price if price > 0 else flows.redemption
    else:
        repayment = flows.redemption + reference * flows.unit
    capital = capital_repayment(terms, flows, reference, price)
    loss = capital < 100 - 1e-9
    lost = 100 - capital
    months = observation_months(terms)
    barriers = autocall_barriers(terms)
    rows = []
    for k, month in enumerate(months):
        last = k == len(months) - 1
        recall = (_pct(flows.called_at < 0) if last else _pct(flows.called_at == k)) if terms.autocall_barrier_pct \
            else None
        rows.append(ObservationRow(
            index=k + 1, month=month, maturity=last, autocall_barrier_pct=barriers[k],
            coupon_barrier_pct=terms.coupon_barrier_pct if terms.archetype == "autocall_phoenix" else None,
            recall_probability=recall,
            coupon_probability=_pct(flows.coupon_paid[:, k]) if coupon else None))
    period = months[0] / 12
    return ProductStats(
        fair_coupon_pct=fair if coupon and positive else None,
        fair_participation_pct=fair if note and positive else None,
        fair_price_pct=price,
        no_fair_value=not positive,
        reference_coupon_pct=reference if coupon else None,
        value_at_coupon_pct=(float(flows.redemption_pv.mean() + user * flows.unit_pv.mean())
                             if user is not None and coupon else None),
        early_recall_probability=_pct(flows.called_at >= 0) if terms.autocall_barrier_pct else None,
        expected_life_years=float(flows.life.mean()),
        loss_probability=_pct(loss),
        mean_loss_pct=float(lost[loss].mean()) if loss.any() else None,
        protection_breach_probability=None if terms.protection_barrier_pct is None else _pct(flows.breached),
        knock_out_probability=None if flows.knocked_out is None else _pct(flows.knocked_out),
        coupon_ratio=float(flows.unit.sum() / (flows.lived.sum() * period) * 100) if coupon else None,
        repayment_p10=float(np.percentile(repayment, 10)), repayment_p50=float(np.percentile(repayment, 50)),
        repayment_p90=float(np.percentile(repayment, 90)),
        observations=rows,
    )


def payoff_point(terms: ProductTerms, coupon: float, participation: float | None, performance: float) -> PayoffPoint:
    """Remboursement final sans rappel pour une performance finale du panier, en % (coupons mémorisés exclus)."""
    x = 1 + performance / 100
    american = terms.barrier_observation == "american"
    if terms.archetype in ("capital_protected_note", "shark_fin"):
        floor = terms.capital_protection_floor_pct or 100
        redemption = floor + (participation or 0) * max(x - 1, 0)
        if terms.archetype == "capital_protected_note":
            return PayoffPoint(performance=performance, redemption=redemption)
        knocked = floor + terms.rebate_pct
        return PayoffPoint(performance=performance,
                           redemption=knocked if x >= terms.knock_out_barrier_pct / 100 else redemption,
                           redemption_touched=knocked if american else None)
    if terms.archetype in ("discount_certificate", "bonus_certificate"):
        cap = terms.cap_pct / 100
        capped = 100 * min(x, cap)
        if terms.archetype == "discount_certificate":
            return PayoffPoint(performance=performance, redemption=capped)
        intact = 100 * min(max(x, terms.bonus_level_pct / 100), cap)
        return PayoffPoint(performance=performance,
                           redemption=intact if x >= terms.protection_barrier_pct / 100 else capped,
                           redemption_touched=capped if american else None)
    months = observation_months(terms)
    protection = (terms.protection_barrier_pct or 0) / 100
    capital = 100.0 if x >= protection else 100 * min(x, 1)
    touched = 100 * min(x, 1)
    if terms.archetype == "autocall_phoenix":
        extra = coupon * months[0] / 12 if x >= terms.coupon_barrier_pct / 100 else 0.0
    elif terms.archetype == "athena":
        extra = coupon * months[-1] / 12 if x >= final_autocall_level(terms) / 100 else 0.0
    else:
        extra = coupon * months[0] / 12
    return PayoffPoint(performance=performance, redemption=capital + extra,
                       redemption_touched=touched + extra if terms.barrier_observation == "american" else None)


def payoff(terms: ProductTerms, coupon: float, participation: float | None) -> list[PayoffPoint]:
    """Remboursement final sans rappel, pour une performance finale de −80 % à +60 % (coupons mémorisés exclus)."""
    return [payoff_point(terms, coupon, participation, step) for step in PAYOFF_RANGE]


STRESS = (
    ("central", "Central", {}),
    ("vol", "Volatilités × 1,5", {"vol_mult": 1.5}),
    ("correlation", "Corrélations − 0,2", {"corr_shift": -0.2}),
    ("shock", "Choc initial −20 %", {"shock": -0.2}),
    ("rate", "Taux − 1 point", {"rate_shift": -0.01}),
)


def structure(terms: ProductTerms, market: MarketInputs, paths: int = PATHS) -> ProductResult:
    """Simulation complète : coupon au pair, indicateurs au coupon de référence, stress et payoff à maturité."""
    central = cashflows(terms, simulate_paths(terms, market, paths=paths), market.rate)
    fair = _fair(central)
    result = stats(terms, central, fair)
    note = MEASURES[terms.archetype] == "participation"
    reference = result.fair_participation_pct if note else result.reference_coupon_pct
    reference = reference or 0.0
    central_price = result.fair_price_pct
    stress = []
    for sid, label, shift in STRESS:
        flows = central if sid == "central" else cashflows(
            terms, simulate_paths(terms, market, paths=paths, **shift), market.rate + shift.get("rate_shift", 0.0))
        capital = capital_repayment(terms, flows, reference, central_price)
        stress.append(StressRow(
            id=sid, label=label, value_pct=float(flows.redemption_pv.mean() + reference * flows.unit_pv.mean()),
            early_recall_probability=_pct(flows.called_at >= 0) if terms.autocall_barrier_pct else None,
            loss_probability=_pct(capital < 100 - 1e-9), expected_life_years=float(flows.life.mean())))
    return ProductResult(terms=terms, stats=result, stress=stress,
                         payoff=payoff(terms, 0.0 if note else reference, result.fair_participation_pct))


# --- Monte Carlo par blocs (spec product-monte-carlo) ------------------------------------------------

BLOCK = PATHS  # trajectoires par bloc : le bloc 0 est la simulation de référence
SAMPLE = 100  # trajectoires de l'échantillon, prises dans le bloc 0


@dataclass(frozen=True)
class BlockRun:
    flows: Cashflows  # flux de toutes les trajectoires, bloc après bloc
    convergence: list[tuple[int, float | None]]  # coupon au pair cumulé après chaque bloc : (trajectoires, coupon)
    sample: list[list[float]]  # niveau du panier en %, aux observations vécues, des premières trajectoires du bloc 0


def simulate_blocks(terms: ProductTerms, market: MarketInputs, paths: int) -> BlockRun:
    """Blocs de `BLOCK` trajectoires, le bloc i à la graine `SEED + i`, réduits à leurs flux avant le suivant : la
    mémoire ne dépend que d'un bloc. 5 000 trajectoires redonnent exactement la simulation de référence."""
    if paths <= 0 or paths % BLOCK:
        raise ValueError(f"un multiple de {BLOCK} trajectoires")
    blocks: list[Cashflows] = []
    convergence: list[tuple[int, float | None]] = []
    sample: list[list[float]] = []
    for i in range(paths // BLOCK):
        sim = simulate_paths(terms, market, seed=SEED + i, paths=BLOCK)
        flows = cashflows(terms, sim, market.rate)
        blocks.append(flows)
        convergence.append(((i + 1) * BLOCK, _measure_of(terms, np.concatenate([b.redemption_pv for b in blocks]),
                                                         np.concatenate([b.unit_pv for b in blocks]))))
        if i == 0:
            sample = [(sim.levels[p, :flows.lived[p]] * 100).tolist() for p in range(min(SAMPLE, BLOCK))]
    merged = Cashflows(**{f.name: None if getattr(blocks[0], f.name) is None
                          else np.concatenate([getattr(b, f.name) for b in blocks]) for f in fields(Cashflows)})
    return BlockRun(flows=merged, convergence=convergence, sample=sample)
