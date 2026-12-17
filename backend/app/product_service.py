"""Calcul d'un produit de l'onglet Structuration (spec product-builder), sans IA.

Assemble les sous-jacents (ligne du Screener pour une valeur de l'univers, fiche Yahoo à la demande sinon), leurs
historiques complets, les données de marché et le pricing de `structurer`. Les valeurs hors univers sont récupérées
une à la fois, et gardées 24 h dans `on_demand_cache`.
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

from pydantic import Field
from pydantic.alias_generators import to_camel

from app.basket_data import BASKET_PERIOD, FRESH_FOR, BasketData, BasketFacts, ProductMarket, RiskFreeRate
from app.basket import (
    DAILY_WINDOW, MAX_BASKET, MIN_COMMON_RETURNS, WEEKLY_WINDOW, BasketAnalysis, correlation_method, log_returns,
)
from app.markets import Constituent
from app.models import ApiModel, PricePoint, Provenance, ScreenerStock
from app.product_analytics import SensitivityGrid, sensitivity_grid
from app.product_diagnosis import (
    MONTE_CARLO_PATHS, BasketSummary, Benchmark, MonteCarloFigures, ProductProfile, WorstOfRisk, basket_summary,
    benchmark, monte_carlo_figures, product_profile, worst_of_risk,
)
from app.snapshot import build_snapshot
from app.suggestions import Suggestion, SuggestionSort, maturity_vol, mean_correlation, rank, suggestion
from app.source_yahoo import download, normalize
from app.structurer import (
    ARCHETYPE_LABELS, BOUNDS, DEFAULTS, FIELD_LABELS, PER_YEAR, SAMPLE, ProductParams, ProductStats, ProductTerms, _fair, autocall_barriers,
    cashflows, measure_value, observation_months, resolve_terms, simulate_blocks, simulate_paths, stats,
)

BUILDER_ARCHETYPES = ("autocall_phoenix", "athena", "barrier_reverse_convertible", "discount_certificate",
                      "capital_protected_note", "shark_fin", "bonus_certificate")
MEMO_SIZE = 64  # produits calculés gardés en mémoire
RECENT = 600  # dernières clôtures lues pour la corrélation : 252 rendements quotidiens ou 104 hebdomadaires communs


class ProductPriceIn(ApiModel):
    """Produit demandé : tickers dans l'ordre du panier, et paramètres (nuls : valeurs par défaut du mécanisme)."""
    tickers: list[str] = Field(default=[], max_length=MAX_BASKET)
    params: ProductParams = ProductParams()


class FieldError(ApiModel):
    field: str  # nom JSON du paramètre (`maturityMonths`)
    message: str


class ProductUnderlyingOut(ApiModel):
    """Sous-jacent du produit : données de la ligne affichée ; `status` dit si ses données ont pu être lues."""
    ticker: str
    name: str
    market: str | None = None
    in_universe: bool
    status: Literal["ok", "unavailable"]
    currency: str | None = None
    sector: str | None = None
    initial_level: float | None = None  # dernière clôture de l'historique complet
    initial_date: date | None = None
    peg: float | None = None
    vol252: float | None = None  # volatilité 1 an (historique), en %
    dividend_yield: float | None = None  # en % ; 0 sans dividende connu
    upside_pct: float | None = None


class ScheduleRow(ApiModel):
    index: int
    month: int
    maturity: bool
    autocall_barrier_pct: float | None = None
    coupon_barrier_pct: float | None = None


class ProductPriceOut(ApiModel):
    underlyings: list[ProductUnderlyingOut]
    terms: ProductTerms
    schedule: list[ScheduleRow]
    error: str | None = None  # raison d'un produit impossible à calculer
    fair_coupon_pct: float | None = None
    fair_participation_pct: float | None = None
    fair_price_pct: float | None = None
    no_fair_value: bool = False
    value_at_coupon_pct: float | None = None
    rate: RiskFreeRate | None = None
    provenance: Provenance | None = None


class ProductDiagnosisOut(ApiModel):
    """Diagnostic du produit : panier, risques du worst-of (nuls sinon), indicateurs de la simulation de référence."""
    underlyings: list[ProductUnderlyingOut]
    terms: ProductTerms
    error: str | None = None
    profile: ProductProfile | None = None  # « Prudent », « Équilibré » ou « Agressif », et ses facteurs notés
    basket: BasketSummary | None = None
    risk_worst_of: WorstOfRisk | None = None
    stats: ProductStats | None = None
    rate: RiskFreeRate | None = None
    provenance: Provenance | None = None


class MonteCarloIn(ProductPriceIn):
    paths: int = MONTE_CARLO_PATHS[1]


ProductAxis = Literal["protection_barrier_pct", "coupon_barrier_pct", "autocall_barrier_pct", "autocall_step_down_pct",
                      "maturity_months", "capital_protection_floor_pct", "cap_pct", "bonus_level_pct",
                      "knock_out_barrier_pct", "rebate_pct"]
# Paramètres à icône « Sensibilité » de chaque mécanisme, dans l'ordre du formulaire (spec product-sensitivity).
SENSITIVITY_PARAMS: dict[str, tuple[str, ...]] = {
    "autocall_phoenix": ("protection_barrier_pct", "autocall_barrier_pct", "coupon_barrier_pct", "autocall_step_down_pct",
                         "maturity_months"),
    "athena": ("protection_barrier_pct", "autocall_barrier_pct", "autocall_step_down_pct", "maturity_months"),
    "barrier_reverse_convertible": ("protection_barrier_pct", "maturity_months"),
    "capital_protected_note": ("capital_protection_floor_pct", "maturity_months"),
    "shark_fin": ("capital_protection_floor_pct", "knock_out_barrier_pct", "rebate_pct", "maturity_months"),
    "discount_certificate": ("cap_pct", "maturity_months"),
    "bonus_certificate": ("protection_barrier_pct", "bonus_level_pct", "cap_pct", "maturity_months"),
}


class SensitivityIn(ProductPriceIn):
    """Matrice de sensibilité (spec product-sensitivity) : le paramètre cliqué en lignes, un axe au choix en colonnes."""
    row: ProductAxis
    column: Literal[ProductAxis, "vol"] = "maturity_months"


class SensitivityOut(ApiModel):
    error: str | None = None  # produit incalculable
    grid: SensitivityGrid | None = None
    provenance: Provenance | None = None


class SuggestionsIn(ApiModel):
    """Panier en cours (un à neuf tickers), maturité du produit, tri et filtres (spec underlying-suggestions)."""
    tickers: list[str] = Field(min_length=1, max_length=MAX_BASKET - 1)
    maturity_months: int = Field(ge=BOUNDS["maturity_months"][0], le=BOUNDS["maturity_months"][1])
    sort: SuggestionSort = "correlation"
    solid: bool = True
    large: bool = True  # plus de 100 milliards de dollars de capitalisation


class SuggestionsOut(ApiModel):
    suggestions: list[Suggestion]


class ReportIn(ProductPriceIn):
    """Produit du rapport PDF, et nombre de trajectoires de la dernière simulation de Monte Carlo qui le concerne."""
    paths: int | None = None


class MonteCarloOut(ApiModel):
    terms: ProductTerms
    schedule: list[ScheduleRow]
    error: str | None = None
    paths: int
    seconds: float | None = None  # durée du calcul
    stats: ProductStats | None = None
    figures: MonteCarloFigures | None = None
    provenance: Provenance | None = None


class ProductConfigOut(ApiModel):
    """Bornes et défauts du moteur, servis au formulaire pour une seule source de vérité."""
    bounds: dict[str, tuple[float, float]]
    defaults: dict[str, dict[str, object]]


def product_config() -> ProductConfigOut:
    return ProductConfigOut(
        bounds={to_camel(k): v for k, v in BOUNDS.items()},
        defaults={a: {to_camel(k): v for k, v in DEFAULTS[a].items()} for a in BUILDER_ARCHETYPES})


def field_errors(params: ProductParams) -> list[FieldError]:
    """Paramètres hors bornes ou incohérents, nommés (spec product-builder, « Bornes et cohérence des paramètres »)."""
    errors = []
    archetype = params.archetype or "autocall_phoenix"
    if archetype not in BUILDER_ARCHETYPES:
        errors.append(FieldError(field="archetype", message="mécanisme : " + ", ".join(
            ARCHETYPE_LABELS[a] for a in BUILDER_ARCHETYPES)))
        return errors
    defaults = DEFAULTS[archetype]
    for name, (lo, hi) in BOUNDS.items():
        value = getattr(params, name)
        if value is not None and not lo <= value <= hi:
            unit = "mois" if name == "maturity_months" else "%"
            errors.append(FieldError(field=to_camel(name), message=(
                f"{FIELD_LABELS[name]} : de {lo:g} à {hi:g} {unit}")))
    frequency = params.observation_frequency or defaults.get("observation_frequency")
    months = params.maturity_months or defaults["maturity_months"]
    period = 12 // PER_YEAR[frequency] if "observation_frequency" in defaults else 1  # sans fréquence : libre
    if months % period:
        errors.append(FieldError(field="maturityMonths", message=f"maturité : un multiple de {period} mois"))
    if archetype == "autocall_phoenix":
        coupon = params.coupon_barrier_pct if params.coupon_barrier_pct is not None else defaults["coupon_barrier_pct"]
        call = params.autocall_barrier_pct if params.autocall_barrier_pct is not None \
            else defaults["autocall_barrier_pct"]
        if coupon > call:
            errors.append(FieldError(field="couponBarrierPct",
                                     message="barrière de coupon : pas au-dessus de la barrière de rappel"))
    if archetype == "bonus_certificate":
        cap = params.cap_pct if params.cap_pct is not None else defaults["cap_pct"]
        bonus = params.bonus_level_pct if params.bonus_level_pct is not None else defaults["bonus_level_pct"]
        if cap < bonus:
            errors.append(FieldError(field="capPct", message="cap : pas sous le bonus"))
    return errors


def schedule(terms: ProductTerms) -> list[ScheduleRow]:
    months = observation_months(terms)
    barriers = autocall_barriers(terms)
    coupon = terms.coupon_barrier_pct if terms.archetype == "autocall_phoenix" else None
    return [ScheduleRow(index=k + 1, month=m, maturity=k == len(months) - 1, autocall_barrier_pct=barriers[k],
                        coupon_barrier_pct=coupon) for k, m in enumerate(months)]


def market_of(timezone_name: str | None) -> str:
    """Marché d'une valeur hors univers, d'après le fuseau de sa place (corrélations quotidiennes ou hebdomadaires)."""
    zone = timezone_name or ""
    return "us" if zone.startswith("America/") else "asia" if zone.startswith(("Asia/", "Australia/")) else "europe"


class ProductService:
    def __init__(self, data: BasketData, fetch_profile: Callable[[str], dict] = download):
        self.data, self.fetch_profile = data, fetch_profile
        self._outside = threading.Lock()  # une seule valeur hors univers récupérée à la fois
        self._memo: OrderedDict[str, dict] = OrderedDict()  # résultats du pricing, par données et paramètres
        self._memo_guard = threading.Lock()

    # --- Sous-jacents ----------------------------------------------------------------

    def _profile(self, ticker: str) -> ScreenerStock | None:
        """Ligne d'une valeur hors univers, depuis sa fiche Yahoo (cache 24 h ; périmée, servie si Yahoo échoue)."""
        key = f"profile:{ticker}"
        entry = self.data.cache.read_on_demand(key)
        if entry is not None and self.data.clock() - entry.as_of <= FRESH_FOR:
            return ScreenerStock.model_validate(entry.payload)
        try:
            payload = self.data._retry(lambda: self.fetch_profile(ticker))
            now = self.data.clock()
            quote = normalize(payload, now)
        except Exception:
            return ScreenerStock.model_validate(entry.payload) if entry is not None else None
        snap = build_snapshot(Constituent(ticker, quote.name or ticker, ()), quote, now)
        row = ScreenerStock(
            ticker=ticker, name=snap.name, market=market_of((payload.get("info") or {}).get("exchangeTimezoneName")),
            indices=[], sector=snap.sector, currency=snap.currency, recommendation_label=snap.recommendation_label,
            dividend_yield=snap.dividend_yield, recommendation_score=snap.recommendation_score, vol30=snap.vol30,
            vol50=snap.vol50, peg=snap.peg, upside_pct=snap.upside_pct, analyst_count=snap.analyst_count,
            deep_as_of=now)
        self.data.cache.write_on_demand(key, "profile", row.model_dump(mode="json", by_alias=True), now)
        return row

    def _prepare(self, tickers: list[str]) -> tuple[dict[str, ScreenerStock], set[str]]:
        """Lignes des valeurs hors univers et historiques complets ; rend aussi les valeurs sans données."""
        outside: dict[str, ScreenerStock] = {}
        missing: set[str] = set()
        for t in tickers:
            if self.data.in_universe(t):
                if not self.data.ensure_long_history(t) and self.data.long_series(t) is None:
                    missing.add(t)
                continue
            with self._outside:
                row = self._profile(t)
                ok = row is not None and (self.data.ensure_long_history(t) or self.data.long_series(t) is not None)
            if row is not None:
                outside[t] = row
            if not ok:
                missing.add(t)
        return outside, missing

    # --- Calcul ------------------------------------------------------------------------

    def _context(self, request: ProductPriceIn) -> "_Context":
        """Sous-jacents, conditions et données de marché d'un produit, ou la raison qui empêche de le calculer."""
        tickers = list(dict.fromkeys(t.strip().upper() for t in request.tickers if t.strip()))
        terms, _ = resolve_terms(request.params, max(1, len(tickers)))
        plan = schedule(terms)
        if not tickers:
            return _Context(tickers, terms, plan, [], error="aucun sous-jacent")
        outside, missing = self._prepare(tickers)
        universe_rows = self.data.stock_rows(tickers)
        rows = universe_rows | outside
        built = self.data.build_basket(tickers, "product", extra_rows=outside, rows=universe_rows)
        analysis = {r.ticker: r for r in built.analysis.rows}

        def underlyings(levels: dict[str, tuple[float, date]] | None = None) -> list[ProductUnderlyingOut]:
            """Lignes des sous-jacents ; le niveau initial vient des données de marché, ou de l'historique à défaut."""
            out = []
            for t in tickers:
                row = rows.get(t)
                if levels is not None and t in levels:
                    level = levels[t]
                else:
                    found = self.data.long_series(t)
                    level = (found[1][-1].close, found[1][-1].date) if found and found[1] else None
                out.append(ProductUnderlyingOut(
                    ticker=t, name=row.name if row else t, market=row.market if row else None,
                    in_universe=self.data.in_universe(t),
                    status="unavailable" if t in missing or row is None else "ok",
                    currency=row.currency if row else None, sector=row.sector if row else None,
                    initial_level=level[0] if level else None, initial_date=level[1] if level else None,
                    peg=row.peg if row else None, vol252=analysis[t].vol252 if t in analysis else None,
                    dividend_yield=(row.dividend_yield or 0.0) if row else None,
                    upside_pct=row.upside_pct if row else None))
            return out

        def refused(reason: str) -> _Context:
            return _Context(tickers, terms, plan, underlyings(), error=reason)

        unavailable = [t for t in tickers if t in missing or t not in rows]
        if unavailable:
            return refused(f"données manquantes pour {', '.join(unavailable)}")
        unknown = [t for t in tickers if t not in analysis or analysis[t].vol252 is None]
        if unknown:
            return refused(f"volatilité 1 an inconnue pour {', '.join(unknown)} : historique de moins d'un an")
        corr = built.analysis.correlation
        pairs = [f"{corr.tickers[i]} et {corr.tickers[j]}" for i in range(len(corr.tickers))
                 for j in range(i + 1, len(corr.tickers)) if corr.matrix[i][j] is None]
        if pairs:
            return refused(f"corrélation impossible à estimer entre {', '.join(pairs)} : moins de "
                           f"{MIN_COMMON_RETURNS} rendements communs")
        market = self.data.product_market(built, terms.maturity_months)
        if isinstance(market, str):
            return refused(market)
        return _Context(tickers, terms, plan,
                        underlyings({u.ticker: (u.initial_level, u.initial_date) for u in market.underlyings}),
                        built=built, market=market, rows=rows)

    def _simulate(self, ctx: "_Context") -> dict:
        """Simulation de référence (5 000 trajectoires, graine 42), gardée en mémoire pour le calcul et le diagnostic."""
        inputs = ctx.market.inputs
        key = f"{inputs.model_dump_json()}|{ctx.terms.model_dump_json()}"
        with self._memo_guard:
            if key in self._memo:
                self._memo.move_to_end(key)
                return self._memo[key]
        sim = simulate_paths(ctx.terms, inputs, keep_assets=True)  # niveaux par valeur : worst-of et comparaison
        flows = cashflows(ctx.terms, sim, inputs.rate)
        fair = _fair(flows)
        result = stats(ctx.terms, flows, fair)
        # Taux de la comparaison du rapport : celui de `stats` (coupon saisi hors note, sinon coupon ou participation
        # au pair s'il est positif) ; sans lui, pas de comparaison.
        user = ctx.terms.coupon_rate_annual_pct  # nul hors des mécanismes à coupon
        rate = user if user is not None else measure_value(ctx.terms, flows)
        entry = {"stats": result,
                 "benchmark": benchmark(ctx.terms, sim, flows, inputs, rate) if rate is not None else None,
                 "risk": worst_of_risk(ctx.terms, ctx.tickers, sim, flows, result.loss_probability),
                 # Échantillon du rapport : niveau du panier en % aux observations vécues, comme celui du Monte Carlo.
                 "sample": [(sim.levels[p, :flows.lived[p]] * 100).tolist() for p in range(min(SAMPLE, len(flows.lived)))]}
        with self._memo_guard:
            self._memo[key] = entry
            while len(self._memo) > MEMO_SIZE:
                self._memo.popitem(last=False)
        return entry

    def price(self, request: ProductPriceIn) -> ProductPriceOut:
        return self._price(self._context(request))

    def _price(self, ctx: "_Context") -> ProductPriceOut:
        out = ProductPriceOut(underlyings=ctx.underlyings, terms=ctx.terms, schedule=ctx.plan, error=ctx.error)
        if ctx.error:
            return out
        result = self._simulate(ctx)["stats"]
        return out.model_copy(update={
            "rate": ctx.market.rate, "provenance": ctx.market.provenance, "fair_coupon_pct": result.fair_coupon_pct,
            "fair_participation_pct": result.fair_participation_pct, "fair_price_pct": result.fair_price_pct,
            "no_fair_value": result.no_fair_value, "value_at_coupon_pct": result.value_at_coupon_pct})

    def diagnosis(self, request: ProductPriceIn) -> ProductDiagnosisOut:
        """Agrégats du panier, risques du worst-of et indicateurs du produit (spec product-diagnosis)."""
        return self._diagnosis(self._context(request))

    def _diagnosis(self, ctx: "_Context") -> ProductDiagnosisOut:
        out = ProductDiagnosisOut(underlyings=ctx.underlyings, terms=ctx.terms, error=ctx.error)
        if ctx.error:
            return out
        entry = self._simulate(ctx)
        analysis = ctx.built.analysis
        u = ctx.underlyings
        basket = basket_summary([r.sector for r in u], [r.dividend_yield for r in u], [r.upside_pct for r in u],
                                analysis.aggregates, analysis.correlation)
        worst_of = ctx.terms.basket_mode == "worst_of" and len(ctx.tickers) > 1
        profile = product_profile(basket.mean_vol252, basket.mean_correlation, entry["stats"].loss_probability, worst_of)
        return out.model_copy(update={
            "profile": profile, "basket": basket, "risk_worst_of": entry["risk"], "stats": entry["stats"], "rate": ctx.market.rate,
            "provenance": ctx.market.provenance})

    def monte_carlo(self, request: MonteCarloIn) -> MonteCarloOut:
        """Simulation à la demande par blocs de 5 000 trajectoires (spec product-monte-carlo)."""
        return self._monte_carlo(self._context(request), request.paths)

    def _monte_carlo(self, ctx: "_Context", paths: int) -> MonteCarloOut:
        out = MonteCarloOut(terms=ctx.terms, schedule=ctx.plan, error=ctx.error, paths=paths)
        if ctx.error:
            return out
        started = time.perf_counter()
        run = simulate_blocks(ctx.terms, ctx.market.inputs, paths)
        result = stats(ctx.terms, run.flows, _fair(run.flows))
        # Coupon de référence, ou participation au pair (note, shark fin) ; certificat : pour 100 investis au prix juste.
        figures = monte_carlo_figures(run, observation_months(ctx.terms),
                                      result.reference_coupon_pct or result.fair_participation_pct or 0.0,
                                      result.fair_price_pct)
        return out.model_copy(update={
            "stats": result, "figures": figures, "seconds": time.perf_counter() - started,
            "provenance": ctx.market.provenance})

    def sensitivity(self, request: SensitivityIn) -> SensitivityOut:
        """Matrice de sensibilité sur les données et la simulation de référence du sous-onglet Produit ; axes vérifiés
        par l'appelant."""
        ctx = self._context(request)
        if ctx.error:
            return SensitivityOut(error=ctx.error)
        lo, hi = BOUNDS["maturity_months"]
        rates = self.data.product_rates(ctx.market.rate.currency, list(range(int(lo), int(hi) + 1)))
        grid = sensitivity_grid(ctx.terms, ctx.market.inputs, rates, request.row, request.column)
        return SensitivityOut(grid=grid, provenance=ctx.market.provenance)

    def suggestions(self, request: SuggestionsIn) -> SuggestionsOut:
        """Neuf valeurs de l'univers à ajouter au panier : présélection (corrélation, filtres, tri) sur les 6 mois des
        fiches en cache ; puis, sur l'historique long des valeurs rendues (récupéré s'il manque), leur corrélation sur
        1 an calculée comme le Diagnostic, qui les reclasse, et leur volatilité sur la durée du produit."""
        tickers = list(dict.fromkeys(t.strip().upper() for t in request.tickers if t.strip()))
        details = self.data.cache.read_all_details()

        def series(t: str) -> list[PricePoint]:  # sous-jacent hors univers : son historique long
            found = self.data.long_series(t)
            return details[t].history if t in details else found[1] if found else []

        basket = [log_returns(series(t), "daily") for t in tickers]
        correlations = {}
        for t, record in details.items():
            if self.data.in_universe(t) and t not in tickers:
                mean = mean_correlation(log_returns(record.history, "daily"), basket)
                if mean is not None:
                    correlations[t] = mean
        rows = self.data.stock_rows(list(correlations), details)
        usd = self.data.cache.read_fx().rates.get("USD")
        top = rank(list(rows.values()), correlations, request.sort, request.solid, request.large, usd)

        def recent(t: str) -> list[PricePoint]:  # fin de l'historique complet (2 ans et plus) ; à défaut, la fiche
            entry = self.data.cache.read_on_demand(f"history_long:{t}:{BASKET_PERIOD}")
            return [PricePoint(date=d, close=c) for d, c in entry.payload[-RECENT:]] if entry else series(t)

        basket_rows = self.data.stock_rows(tickers, details)
        markets = [basket_rows[t].market if t in basket_rows else p.market if (p := self._profile(t)) else None
                   for t in tickers]
        long_basket = [recent(t) for t in tickers]
        basket_returns = {m: [log_returns(s, m) for s in long_basket] for m in ("daily", "weekly")}

        def measures(r: ScreenerStock) -> tuple[float | None, float | None]:
            """Corrélation moyenne au panier comme le Diagnostic (1 an quotidien, 2 ans hebdomadaire si l'Asie se mêle à
            l'Europe ou aux États-Unis), et volatilité sur la durée du produit ; historique récupéré s'il manque."""
            key = f"history_long:{r.ticker}:{BASKET_PERIOD}"
            entry = self.data.cache.read_on_demand(key)
            if entry is None or self.data.clock() - entry.as_of > FRESH_FOR:
                self.data.ensure_long_history(r.ticker)
                entry = self.data.cache.read_on_demand(key)
            if entry is None:
                return None, None
            method = correlation_method([m for m in (*markets, r.market) if m])
            points = [PricePoint(date=d, close=c) for d, c in entry.payload[-RECENT:]]
            corr = mean_correlation(log_returns(points, method), basket_returns[method],
                                    WEEKLY_WINDOW if method == "weekly" else DAILY_WINDOW)
            return corr, maturity_vol([c for _, c in entry.payload], request.maturity_months)

        with ThreadPoolExecutor(max_workers=4) as pool:  # quatre appels Yahoo simultanés au plus
            found = dict(zip([r.ticker for r in top], pool.map(measures, top)))
        # Reclassées sur la corrélation sur 1 an ; une valeur sans historique long (Yahoo en échec) est écartée.
        yearly = {t: c for t, (c, _) in found.items() if c is not None}
        shown = rank(top, yearly, request.sort, request.solid, request.large, usd)
        return SuggestionsOut(suggestions=[suggestion(r, yearly[r.ticker], found[r.ticker][1]) for r in shown])

    def report_parts(self, request: ProductPriceIn, paths: int | None = None) -> "ReportParts":
        """Chiffres du rapport PDF (spec product-report) : ceux du calcul, du diagnostic et, si `paths` est donné, du
        Monte Carlo, sur un seul contexte et la même simulation de référence que l'écran."""
        ctx = self._context(request)
        series = {}
        if not ctx.error:
            for t in ctx.tickers:
                found = self.data.long_series(t)
                series[t] = found[1] if found else []
        return ReportParts(price=self._price(ctx), diagnosis=self._diagnosis(ctx),
                           monte_carlo=self._monte_carlo(ctx, paths) if paths and not ctx.error else None,
                           generated_at=self.data.clock(), series=series, stocks=ctx.rows,
                           analysis=ctx.built.analysis if ctx.built and not ctx.error else None,
                           sample=self._simulate(ctx)["sample"] if not ctx.error else [],
                           benchmark=self._simulate(ctx)["benchmark"] if not ctx.error else None)


@dataclass
class ReportParts:
    price: ProductPriceOut
    diagnosis: ProductDiagnosisOut
    monte_carlo: MonteCarloOut | None
    generated_at: datetime
    # Pour les fiches par actif : clôtures quotidiennes, ligne du Screener (note des analystes) et analyse du panier
    # (volatilités 30 jours et 1 an, matrice des corrélations).
    series: dict[str, list[PricePoint]] = field(default_factory=dict)
    stocks: dict[str, ScreenerStock] = field(default_factory=dict)
    analysis: BasketAnalysis | None = None
    sample: list[list[float]] = field(default_factory=list)  # trajectoires de la simulation de référence
    benchmark: Benchmark | None = None  # face à des placements simples (spec report-benchmark)


@dataclass
class _Context:
    tickers: list[str]
    terms: ProductTerms
    plan: list[ScheduleRow]
    underlyings: list[ProductUnderlyingOut]
    error: str | None = None
    built: BasketFacts | None = None
    market: ProductMarket | None = None
    rows: dict[str, ScreenerStock] = field(default_factory=dict)
