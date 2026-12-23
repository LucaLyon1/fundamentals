"""Analyses d'un produit structuré (spec product-analytics) : grille de sensibilité, solveur, sensibilités, backtest.

Module pur : il reçoit le produit, ses données de marché, les taux par maturité et, pour le backtest, les clôtures du
panier ; il ne lit aucun cache. Il réutilise le moteur de `structurer.py` (trajectoires, paiements, coupon au pair) :
mêmes graine, trajectoires et paiements que la term sheet, donc la case du produit dans la grille, le central des
sensibilités et le coupon trouvé par le solveur égalent exactement ceux de la term sheet.
"""
import bisect
import itertools
import math
from calendar import monthrange
from datetime import date
from typing import Literal

import numpy as np

from app.models import ApiModel
from app.structurer import (
    ARCHETYPE_LABELS, BOUNDS, FIELD_LABELS, MEASURES, PATHS, PER_YEAR, Cashflows, MarketInputs, Measure, Paths,
    ProductStats, ProductTerms, _aggregate, _fair, _pct, capital_repayment, cashflows, maturity_label, measure_value,
    observation_months, simulate_paths,
)

GRID_SIZE = 5
GRID_ROW_STEP = 5.0  # points de barrière (ou de plancher) entre deux lignes
GRID_MONTH_STEP = 12  # mois entre deux colonnes
MIN_LAUNCHES = 52  # un an de lancements hebdomadaires
VOL_BUMP, DIVIDEND_BUMP, CORRELATION_BUMP = 0.02, 0.005, 0.10
MIN_VOL = 0.01

SolveParameter = Literal["protection_barrier_pct", "coupon_barrier_pct", "maturity_months", "capital_protection_floor_pct"]


def _measure(terms: ProductTerms) -> Measure:
    return MEASURES[terms.archetype]


def _positive(fair: float | None) -> float | None:
    return fair if fair is not None and fair > 0 else None


def _loss(flows: Cashflows, terms: ProductTerms | None = None) -> float:
    """Probabilité de perte en capital : hors coupons pour les produits à coupon, participation comprise pour les notes
    protégées et shark fin, et sous le prix juste pour un certificat (spec product-mechanisms)."""
    if terms is None:
        return _pct(flows.redemption < 100 - 1e-9)
    fair = measure_value(terms, flows)
    measure = MEASURES[terms.archetype]
    capital = capital_repayment(
        terms, flows,
        reference=(fair or 0.0) if measure == "participation" else 0.0,
        price=fair if measure == "price" else None,
    )
    return _pct(capital < 100 - 1e-9)


# --- Trajectoires par maturité ----------------------------------------------------------------

def _with_maturity(terms: ProductTerms, months: int) -> ProductTerms:
    return terms.model_copy(update={"maturity_months": months})


def _truncate(sim: Paths, count: int, terms: ProductTerms) -> Paths:
    """Les `count` premières observations d'une simulation plus longue : identiques au bit près à une simulation de
    `count` observations (mêmes tirages, pas à pas)."""
    levels = sim.levels[:, :count]
    if sim.min_levels is None:
        return Paths(levels=levels, touched=np.zeros(len(levels), dtype=bool))
    min_levels = sim.min_levels[:, :count]
    return Paths(levels=levels, touched=min_levels[:, -1] < (terms.protection_barrier_pct or 0) / 100,
                 min_levels=min_levels)


def paths_by_maturity(terms: ProductTerms, market: MarketInputs, rates: dict[int, float], maturities: list[int],
                      paths: int = PATHS) -> dict[int, Paths]:
    """Trajectoires de chaque maturité, chacune à son taux. Avec des observations périodiques : une simulation par
    taux distinct, à la plus longue maturité du groupe, puis tronquée. Note protégée (une seule observation, à
    maturité) : une simulation par maturité, d'un seul pas."""
    out: dict[int, Paths] = {}
    if terms.observation_frequency is None:
        for m in maturities:
            out[m] = simulate_paths(_with_maturity(terms, m), market.model_copy(update={"rate": rates[m]}), paths=paths)
        return out
    groups: dict[float, list[int]] = {}
    for m in maturities:
        groups.setdefault(rates[m], []).append(m)
    for rate, months in groups.items():
        longest = max(months)
        sim = simulate_paths(_with_maturity(terms, longest), market.model_copy(update={"rate": rate}), paths=paths)
        for m in months:
            out[m] = _truncate(sim, len(observation_months(_with_maturity(terms, m))), terms)
    return out


def _flows(terms: ProductTerms, sim: Paths, rate: float) -> Cashflows:
    """Paiements d'un produit sur des trajectoires dont la barrière américaine a pu être tracée pour une autre
    barrière : `touched` est recalculé sur le minimum cumulé."""
    if sim.min_levels is not None and terms.barrier_observation == "american":
        sim = Paths(levels=sim.levels, touched=sim.min_levels[:, -1] < (terms.protection_barrier_pct or 0) / 100,
                    min_levels=sim.min_levels, max_levels=sim.max_levels)
    return cashflows(terms, sim, rate)


# --- Grille de sensibilité ---------------------------------------------------------------------

def grid_axis(center: float, step: float, lo: float, hi: float, size: int = GRID_SIZE) -> list[float]:
    """Valeurs espacées de `step`, centrées sur `center`, puis décalées d'un nombre entier de pas pour rester dans
    les bornes : la valeur du produit reste dans l'axe."""
    values = [center + (k - size // 2) * step for k in range(size)]
    if values[0] < lo:
        shift = math.ceil((lo - values[0]) / step - 1e-9) * step
    elif values[-1] > hi:
        shift = -math.ceil((values[-1] - hi) / step - 1e-9) * step
    else:
        shift = 0.0
    return [v + shift for v in values]


class GridCell(ApiModel):
    fair_pct: float | None = None  # coupon (ou participation) au pair ; nul sans valeur positive
    loss_probability: float


class PricingGrid(ApiModel):
    """Coupon au pair et probabilité de perte : lignes × colonnes (barrière ou plancher × maturité)."""
    measure: Measure
    row_param: Literal["protection_barrier_pct", "capital_protection_floor_pct"]
    rows: list[float]
    maturities: list[int]
    cells: list[list[GridCell]]  # une liste par ligne, une cellule par maturité
    product_row: float
    product_maturity: int


def _row_param(terms: ProductTerms) -> Literal["protection_barrier_pct", "capital_protection_floor_pct"]:
    return "capital_protection_floor_pct" if terms.archetype == "capital_protected_note" else "protection_barrier_pct"


def pricing_grid(terms: ProductTerms, market: MarketInputs, rates: dict[int, float], paths: int = PATHS) -> PricingGrid:
    param = _row_param(terms)
    g = sensitivity_grid(terms, market, rates, param, "maturity_months", paths)
    cells = [[GridCell(fair_pct=c.fair_pct, loss_probability=c.loss_probability or 0.0) for c in line] for line in g.cells]
    return PricingGrid(measure=_measure(terms), row_param=param, rows=g.rows, maturities=[int(m) for m in g.columns],
                       cells=cells, product_row=g.product_row, product_maturity=terms.maturity_months)


# --- Matrice de sensibilité (spec product-sensitivity) --------------------------------------------

GridAxis = Literal["protection_barrier_pct", "coupon_barrier_pct", "autocall_barrier_pct", "autocall_step_down_pct",
                   "maturity_months", "capital_protection_floor_pct", "cap_pct", "bonus_level_pct",
                   "knock_out_barrier_pct", "rebate_pct", "vol"]
AXIS_STEPS = {"protection_barrier_pct": 5.0, "coupon_barrier_pct": 5.0, "autocall_barrier_pct": 5.0,
              "autocall_step_down_pct": 1.0, "maturity_months": 12.0, "capital_protection_floor_pct": 5.0,
              "cap_pct": 5.0, "bonus_level_pct": 5.0, "knock_out_barrier_pct": 5.0, "rebate_pct": 1.0}
VOL_SHIFTS = [-4.0, -2.0, 0.0, 2.0, 4.0]  # points de volatilité, sur tous les sous-jacents à la fois
IMPOSSIBLE_COUPON_BARRIER = "combinaison impossible : barrière de coupon au-dessus de la barrière de rappel"
IMPOSSIBLE_CAP = "combinaison impossible : cap sous le bonus"


class SensitivityCell(ApiModel):
    fair_pct: float | None = None  # mesure au pair (coupon, participation, prix) ; nul sans valeur ou si impossible
    loss_probability: float | None = None
    reason: str | None = None  # motif d'une combinaison impossible


class SensitivityGrid(ApiModel):
    """Coupon au pair et probabilité de perte : lignes × colonnes, deux axes au choix."""
    row: GridAxis
    column: GridAxis
    rows: list[float]
    columns: list[float]  # décalages en points pour la volatilité
    cells: list[list[SensitivityCell]]  # une liste par ligne, une cellule par colonne
    product_row: float
    product_column: float


def _axis_values(terms: ProductTerms, axis: GridAxis) -> list[float]:
    if axis == "vol":
        return VOL_SHIFTS
    return grid_axis(_axis_value(terms, axis), AXIS_STEPS[axis], *BOUNDS[axis])


def _axis_value(terms: ProductTerms, axis: GridAxis) -> float:
    return 0.0 if axis == "vol" else float(getattr(terms, axis) or 0.0)


def sensitivity_grid(terms: ProductTerms, market: MarketInputs, rates: dict[int, float], row: GridAxis,
                     column: GridAxis, paths: int = PATHS) -> SensitivityGrid:
    """Mêmes tirages pour toutes les cases ; la case du produit égale la term sheet au bit près. Une maturité en axe
    prend le taux de chaque maturité ; sinon, le taux du produit."""
    rows, columns = _axis_values(terms, row), _axis_values(terms, column)
    by_maturity = "maturity_months" in (row, column)
    maturities = sorted({int(m) for m in (rows if row == "maturity_months" else columns)}) if by_maturity \
        else [terms.maturity_months]
    shifts = rows if row == "vol" else columns if column == "vol" else [0.0]
    sims: dict[tuple[float, int], Paths] = {}
    for shift in shifts:
        shifted = market if shift == 0 else _bumped(market, vols=[max(v + shift / 100, MIN_VOL) for v in market.vols])
        if by_maturity:
            for m, sim in paths_by_maturity(terms, shifted, rates, maturities, paths).items():
                sims[(shift, m)] = sim
        else:
            sims[(shift, terms.maturity_months)] = simulate_paths(terms, shifted, paths=paths)
    cells = []
    for r in rows:
        line = []
        for c in columns:
            update = {axis: (int(v) if axis == "maturity_months" else v)
                      for axis, v in ((row, r), (column, c)) if axis != "vol"}
            t = terms.model_copy(update=update)
            shift = r if row == "vol" else c if column == "vol" else 0.0
            if t.coupon_barrier_pct is not None and t.autocall_barrier_pct is not None \
                    and t.coupon_barrier_pct > t.autocall_barrier_pct:
                line.append(SensitivityCell(reason=IMPOSSIBLE_COUPON_BARRIER))
                continue
            if t.bonus_level_pct is not None and t.cap_pct < t.bonus_level_pct:
                line.append(SensitivityCell(reason=IMPOSSIBLE_CAP))
                continue
            flows = _flows(t, sims[(shift, t.maturity_months)], rates[t.maturity_months] if by_maturity else market.rate)
            line.append(SensitivityCell(fair_pct=measure_value(t, flows), loss_probability=_loss(flows, t)))
        cells.append(line)
    return SensitivityGrid(row=row, column=column, rows=rows, columns=columns, cells=cells,
                           product_row=_axis_value(terms, row), product_column=_axis_value(terms, column))


# --- Solveur -------------------------------------------------------------------------------------

SOLVABLE: dict[str, tuple[str, ...]] = {
    "protection_barrier_pct": ("autocall_phoenix", "athena", "barrier_reverse_convertible"),
    "coupon_barrier_pct": ("autocall_phoenix",),
    "maturity_months": ("autocall_phoenix", "athena", "barrier_reverse_convertible", "capital_protected_note"),
    "capital_protection_floor_pct": ("capital_protected_note",),
}


class SolveResult(ApiModel):
    """Résolution : valeur la plus protectrice qui atteint la cible, sinon le meilleur résultat possible."""
    parameter: SolveParameter
    target_pct: float
    measure: Measure
    value: float | None = None  # valeur trouvée ; nulle si la cible est hors d'atteinte
    fair_pct: float | None = None  # coupon (ou participation) au pair à la valeur trouvée
    best_value: float | None = None  # hors d'atteinte : valeur qui donne le meilleur résultat
    best_fair_pct: float | None = None
    low: float  # bornes balayées
    high: float


def default_parameter(terms: ProductTerms) -> SolveParameter:
    return _row_param(terms)


def solve_refusal(terms: ProductTerms, parameter: SolveParameter) -> str | None:
    """Motif du refus d'un paramètre sans objet pour le mécanisme ; None s'il est résoluble."""
    if terms.archetype in SOLVABLE[parameter]:
        return None
    return f"le mécanisme {ARCHETYPE_LABELS[terms.archetype]} n'a pas de {FIELD_LABELS[parameter]}"


def _candidates(terms: ProductTerms, parameter: SolveParameter) -> list[float]:
    """Valeurs balayées, de la plus protectrice à la moins protectrice."""
    if parameter == "maturity_months":
        period = 12 // PER_YEAR[terms.observation_frequency] if terms.observation_frequency else 12
        lo, hi = BOUNDS["maturity_months"]
        return [float(m) for m in range(int(lo), int(hi) + 1) if m % period == 0]
    lo, hi = BOUNDS[parameter]
    if parameter == "coupon_barrier_pct":
        hi = min(hi, terms.autocall_barrier_pct)
    values = [float(v) for v in range(math.ceil(lo), math.floor(hi) + 1)]
    return values[::-1] if parameter == "capital_protection_floor_pct" else values  # plancher : le plus haut d'abord


def solve(terms: ProductTerms, market: MarketInputs, rates: dict[int, float], parameter: SolveParameter,
          target: float, paths: int = PATHS) -> SolveResult:
    """Balaye toutes les valeurs candidates sur les mêmes trajectoires (paramètre résoluble : voir `solve_refusal`)."""
    candidates = _candidates(terms, parameter)
    fairs: list[float | None] = []
    if parameter == "maturity_months":
        sims = paths_by_maturity(terms, market, rates, [int(m) for m in candidates], paths)
        for m in candidates:
            fairs.append(_positive(_fair(_flows(_with_maturity(terms, int(m)), sims[int(m)], rates[int(m)]))))
    else:
        sim = simulate_paths(terms, market, paths=paths)
        for v in candidates:
            fairs.append(_positive(_fair(_flows(terms.model_copy(update={parameter: v}), sim, market.rate))))
    out = SolveResult(parameter=parameter, target_pct=target, measure=_measure(terms), low=min(candidates),
                      high=max(candidates))
    for v, fair in zip(candidates, fairs):
        if fair is not None and fair >= target - 1e-9:
            return out.model_copy(update={"value": v, "fair_pct": fair})
    reached = [(fair, v) for v, fair in zip(candidates, fairs) if fair is not None]
    if reached:
        best_fair, best_value = max(reached)
        out = out.model_copy(update={"best_value": best_value, "best_fair_pct": best_fair})
    return out


# --- Sensibilités ----------------------------------------------------------------------------------

SensitivityId = Literal["correlation_down", "correlation_up", "vol_down", "vol_up", "dividend_down", "dividend_up"]
SHOCKS: tuple[tuple[SensitivityId, str], ...] = (
    ("correlation_down", "Corrélations − 10 points"), ("correlation_up", "Corrélations + 10 points"),
    ("vol_down", "Volatilités − 2 points"), ("vol_up", "Volatilités + 2 points"),
    ("dividend_down", "Dividendes − 0,5 point"), ("dividend_up", "Dividendes + 0,5 point"),
)


class SensitivityRow(ApiModel):
    id: SensitivityId
    label: str
    fair_pct: float | None = None
    fair_change: float | None = None  # écart au central, en points
    value_pct: float  # valeur au coupon (ou à la participation) de référence, en % du nominal
    value_change: float


class UnderlyingSensitivity(ApiModel):
    ticker: str
    fair_change: float | None = None  # écart de coupon (ou de participation) pour +2 points de volatilité


class Sensitivities(ApiModel):
    measure: Measure
    reference_pct: float  # coupon (ou participation) de référence des valeurs
    central_fair_pct: float | None = None
    central_value_pct: float
    rows: list[SensitivityRow]
    underlyings: list[UnderlyingSensitivity] = []  # triés par écart décroissant en valeur absolue ; vide seul
    driver: str | None = None  # sous-jacent qui fait le prix


def _bumped(market: MarketInputs, vols: list[float] | None = None, dividends: list[float] | None = None) -> MarketInputs:
    return market.model_copy(update={k: v for k, v in (("vols", vols), ("dividends", dividends)) if v is not None})


def sensitivities(terms: ProductTerms, market: MarketInputs, reference: float, paths: int = PATHS) -> Sensitivities:
    """Chocs de marché et volatilité de chaque sous-jacent, avec les mêmes tirages que le central."""
    def run(m: MarketInputs, corr_shift: float = 0.0) -> tuple[float | None, float]:
        flows = cashflows(terms, simulate_paths(terms, m, paths=paths, corr_shift=corr_shift), m.rate)
        return _positive(_fair(flows)), float(flows.redemption_pv.mean() + reference * flows.unit_pv.mean())

    def diff(a: float | None, b: float | None) -> float | None:
        return None if a is None or b is None else a - b

    central_fair, central_value = run(market)
    vols, divs = market.vols, market.dividends
    shocked = {
        "correlation_down": run(market, -CORRELATION_BUMP), "correlation_up": run(market, CORRELATION_BUMP),
        "vol_down": run(_bumped(market, vols=[max(v - VOL_BUMP, MIN_VOL) for v in vols])),
        "vol_up": run(_bumped(market, vols=[v + VOL_BUMP for v in vols])),
        "dividend_down": run(_bumped(market, dividends=[max(d - DIVIDEND_BUMP, 0.0) for d in divs])),
        "dividend_up": run(_bumped(market, dividends=[d + DIVIDEND_BUMP for d in divs])),
    }
    rows = [SensitivityRow(id=sid, label=label, fair_pct=shocked[sid][0], fair_change=diff(shocked[sid][0], central_fair),
                           value_pct=shocked[sid][1], value_change=shocked[sid][1] - central_value)
            for sid, label in SHOCKS]
    underlyings: list[UnderlyingSensitivity] = []
    if len(market.tickers) > 1:
        for i, ticker in enumerate(market.tickers):
            bumped = [v + VOL_BUMP if j == i else v for j, v in enumerate(vols)]
            underlyings.append(UnderlyingSensitivity(ticker=ticker, fair_change=diff(run(_bumped(market, vols=bumped))[0],
                                                                                      central_fair)))
        underlyings.sort(key=lambda u: -abs(u.fair_change) if u.fair_change is not None else math.inf)
    driver = underlyings[0].ticker if underlyings and underlyings[0].fair_change is not None else None
    return Sensitivities(measure=_measure(terms), reference_pct=reference, central_fair_pct=central_fair,
                         central_value_pct=central_value, rows=rows, underlyings=underlyings, driver=driver)


# --- Backtest ------------------------------------------------------------------------------------------

Outcome = Literal["called", "matured", "loss"]


class BacktestPoint(ApiModel):
    launch: date
    total_pct: float  # total remboursé, coupons compris, en % du nominal
    outcome: Outcome


class BacktestObservation(ApiModel):
    index: int
    month: int
    maturity: bool
    frequency: float | None = None  # rappel à cette date ; à maturité : part des lancements qui y arrivent


class BacktestComparison(ApiModel):
    early_recall_simulated: float | None = None
    early_recall_historical: float | None = None
    loss_simulated: float
    loss_historical: float
    life_simulated: float
    life_historical: float


class Backtest(ApiModel):
    reference_pct: float  # coupon (ou participation) appliqué à tous les lancements
    measure: Measure
    launches: int
    first_launch: date
    last_launch: date
    observations: list[BacktestObservation]
    early_recall_frequency: float | None = None
    maturity_frequency: float
    loss_frequency: float
    mean_loss_pct: float | None = None
    worst_total_pct: float
    worst_launch: date
    mean_life_years: float
    mean_annual_return_pct: float  # moyenne de (total − 100) / durée de vie, simple
    comparison: BacktestComparison
    points: list[BacktestPoint]


def add_months(d: date, months: int) -> date:
    years, month = divmod(d.month - 1 + months, 12)
    year = d.year + years
    return date(year, month + 1, min(d.day, monthrange(year, month + 1)[1]))


def launch_schedule(dates: list[date], months: list[int]) -> tuple[list[int], list[np.ndarray]]:
    """Lancements (première séance de chaque semaine ISO) dont la maturité est échue à la dernière séance, et, pour
    chacun, l'indice de ses observations : première séance à partir du lancement plus `k` périodes calendaires."""
    days = np.array(dates, dtype="datetime64[D]")
    launches, schedule = [], []
    for i in range(len(dates)):
        if i > 0 and dates[i].isocalendar()[:2] == dates[i - 1].isocalendar()[:2]:
            continue
        targets = np.array([add_months(dates[i], m) for m in months], dtype="datetime64[D]")
        if targets[-1] > days[-1]:
            break  # maturité après la dernière clôture : ce lancement et les suivants sont exclus
        launches.append(i)
        schedule.append(np.searchsorted(days, targets, side="left"))
    return launches, schedule


def launch_paths(terms: ProductTerms, closes: np.ndarray, idx: np.ndarray, obs: np.ndarray) -> Paths:
    """Trajectoires réelles de lancements : départ à la séance `idx[n]`, observations aux séances `obs[n]`
    (lancements × observations). Barrière américaine et désactivante testées sur chaque séance du lancement."""
    initial = closes[idx]  # lancements × sous-jacents
    levels = np.stack([_aggregate(closes[obs[:, k]] / initial, terms.basket_mode) for k in range(obs.shape[1])], axis=1)
    touched = np.zeros(len(idx), dtype=bool)
    if terms.barrier_observation == "american" and terms.protection_barrier_pct is not None:
        barrier = terms.protection_barrier_pct / 100
        for n, (start, end) in enumerate(zip(idx, obs[:, -1])):
            touched[n] = _aggregate(closes[start + 1:end + 1] / closes[start], terms.basket_mode).min() < barrier
    max_levels = None
    if terms.barrier_observation == "american" and terms.knock_out_barrier_pct is not None:
        max_levels = np.array(
            [[_aggregate(closes[start + 1:end + 1] / closes[start], terms.basket_mode).max()]
             for start, end in zip(idx, obs[:, -1])],
            dtype=float,
        )
    return Paths(levels=levels, touched=touched, max_levels=max_levels)


def backtest(terms: ProductTerms, dates: list[date], closes: np.ndarray, reference: float,
             simulated: ProductStats) -> Backtest | str:
    """Le produit relancé à la première séance commune de chaque semaine, sur les clôtures réelles (séances ×
    sous-jacents, séances communes seulement). Rend le motif d'un refus sous `MIN_LAUNCHES` lancements."""
    months = observation_months(terms)
    launches, schedule = launch_schedule(dates, months)
    if len(launches) < MIN_LAUNCHES:
        return (f"historique commun trop court pour le backtest : {len(launches)} lancement"
                f"{'s' if len(launches) > 1 else ''} pour une maturité de {maturity_label(terms.maturity_months)}, "
                f"{MIN_LAUNCHES} au moins")
    flows = cashflows(terms, launch_paths(terms, closes, np.array(launches), np.array(schedule)), 0.0)
    price = reference if MEASURES[terms.archetype] == "price" else None
    total = flows.redemption * 100 / price if price and price > 0 else flows.redemption + reference * flows.unit
    capital = capital_repayment(terms, flows, reference, price)
    loss = capital < 100 - 1e-9
    called = flows.called_at >= 0
    autocall = terms.autocall_barrier_pct is not None
    rows = []
    for k, month in enumerate(months):
        last = k == len(months) - 1
        frequency = (_pct(~called) if last else _pct(flows.called_at == k)) if autocall else None
        rows.append(BacktestObservation(index=k + 1, month=month, maturity=last, frequency=frequency))
    worst = int(np.argmin(total))
    launch_dates = [dates[i] for i in launches]
    outcomes: list[Outcome] = ["called" if c else ("loss" if lo else "matured") for c, lo in zip(called, loss)]
    early = _pct(called) if autocall else None
    return Backtest(
        reference_pct=reference, measure=_measure(terms), launches=len(launches), first_launch=launch_dates[0],
        last_launch=launch_dates[-1], observations=rows, early_recall_frequency=early,
        maturity_frequency=_pct(~called), loss_frequency=_pct(loss),
        mean_loss_pct=float((100 - capital[loss]).mean()) if loss.any() else None,
        worst_total_pct=float(total[worst]), worst_launch=launch_dates[worst],
        mean_life_years=float(flows.life.mean()),
        mean_annual_return_pct=float(((total - 100) / flows.life).mean()),
        comparison=BacktestComparison(
            early_recall_simulated=simulated.early_recall_probability, early_recall_historical=early,
            loss_simulated=simulated.loss_probability, loss_historical=_pct(loss),
            life_simulated=simulated.expected_life_years, life_historical=float(flows.life.mean())),
        points=[BacktestPoint(launch=d, total_pct=float(t), outcome=o) for d, t, o in zip(launch_dates, total, outcomes)],
    )


# --- Backtest roulé (spec product-backtest) ------------------------------------------------------

Horizon = Literal[5, 10, 20, "max"]
RollOutcome = Literal["called", "matured", "loss", "running"]


class Roll(ApiModel):
    launch: date
    outcome: RollOutcome
    observation: int | None = None  # rappel : numéro de l'observation (à partir de 1)
    end: date | None = None
    life_years: float | None = None
    total_pct: float | None = None  # total remboursé, coupons compris, en % du nominal (ou du prix payé)
    value: float | None = None  # valeur du produit roulé à la fin du roll, base 100
    basket_level_pct: float | None = None  # roll en cours : niveau du panier à la dernière séance


class CurvePoint(ApiModel):
    date: date
    value: float


class SideStats(ApiModel):
    final_value: float
    annual_return_pct: float
    max_drawdown_pct: float  # pire baisse depuis un plus haut, négative ou nulle


# Crises marquées sur le backtest : du plus haut au plus bas du S&P 500, repère commun à tous les paniers.
CRISES = [
    ("Bulle internet", date(2000, 3, 24), date(2002, 10, 9)),
    ("Crise financière", date(2007, 10, 9), date(2009, 3, 9)),
    ("Crise de la dette européenne", date(2011, 4, 29), date(2011, 10, 3)),
    ("Covid-19", date(2020, 2, 19), date(2020, 3, 23)),
    ("Inflation et hausse des taux", date(2022, 1, 3), date(2022, 10, 12)),
]


class Crisis(ApiModel):
    name: str
    start: date  # bornée à la fenêtre du backtest
    end: date
    basket_change_pct: float  # panier détenu, du début à la fin de la crise
    rolls: int  # rolls en vie pendant la crise
    losses: int
    worst_total_pct: float | None = None  # pire total remboursé parmi ces rolls terminés
    # Du début de la crise à la fin du dernier de ces rolls : produit roulé et panier détenu ; None si un roll court encore.
    product_through_pct: float | None = None
    basket_through_pct: float | None = None


class RolledBacktest(ApiModel):
    reference_pct: float
    measure: Measure
    start: date
    end: date  # fin du dernier roll terminé
    history_start: date | None = None  # historique plus court que l'horizon : première séance commune
    product: SideStats
    basket: SideStats
    rolls_done: int
    called: int
    matured: int
    losses: int
    worst_launch: date
    worst_total_pct: float
    average_life_years: float  # durée de vie moyenne des rolls terminés
    crisis_rolls: int  # rolls terminés en vie pendant au moins une crise
    crisis_losses: int
    crises: list[Crisis]
    product_curve: list[CurvePoint]
    basket_curve: list[CurvePoint]
    rolls: list[Roll]


def _side(values: np.ndarray, days: int) -> SideStats:
    peak = np.maximum.accumulate(values)
    return SideStats(final_value=float(values[-1]),
                     annual_return_pct=float(((values[-1] / 100) ** (365.25 / days) - 1) * 100),
                     max_drawdown_pct=float(min((values / peak - 1).min(), 0.0) * 100))


def rolled_backtest(terms: ProductTerms, dates: list[date], closes: np.ndarray, reference: float,
                    horizon: Horizon) -> RolledBacktest | str:
    """Un investissement de 100 relancé, mêmes termes, à chaque rappel ou échéance, sur les clôtures réelles
    (séances × sous-jacents, séances communes seulement). Rend le motif d'un refus."""
    months = observation_months(terms)
    days = np.array(dates, dtype="datetime64[D]")
    target = None if horizon == "max" else add_months(dates[-1], -12 * horizon)
    i = 0 if target is None else int(np.searchsorted(days, np.datetime64(target), side="left"))
    start = i
    price = reference if MEASURES[terms.archetype] == "price" else None
    value = 100.0
    curve, rolls = [CurvePoint(date=dates[i], value=value)], []
    while True:
        targets = np.array([add_months(dates[i], m) for m in months], dtype="datetime64[D]")
        known = int((targets <= days[-1]).sum())
        # Observations après la dernière séance : remplies par la dernière clôture (design, décision 2).
        obs = np.minimum(np.searchsorted(days, targets, side="left"), len(dates) - 1)
        flows = cashflows(terms, launch_paths(terms, closes, np.array([i]), obs[None, :]), 0.0)
        called = int(flows.called_at[0])
        last = called if called >= 0 else len(months) - 1
        if last >= known:
            level = _aggregate(closes[-1:] / closes[i], terms.basket_mode)[0] * 100
            rolls.append(Roll(launch=dates[i], outcome="running", basket_level_pct=float(level)))
            break
        invested = value
        if flows.unit_at is not None:  # coupons datés, gardés en cash à 0 % jusqu'à la fin du roll
            cash = 0.0
            for k in range(last):
                if flows.unit_at[0, k] > 0:
                    cash += invested * reference * flows.unit_at[0, k] / 100
                    curve.append(CurvePoint(date=dates[obs[k]], value=invested + cash))
        redemption = float(flows.redemption[0])
        total = redemption * 100 / price if price else redemption + reference * float(flows.unit[0])
        value = invested * total / 100
        capital = capital_repayment(terms, flows, reference, price)[0]
        outcome: RollOutcome = "called" if called >= 0 else ("loss" if capital < 100 - 1e-9 else "matured")
        end = dates[obs[last]]
        curve.append(CurvePoint(date=end, value=value))
        rolls.append(Roll(launch=dates[i], outcome=outcome, observation=called + 1 if called >= 0 else None, end=end,
                          life_years=float(flows.life[0]), total_pct=total, value=value))
        i = int(obs[last])
    done = [r for r in rolls if r.outcome != "running"]
    if not done:
        return (f"historique commun trop court pour le backtest : depuis le {dates[start]:%d/%m/%Y}, aucun produit "
                f"de {maturity_label(terms.maturity_months)} n'arrive à son terme")
    stop = dates.index(done[-1].end)
    held = closes[start:stop + 1] / closes[start] * 100
    basket = held.mean(axis=1)  # panier équipondéré acheté au départ et conservé
    span = (dates[stop] - dates[start]).days
    worst = min(done, key=lambda r: r.total_pct)
    crises, exposed = _crises(dates, closes, start, curve, rolls)
    return RolledBacktest(
        reference_pct=reference, measure=_measure(terms), start=dates[start], end=dates[stop],
        history_start=dates[0] if target is not None and target < dates[0] else None,
        product=_side(np.array([p.value for p in curve]), span), basket=_side(basket, span),
        rolls_done=len(done), called=sum(r.outcome == "called" for r in done),
        matured=sum(r.outcome == "matured" for r in done), losses=sum(r.outcome == "loss" for r in done),
        worst_launch=worst.launch, worst_total_pct=worst.total_pct,
        average_life_years=float(np.mean([r.life_years for r in done])),
        crisis_rolls=sum(r.outcome != "running" for r in exposed),
        crisis_losses=sum(r.outcome == "loss" for r in exposed), crises=crises,
        product_curve=curve,
        basket_curve=[CurvePoint(date=d, value=float(v)) for d, v in zip(dates[start:stop + 1], basket)],
        rolls=rolls,
    )


def _crises(dates: list[date], closes: np.ndarray, start: int, curve: list[CurvePoint],
            rolls: list[Roll]) -> tuple[list[Crisis], list[Roll]]:
    """Crises qui recoupent la fenêtre, et rolls en vie pendant au moins l'une d'elles."""
    window = dates[start:]
    held = (closes[start:] / closes[start]).mean(axis=1)
    at = {d: k for k, d in enumerate(window)}
    out, exposed = [], {}
    for name, lo, hi in CRISES:
        if hi < window[0] or lo > window[-1]:
            continue
        a = bisect.bisect_left(window, lo)
        b = bisect.bisect_right(window, hi) - 1
        if a > b:
            continue  # aucune séance pendant la crise
        hit = [r for r in rolls if r.launch <= window[b] and (r.end is None or r.end > window[a])]
        exposed.update((r.launch, r) for r in hit)
        finished = [r for r in hit if r.outcome != "running"]
        through = product = basket = None
        if len(finished) == len(hit):
            through = finished[-1]
            before = [p.value for p in curve if p.date <= window[a]]
            product = (through.value / before[-1] - 1) * 100
            basket = float(held[at[through.end]] / held[a] - 1) * 100
        out.append(Crisis(
            name=name, start=window[a], end=window[b], basket_change_pct=float(held[b] / held[a] - 1) * 100,
            rolls=len(hit), losses=sum(r.outcome == "loss" for r in hit),
            worst_total_pct=min((r.total_pct for r in finished), default=None),
            product_through_pct=product, basket_through_pct=basket))
    return out, list(exposed.values())


# --- Optimisation (spec product-optimizer) -------------------------------------------------------

OptMetric = Literal["fair", "loss_probability", "early_recall_probability", "expected_life_years"]
OPT_MAX_VALUES = 9  # valeurs au plus par paramètre libre
OPT_ALTERNATIVES = 4


class OptConstraint(ApiModel):
    metric: OptMetric
    op: Literal["min", "max"]  # au moins, au plus
    value: float


class OptPoint(ApiModel):
    params: dict[str, float]  # paramètre libre → valeur
    fair_pct: float | None = None
    loss_probability: float
    early_recall_probability: float | None = None
    expected_life_years: float
    violation: float = 0.0  # dépassement total des contraintes, en unités des indicateurs


class OptResult(ApiModel):
    current: OptPoint  # le produit actuel : les chiffres du Diagnostic
    best: OptPoint
    met: bool  # la meilleure combinaison respecte toutes les contraintes
    alternatives: list[OptPoint]
    tried: int
    feasible: int


def optimizer_axis(param: str, lo: float, hi: float) -> list[float]:
    """De `lo` à `hi` au pas de la matrice de sensibilité, multiplié jusqu'à tenir en `OPT_MAX_VALUES` valeurs."""
    step = AXIS_STEPS[param]
    count = int(math.floor((hi - lo) / step + 1e-9)) + 1
    step *= math.ceil(count / OPT_MAX_VALUES)
    return [lo + k * step for k in range(int(math.floor((hi - lo) / step + 1e-9)) + 1)]


def _opt_point(terms: ProductTerms, flows: Cashflows, params: dict[str, float]) -> OptPoint:
    return OptPoint(params=params, fair_pct=measure_value(terms, flows), loss_probability=_loss(flows, terms),
                    early_recall_probability=_pct(flows.called_at >= 0) if terms.autocall_barrier_pct else None,
                    expected_life_years=float(flows.life.mean()))


def _metric(p: OptPoint, metric: OptMetric) -> float | None:
    return p.fair_pct if metric == "fair" else getattr(p, metric)


def optimize(terms: ProductTerms, market: MarketInputs, rates: dict[int, float], axes: dict[str, list[float]],
             metric: OptMetric, direction: Literal["max", "min"], constraints: list[OptConstraint],
             paths: int = PATHS) -> OptResult:
    """Toutes les combinaisons des axes, sur les tirages de la simulation de référence (partagés par maturité, comme
    la matrice de sensibilité) ; la meilleure qui respecte les contraintes, sinon la plus proche de les respecter."""
    base = simulate_paths(terms, market, paths=paths)
    current = _opt_point(terms, _flows(terms, base, market.rate), {p: _axis_value(terms, p) for p in axes})
    by_maturity = "maturity_months" in axes
    sims = paths_by_maturity(terms, market, rates, sorted({int(m) for m in axes["maturity_months"]}), paths) \
        if by_maturity else {terms.maturity_months: base}
    points = []
    for combo in itertools.product(*axes.values()):
        params = dict(zip(axes, combo))
        t = terms.model_copy(update={p: int(v) if p == "maturity_months" else v for p, v in params.items()})
        if (t.coupon_barrier_pct is not None and t.autocall_barrier_pct is not None
                and t.coupon_barrier_pct > t.autocall_barrier_pct) or \
                (t.bonus_level_pct is not None and t.cap_pct < t.bonus_level_pct):
            continue  # combinaison impossible
        rate = rates[t.maturity_months] if by_maturity else market.rate
        points.append(_opt_point(t, _flows(t, sims[t.maturity_months], rate), params))

    def violation(p: OptPoint) -> float:
        total = 0.0
        for c in constraints:
            v = _metric(p, c.metric)
            if v is None:
                return math.inf
            total += max(c.value - v, 0.0) if c.op == "min" else max(v - c.value, 0.0)
        return total

    def distance(p: OptPoint) -> float:  # à égalité, le plus proche du produit actuel, en pas de la grille
        return sum(abs(v - current.params[k]) / AXIS_STEPS[k] for k, v in p.params.items())

    sign = -1 if direction == "max" else 1
    ranked = [p.model_copy(update={"violation": violation(p)}) for p in points if _metric(p, metric) is not None]
    ranked = [p for p in ranked if math.isfinite(p.violation)]
    feasible = sorted((p for p in ranked if p.violation == 0), key=lambda p: (sign * _metric(p, metric), distance(p)))
    pool = feasible or sorted(ranked, key=lambda p: (p.violation, sign * _metric(p, metric), distance(p)))
    if not pool:
        pool = [current]
    return OptResult(current=current, best=pool[0], met=bool(feasible), alternatives=pool[1:1 + OPT_ALTERNATIVES],
                     tried=len(points), feasible=len(feasible))
