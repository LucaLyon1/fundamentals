"""Diagnostic et Monte Carlo d'un produit de l'onglet Structuration (specs product-diagnosis, product-monte-carlo).

Fonctions pures : agrégats du panier (repris de `basket.py`), risques du worst-of sur la simulation de référence,
distributions du Monte Carlo par blocs. Le service du produit les assemble.
"""
import math
from collections.abc import Sequence
from typing import Literal

import numpy as np

from app.basket import BasketAggregates, CorrelationMatrix, CorrelationMethod
from app.models import ApiModel
from app.structurer import MEASURES, BlockRun, Cashflows, MarketInputs, Paths, ProductTerms, _pct

MONTE_CARLO_PATHS = (5_000, 20_000, 50_000)
HISTOGRAM_STEP = 5  # classes du total remboursé, en points du nominal


# --- Panier -----------------------------------------------------------------------------------

class BasketSummary(ApiModel):
    count: int
    mean_vol252: float | None = None  # en %
    mean_correlation: float | None = None  # nulle pour une seule valeur
    correlation_method: CorrelationMethod
    correlation_window: str  # « 1 an », « 2 ans »
    mean_dividend_yield: float  # en % ; un dividende absent compte pour 0 %
    mean_upside_pct: float | None = None  # sur les valeurs dont le potentiel est connu
    upside_count: int  # nombre de valeurs de la moyenne du potentiel
    sectors: list[str]  # secteurs distincts, dans l'ordre du panier ; un indice n'en a pas
    index_count: int = 0  # indices du panier (spec product-builder)


def basket_summary(sectors: Sequence[str | None], dividends: Sequence[float | None],
                   upsides: Sequence[float | None], aggregates: BasketAggregates,
                   correlation: CorrelationMatrix, kinds: Sequence[str] = ()) -> BasketSummary:
    """Moyennes équipondérées du panier (spec product-diagnosis, « Moyennes du panier ») ; dividendes retenus."""
    known = [u for u in upsides if u is not None]
    return BasketSummary(
        count=len(sectors), mean_vol252=aggregates.mean_vol252, mean_correlation=aggregates.mean_correlation,
        correlation_method=correlation.method, correlation_window=correlation.window,
        mean_dividend_yield=float(np.mean([d or 0.0 for d in dividends])) if dividends else 0.0,
        mean_upside_pct=float(np.mean(known)) if known else None, upside_count=len(known),
        sectors=list(dict.fromkeys(s for s in sectors if s)), index_count=sum(k == "index" for k in kinds))


# --- Profil du produit ------------------------------------------------------------------------

# Seuils des facteurs de risque (spec product-diagnosis, « Facteurs de risque du profil ») ; bornes modérées.
VOLATILITY_BANDS = (25.0, 35.0)  # en % : faible sous la première, élevée au-dessus de la seconde
CORRELATION_BANDS = (0.6, 0.3)  # risque faible à partir de la première, élevé sous la seconde
LOSS_BANDS = (10.0, 25.0)  # probabilité de perte en capital, en %
PROFILE_LABELS = ("prudent", "balanced", "aggressive")


class RiskFactor(ApiModel):
    id: Literal["volatility", "correlation", "loss"]
    value: float
    level: Literal[0, 1, 2]  # 0 faible, 1 modéré, 2 élevé


class ProductProfile(ApiModel):
    label: Literal["prudent", "balanced", "aggressive"]
    score: int  # somme des notes
    factors: list[RiskFactor]


def _higher_is_riskier(value: float, bands: tuple[float, float]) -> Literal[0, 1, 2]:
    return 0 if value < bands[0] else 2 if value > bands[1] else 1


def product_profile(mean_vol252: float | None, mean_correlation: float | None, loss_probability: float,
                    worst_of: bool) -> ProductProfile:
    """Profil « Prudent », « Équilibré » ou « Agressif » : somme des notes des facteurs ; perte élevée, toujours
    Agressif. La corrélation est notée dès deux valeurs : pour un worst-of, faible, elle est un risque ; pour un panier
    équipondéré, forte, elle en est un (moins de diversification)."""
    factors = []
    if mean_vol252 is not None:
        factors.append(RiskFactor(id="volatility", value=mean_vol252,
                                  level=_higher_is_riskier(mean_vol252, VOLATILITY_BANDS)))
    if mean_correlation is not None:
        high, low = CORRELATION_BANDS
        level = 0 if mean_correlation >= high else 2 if mean_correlation < low else 1  # note d'un worst-of
        factors.append(RiskFactor(id="correlation", value=mean_correlation, level=level if worst_of else 2 - level))
    loss = RiskFactor(id="loss", value=loss_probability, level=_higher_is_riskier(loss_probability, LOSS_BANDS))
    factors.append(loss)
    score = sum(f.level for f in factors)
    label = 2 if loss.level == 2 or score >= 4 else 1 if score >= 2 else 0
    return ProductProfile(label=PROFILE_LABELS[label], score=score, factors=factors)


# --- Risques du worst-of ---------------------------------------------------------------------

class AssetRisk(ApiModel):
    ticker: str
    below_protection_probability: float  # performance à l'échéance sous la protection, rappel ou non
    worst_probability: float  # la moins performante à la fin de vie du produit (rappel ou échéance)


class WorstOfRisk(ApiModel):
    protection_barrier_pct: float
    assets: list[AssetRisk]
    mean_risk: float  # moyenne des probabilités de finir sous la protection
    worst_below_protection_probability: float  # la moins performante sous la protection à l'échéance, rappel ou non
    loss_probability: float  # perte en capital du produit


def worst_of_risk(terms: ProductTerms, tickers: list[str], sim: Paths, flows: Cashflows,
                  loss_probability: float) -> WorstOfRisk | None:
    """Risque moyen des valeurs face au risque du panier (design, décision 3) ; nul hors worst-of de deux valeurs."""
    if terms.basket_mode != "worst_of" or len(tickers) < 2 or sim.asset_levels is None \
            or terms.protection_barrier_pct is None:
        return None
    barrier = terms.protection_barrier_pct / 100
    below = (sim.asset_levels[:, -1, :] < barrier).mean(axis=0) * 100
    count = len(flows.lived)
    at_end = sim.asset_levels[np.arange(count), flows.lived - 1, :]
    worst = np.bincount(at_end.argmin(axis=1), minlength=len(tickers)) / count * 100
    return WorstOfRisk(
        protection_barrier_pct=terms.protection_barrier_pct,
        assets=[AssetRisk(ticker=t, below_protection_probability=float(below[i]), worst_probability=float(worst[i]))
                for i, t in enumerate(tickers)],
        mean_risk=float(below.mean()), worst_below_protection_probability=_pct(sim.levels[:, -1] < barrier),
        loss_probability=loss_probability)


# --- Face à des placements simples (spec report-benchmark) -------------------------------------------------------

class BenchmarkRow(ApiModel):
    p5: float  # rendement annualisé, en %
    p50: float
    p95: float
    loss_probability: float  # montant total reçu sous le nominal


class Benchmark(ApiModel):
    coupon_pct: float  # mesure du produit dans la comparaison : coupon, participation ou prix juste
    value_pct: float  # valeur actualisée moyenne du produit, en % du nominal
    product: BenchmarkRow
    direct: BenchmarkRow
    deposit: BenchmarkRow
    beats_direct: float  # % des trajectoires où le produit rapporte plus que l'investissement direct
    beats_deposit: float


def _benchmark_row(multiple: np.ndarray, years: float) -> BenchmarkRow:
    annual = (multiple ** (1 / years) - 1) * 100
    p5, p50, p95 = np.percentile(annual, [5, 50, 95])
    return BenchmarkRow(p5=float(p5), p50=float(p50), p95=float(p95), loss_probability=_pct(multiple < 1 - 1e-9))


def benchmark(terms: ProductTerms, sim: Paths, flows: Cashflows, market: MarketInputs, coupon_pct: float) -> Benchmark:
    """Produit, investissement direct équipondéré (dividendes réinvestis) et compte à terme, chacun jusqu'à l'échéance
    du produit ; après un rappel, le montant reçu est placé au taux sans risque (design, décision 2). `sim` doit
    garder les niveaux par valeur."""
    years = terms.maturity_months / 12
    if MEASURES[terms.archetype] == "price":  # certificat acheté à son prix juste `coupon_pct` (spec report-benchmark)
        product = flows.redemption / coupon_pct
        value = float(flows.redemption_pv.mean()) / coupon_pct * 100
    else:
        product = (flows.redemption + coupon_pct * flows.unit) / 100 * np.exp(market.rate * (years - flows.life))
        value = float((flows.redemption_pv + coupon_pct * flows.unit_pv).mean())
    direct = (sim.asset_levels[:, -1, :] * np.exp(np.array(market.dividends) * years)).mean(axis=1)
    deposit = np.full(len(product), math.exp(market.rate * years))
    return Benchmark(
        coupon_pct=coupon_pct, value_pct=value,
        product=_benchmark_row(product, years), direct=_benchmark_row(direct, years),
        deposit=_benchmark_row(deposit, years),
        # Même horizon pour les trois : comparer les montants revient à comparer les rendements annualisés.
        beats_direct=_pct(product > direct), beats_deposit=_pct(product > deposit))


# --- Monte Carlo ------------------------------------------------------------------------------

class ConvergencePoint(ApiModel):
    paths: int
    fair_coupon_pct: float | None = None


class HistogramBin(ApiModel):
    low: float  # borne basse incluse, en % du nominal
    high: float  # borne haute exclue
    probability: float


class LifeBar(ApiModel):
    index: int
    month: int
    probability: float  # le produit s'arrête à cette observation (rappel ou échéance)


class MonteCarloFigures(ApiModel):
    convergence: list[ConvergencePoint]
    histogram: list[HistogramBin]
    below_nominal_probability: float  # total remboursé sous 100 % du nominal
    life: list[LifeBar]
    sample: list[list[float]]


def monte_carlo_figures(run: BlockRun, months: list[int], reference_coupon: float,
                        price: float | None = None) -> MonteCarloFigures:
    """Distributions du Monte Carlo au coupon de référence (spec product-monte-carlo) ; un certificat acheté au prix
    juste `price` est compté pour 100 investis."""
    flows = run.flows
    count = len(flows.life)
    total = flows.redemption + reference_coupon * flows.unit  # remboursement et coupons, non actualisés
    if price is not None:
        total = flows.redemption * 100 / price
    classes = np.floor(total / HISTOGRAM_STEP).astype(int)
    first = int(classes.min())
    counts = np.bincount(classes - first)
    life = np.bincount(flows.lived - 1, minlength=len(months)) / count * 100
    return MonteCarloFigures(
        convergence=[ConvergencePoint(paths=n, fair_coupon_pct=f) for n, f in run.convergence],
        histogram=[HistogramBin(low=(first + i) * HISTOGRAM_STEP, high=(first + i + 1) * HISTOGRAM_STEP,
                                probability=float(c / count * 100)) for i, c in enumerate(counts)],
        below_nominal_probability=_pct(total < 100 - 1e-9),
        life=[LifeBar(index=k + 1, month=m, probability=float(life[k])) for k, m in enumerate(months)],
        sample=run.sample)
