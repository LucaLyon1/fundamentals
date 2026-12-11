"""Calcul d'un produit de l'onglet Structuration (spec product-builder), sans IA.

Assemble les sous-jacents (ligne du Screener pour une valeur de l'univers, fiche Yahoo à la demande sinon), leurs
historiques complets, les données de marché et le pricing de `structurer`. Les valeurs hors univers sont récupérées
une à la fois, et gardées 24 h dans `on_demand_cache`.
"""
import threading
from collections import OrderedDict
from collections.abc import Callable
from datetime import date
from typing import Literal

from pydantic import Field
from pydantic.alias_generators import to_camel

from app.basket_data import FRESH_FOR, BasketData, RiskFreeRate
from app.basket import MAX_BASKET, MIN_COMMON_RETURNS
from app.markets import Constituent
from app.models import ApiModel, Provenance, ScreenerStock
from app.snapshot import build_snapshot
from app.source_yahoo import download, normalize
from app.structurer import (
    BOUNDS, DEFAULTS, FIELD_LABELS, PER_YEAR, ProductParams, ProductTerms, _fair, autocall_barriers, cashflows,
    observation_months, resolve_terms, simulate_paths, stats,
)

BUILDER_ARCHETYPES = ("autocall_phoenix", "athena")
MEMO_SIZE = 64  # produits calculés gardés en mémoire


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
    no_fair_value: bool = False
    value_at_coupon_pct: float | None = None
    rate: RiskFreeRate | None = None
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
        errors.append(FieldError(field="archetype", message="mécanisme : Autocall Phoenix ou Athena"))
        return errors
    defaults = DEFAULTS[archetype]
    for name, (lo, hi) in BOUNDS.items():
        value = getattr(params, name)
        if value is not None and not lo <= value <= hi:
            unit = "mois" if name == "maturity_months" else "%"
            errors.append(FieldError(field=to_camel(name), message=(
                f"{FIELD_LABELS[name]} : de {lo:g} à {hi:g} {unit}")))
    frequency = params.observation_frequency or defaults["observation_frequency"]
    months = params.maturity_months or defaults["maturity_months"]
    period = 12 // PER_YEAR[frequency]
    if months % period:
        errors.append(FieldError(field="maturityMonths", message=f"maturité : un multiple de {period} mois"))
    if archetype == "autocall_phoenix":
        coupon = params.coupon_barrier_pct if params.coupon_barrier_pct is not None else defaults["coupon_barrier_pct"]
        call = params.autocall_barrier_pct if params.autocall_barrier_pct is not None \
            else defaults["autocall_barrier_pct"]
        if coupon > call:
            errors.append(FieldError(field="couponBarrierPct",
                                     message="barrière de coupon : pas au-dessus de la barrière de rappel"))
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

    def price(self, request: ProductPriceIn) -> ProductPriceOut:
        tickers = list(dict.fromkeys(t.strip().upper() for t in request.tickers if t.strip()))
        terms, _ = resolve_terms(request.params, max(1, len(tickers)))
        plan = schedule(terms)
        if not tickers:
            return ProductPriceOut(underlyings=[], terms=terms, schedule=plan, error="aucun sous-jacent")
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

        def refused(reason: str) -> ProductPriceOut:
            return ProductPriceOut(underlyings=underlyings(), terms=terms, schedule=plan, error=reason)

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
        out = ProductPriceOut(
            underlyings=underlyings({u.ticker: (u.initial_level, u.initial_date) for u in market.underlyings}),
            terms=terms, schedule=plan, rate=market.rate, provenance=market.provenance)
        key = f"{market.inputs.model_dump_json()}|{terms.model_dump_json()}"
        with self._memo_guard:
            if key in self._memo:
                self._memo.move_to_end(key)
                return out.model_copy(update=self._memo[key])
        flows = cashflows(terms, simulate_paths(terms, market.inputs), market.inputs.rate)
        result = stats(terms, flows, _fair(flows))
        priced = {"fair_coupon_pct": result.fair_coupon_pct, "no_fair_value": result.no_fair_value,
                  "value_at_coupon_pct": result.value_at_coupon_pct}
        with self._memo_guard:
            self._memo[key] = priced
            while len(self._memo) > MEMO_SIZE:
                self._memo.popitem(last=False)
        return out.model_copy(update=priced)
