"""Outils déterministes du Terminal (spec ai-terminal) : seuls fournisseurs des chiffres vus par les agents et les cartes.

Les outils de lecture (`lookup_stock`, `compare_stocks`, `run_screener_query`, `get_macro_snapshot`,
`get_relevant_news`, `compute_risk_metrics`, `get_financials`, `screen_drops`) ne lisent que le cache SQLite. Les données
absentes ou périmées sont d'abord récupérées à la demande : `fetch_plan` liste les récupérations nécessaires,
`run_fetch` en exécute une (appel Yahoo borné, avec nouvelles tentatives et verrou par clé).
"""
import math
import statistics
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal

import numpy as np
from pydantic import Field, field_validator

from app.basket import (
    MIN_COMMON_RETURNS, DAILY_WINDOW, MAX_BASKET, MIN_BASKET, WEEKLY_WINDOW, BasketAnalysis, BasketParams, StockInputs, analyze,
    correlation_method, filter_candidates, fundamental_tests, fundamentals_of, log_returns, pair_correlation,
    select_basket, verdict,
)
from app.cache import MACRO_KEY, MARKET_NEWS_KEY, UNIVERSE_KEY, Cache
from app.market_news import UniverseMatcher
from app.markets import MARKETS, Constituent, Universe
from app.metrics import TRADING_DAYS
from app.models import (
    ApiModel, ConsensusMonth, EconomySeriesOut, MarketNewsItemOut, MarketSeriesOut, PricePoint, Provenance,
    RecommendationLabel, ScreenerQuery, ScreenerStock, StockDetails, StockSnapshot, TargetRange,
)
from app.refresh import Refresher, utcnow
from app.retry import with_retry
from app.screener import screen, screener_rows, sort_rows
from app.source_yahoo import download_financials, download_history, normalize_financials
from app.structurer import FALLBACK_RATE, MarketInputs
from app.technicals import TechnicalSnapshot, snapshot as technical_indicators
from app.universe import members

FRESH_FOR = timedelta(hours=24)  # fiche complète, cache à la demande, macro
MAX_TICKERS = 5  # valeurs analysées par tour : borne aussi les appels Yahoo
LONG_PERIODS = ("1y", "2y", "5y", "max")
CHART_PERIODS = ("1y", "2y", "5y")  # historiques lus par le graphique, le risque et les indicateurs techniques
BASKET_PERIOD = "max"  # historique complet d'une valeur d'un panier construit (spec basket-analytics)
TECHNICAL_SESSIONS = 504  # indicateurs techniques d'un panier : 2 ans de séances
# Séries macro transmises aux agents et à la carte de contexte macro.
MACRO_IDS = (
    "us2y", "us10y", "us2s10s", "fed-funds", "ecb-deposit", "us-cpi", "us-core-pce", "ea-hicp",
    "us-unemployment", "us-gdp", "sp500", "eurostoxx50", "dxy", "eurusd", "wti", "gold", "vix", "hy-spread",
)

FetchKind = Literal["stock", "financials", "history_long"]
# Métriques présentes à la fois dans la ligne fusionnée du Screener et dans la fiche complète.
_SHARED_FIELDS = tuple(sorted(set(ScreenerStock.model_fields) & set(StockSnapshot.model_fields)))


@dataclass(frozen=True)
class FetchTask:
    kind: FetchKind
    ticker: str
    period: str | None = None  # historiques longs seulement

    @property
    def key(self) -> str:
        return {"stock": f"stock:{self.ticker}", "financials": f"financials:{self.ticker}",
                "history_long": f"history_long:{self.ticker}:{self.period}"}[self.kind]

    @property
    def label(self) -> str:
        return {"stock": f"Fiche {self.ticker}", "financials": f"États financiers {self.ticker}",
                "history_long": f"Historique {self.period} {self.ticker}"}[self.kind]


# --- Sorties des outils ----------------------------------------------------------------

class StockFacts(ApiModel):
    row: ScreenerStock  # métriques fusionnées : couche légère, fiche et données approfondies
    snapshot: StockSnapshot | None = None
    details: StockDetails | None = None
    target_range: TargetRange | None = None
    consensus_trend: list[ConsensusMonth] = []
    history: list[PricePoint] = []  # 6 mois, de la fiche complète
    provenance: Provenance


class FinancialLine(ApiModel):
    statement: Literal["income", "balance", "cashflow"]
    line: str
    label: str
    values: list[float | None]  # un montant par exercice, dans l'ordre de `periods`


class FinancialStatements(ApiModel):
    ticker: str
    currency: str | None = None
    periods: list[date]  # du plus récent au plus ancien
    lines: list[FinancialLine]
    provenance: Provenance


class RiskMetrics(ApiModel):
    ticker: str
    currency: str | None = None
    period: str  # fenêtre de l'historique utilisé : 6mo, 1y, 2y ou 5y
    sessions: int
    vol30: float | None = None
    annual_vol: float | None = None  # volatilité annualisée sur toute la fenêtre, en %
    max_drawdown: float | None = None  # plus forte baisse depuis un plus haut, en % (négatif)
    period_return: float | None = None  # en %
    beta: float | None = None
    from_high52w: float | None = None
    from_low52w: float | None = None
    provenance: Provenance


class MacroSnapshot(ApiModel):
    markets: list[MarketSeriesOut]  # sans historique
    economy: list[EconomySeriesOut]
    provenance: Provenance


class NewsFacts(ApiModel):
    items: list[MarketNewsItemOut]
    provenance: Provenance


class ScreenerFacts(ApiModel):
    match_count: int
    stocks: list[ScreenerStock]
    provenance: Provenance


# --- Screening des baisses sans justification visible -----------------------------------

DropPeriod = Literal["1m", "3m"]
DROP_PERIOD_LABELS = {"1m": "1 mois", "3m": "3 mois"}
SECTORS = (
    "Basic Materials", "Communication Services", "Consumer Cyclical", "Consumer Defensive", "Energy",
    "Financial Services", "Healthcare", "Industrials", "Real Estate", "Technology", "Utilities",
)
MIN_UPSIDE = 10.0  # upside minimal du consensus, en %
SUPPORTIVE_CONSENSUS = ("buy", "strong_buy")
MAX_SCREEN_ROWS = 25  # candidats transmis au Financial Analyst ; la carte ne montre que les valeurs retenues
MIN_GROUP = 3  # valeurs nécessaires pour une médiane de secteur ou de marché


DEFAULT_SCREEN_COUNT = 5
MAX_SCREEN_COUNT = 10


class DropScreenParams(ApiModel):
    """Paramètres du screening, lus dans la demande par le modèle léger ; défauts : tout l'univers, 3 mois, -10 %,
    5 valeurs retenues."""
    period: DropPeriod = "3m"
    min_drop: float = 10.0  # baisse minimale, en % (valeur positive)
    markets: list[Literal["us", "europe", "asia"]] = []
    sectors: list[str] = []  # secteurs Yahoo (`SECTORS`) ; les noms inconnus sont ignorés
    count: int = DEFAULT_SCREEN_COUNT  # valeurs à retenir, ramené entre 1 et 10

    @field_validator("count", mode="before")
    @classmethod
    def _clamp_count(cls, value: Any) -> int:
        try:
            return min(max(int(value), 1), MAX_SCREEN_COUNT)
        except (TypeError, ValueError):
            return DEFAULT_SCREEN_COUNT


class DropScreenRow(ApiModel):
    ticker: str
    name: str
    market: str
    sector: str | None = None
    currency: str | None = None
    perf: float  # variation sur la période, en %
    sector_median: float | None = None  # médiane du même secteur sur le même marché, même période
    market_median: float | None = None  # médiane du marché, même période
    from_high52w: float | None = None
    pe: float | None = None
    forward_pe: float | None = None
    peg: float | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    operating_margin: float | None = None
    debt_to_equity: float | None = None
    upside_pct: float | None = None
    recommendation_label: RecommendationLabel | None = None
    analyst_count: int | None = None
    news: list[str] = []  # titres des actualités liées en cache, avec leur sentiment


class DropScreen(ApiModel):
    period: DropPeriod
    criteria: list[str]  # critères appliqués, en clair : repris par la carte et par les agents
    scope_count: int  # valeurs examinées, après le filtre de marché et de secteur
    match_count: int
    count: int  # valeurs à retenir, demandé par l'utilisateur
    rows: list[DropScreenRow]  # les plus fortes baisses d'abord, `MAX_SCREEN_ROWS` au plus
    provenance: Provenance


def _pct(value: float) -> str:
    return f"{value:g}".replace(".", ",") + "\u00a0%"


def drop_criteria(params: DropScreenParams) -> list[str]:
    names = {m.id: m.label for m in MARKETS}
    out = [
        f"Baisse d'au moins {_pct(abs(params.min_drop))} sur {DROP_PERIOD_LABELS[params.period]}",
        "Chiffre d'affaires et bénéfices en croissance (dernier trimestre, sur un an)",
        "Marge opérationnelle positive",
        f"Consensus Achat ou Achat fort, upside d'au moins {_pct(MIN_UPSIDE)}",
    ]
    if params.markets:
        out.append("Marchés : " + ", ".join(names[m] for m in params.markets))
    sectors = [s for s in params.sectors if s in SECTORS]
    if sectors:
        out.append("Secteurs : " + ", ".join(sectors))
    return out


def screen_drops(rows: list[ScreenerStock], params: DropScreenParams) -> tuple[int, list[DropScreenRow], int]:
    """Valeurs en baisse dont les fondamentaux visibles restent solides (fonction pure).

    Une donnée manquante exclut la valeur : on ne présume jamais qu'un fondamental est solide. Les médianes de
    secteur et de marché, calculées sur tout l'univers, disent si la baisse est propre à la valeur ou générale.
    Retourne (valeurs examinées, lignes retenues de la plus forte baisse à la plus faible, nombre de valeurs retenues)."""
    def perf(r: ScreenerStock) -> float | None:
        return r.perf1m if params.period == "1m" else r.perf3m

    by_sector: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_market: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if (p := perf(r)) is not None:
            by_market[r.market].append(p)
            if r.sector:
                by_sector[(r.market, r.sector)].append(p)

    def median(values: list[float]) -> float | None:
        return statistics.median(values) if len(values) >= MIN_GROUP else None

    def positive(v: float | None) -> bool:
        return v is not None and v > 0

    sectors = [s for s in params.sectors if s in SECTORS]
    scope = [r for r in rows if (not params.markets or r.market in params.markets)
             and (not sectors or r.sector in sectors)]
    matched = [
        r for r in scope
        if (p := perf(r)) is not None and p <= -abs(params.min_drop)
        and positive(r.revenue_growth) and positive(r.earnings_growth) and positive(r.operating_margin)
        and r.recommendation_label in SUPPORTIVE_CONSENSUS
        and r.upside_pct is not None and r.upside_pct >= MIN_UPSIDE
    ]
    matched.sort(key=perf)
    copied = set(DropScreenRow.model_fields) - {"perf", "sector_median", "market_median", "news"}
    out = [
        DropScreenRow(
            perf=perf(r),
            sector_median=median(by_sector[(r.market, r.sector)]) if r.sector else None,
            market_median=median(by_market[r.market]),
            **r.model_dump(include=copied),
        )
        for r in matched[:MAX_SCREEN_ROWS]
    ]
    return len(scope), out, len(matched)


# --- Largeur de marché (Market Strategist) -----------------------------------------------

class BreadthRow(ApiModel):
    group: Literal["market", "sector"]
    key: str  # identifiant du marché (`us`) ou nom du secteur
    label: str
    count: int
    perf1m: float | None = Field(None, alias="perf1m")  # médianes, en %
    perf3m: float | None = Field(None, alias="perf3m")
    above_ma200: float | None = None  # part des valeurs au-dessus de leur moyenne 200 jours, en %
    forward_pe: float | None = None  # médiane des P/E prévisionnels positifs
    vol30: float | None = None


class TechnicalFacts(TechnicalSnapshot):
    """Indicateurs techniques d'une valeur, avec la fenêtre d'historique utilisée et sa provenance."""
    period: str  # 2y, 5y ou 6mo (repli sur l'historique de la fiche)
    provenance: Provenance


class BasketFacts(ApiModel):
    """Panier construit (spec basket-analytics) : analyse, critères en clair et provenance."""
    basket_id: str
    mode: Literal["named", "criteria"]
    criteria: list[str] = []
    analysis: BasketAnalysis
    missing_history: list[str] = []  # valeurs dont l'historique n'a pas pu être lu
    provenance: Provenance


class Underlying(ApiModel):
    """Sous-jacent d'un produit structuré : niveau initial (dernière clôture) et paramètres de la simulation, en %."""
    ticker: str
    name: str
    currency: str | None = None
    initial_level: float
    initial_date: date
    vol252: float
    dividend_yield: float


class RiskFreeRate(ApiModel):
    """Taux sans risque de la devise du produit, en % ; `label` dit la série lue, `note` un repli."""
    currency: str | None = None
    rate: float
    label: str
    note: str | None = None


class ProductMarket(ApiModel):
    """Données de marché d'un produit structuré (spec product-structurer), prêtes pour la simulation."""
    underlyings: list[Underlying]
    rate: RiskFreeRate
    inputs: MarketInputs
    provenance: Provenance


# Taux sans risque en USD : rendement du Trésor américain le plus proche de la maturité (années).
TREASURIES = ((2, "us2y", "Trésor américain 2 ans"), (5, "us5y", "Trésor américain 5 ans"),
              (10, "us10y", "Trésor américain 10 ans"))


MARKET_LABELS = {"us": "États-Unis", "europe": "Europe", "asia": "Asie"}
CORRELATION_LABELS = {"low": "Peu corrélées", "high": "Très corrélées"}


def basket_criteria(params: BasketParams) -> list[str]:
    """Critères d'un panier par critères, en clair (« 4 valeurs · Europe · Vol. 30 j < 30 % · … »)."""
    out = [f"{max(MIN_BASKET, min(params.count, MAX_BASKET))} valeurs"]
    if params.markets:
        out.append(", ".join(MARKET_LABELS.get(m, m) for m in params.markets))
    if params.sectors:
        out.append(", ".join(params.sectors))
    if params.vol30_min is not None:
        out.append(f"Vol. 30 j > {_pct(params.vol30_min)}")
    if params.vol30_max is not None:
        out.append(f"Vol. 30 j < {_pct(params.vol30_max)}")
    if params.solid_fundamentals:
        out.append("Fondamentaux solides")
    if params.correlation in CORRELATION_LABELS:
        out.append(CORRELATION_LABELS[params.correlation])
    return out


class MarketBreadth(ApiModel):
    markets: list[BreadthRow]
    sectors: list[BreadthRow]
    provenance: Provenance


def _median(values: list[float | None]) -> float | None:
    known = [v for v in values if v is not None]
    return statistics.median(known) if known else None


def breadth_row(group: Literal["market", "sector"], key: str, label: str, rows: list[ScreenerStock]) -> BreadthRow:
    """Agrégats d'un groupe : une valeur sans la donnée est exclue de cet agrégat seulement."""
    ma = [r.from_ma200 for r in rows if r.from_ma200 is not None]
    return BreadthRow(
        group=group, key=key, label=label, count=len(rows),
        perf1m=_median([r.perf1m for r in rows]), perf3m=_median([r.perf3m for r in rows]),
        above_ma200=sum(1 for v in ma if v > 0) / len(ma) * 100 if ma else None,
        forward_pe=_median([r.forward_pe for r in rows if r.forward_pe is not None and r.forward_pe > 0]),
        vol30=_median([r.vol30 for r in rows]),
    )


def market_breadth(rows: list[ScreenerStock], sectors: list[str] | None = None) -> tuple[list[BreadthRow], list[BreadthRow]]:
    """Une ligne par marché, puis une par secteur (ceux demandés, ou les onze), sur tout l'univers."""
    markets = [breadth_row("market", m.id, m.label, [r for r in rows if r.market == m.id]) for m in MARKETS]
    wanted = [s for s in SECTORS if s in sectors] if sectors else list(SECTORS)
    by_sector = [breadth_row("sector", s, s, [r for r in rows if r.sector == s]) for s in wanted]
    return [m for m in markets if m.count], [s for s in by_sector if s.count]


# --- Calculs purs ---------------------------------------------------------------------

def annual_vol(closes: list[float]) -> float | None:
    if len(closes) < 3:
        return None
    returns = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a > 0 and b > 0]
    return statistics.stdev(returns) * math.sqrt(TRADING_DAYS) * 100 if len(returns) >= 2 else None


def max_drawdown(closes: list[float]) -> float | None:
    if len(closes) < 2:
        return None
    peak, worst = closes[0], 0.0
    for c in closes:
        peak = max(peak, c)
        worst = min(worst, c / peak - 1)
    return worst * 100


class TerminalTools:
    def __init__(
        self,
        universe: Universe,
        cache: Cache,
        refresher: Refresher,
        fetch_financials: Callable[[str], dict] = download_financials,
        fetch_history: Callable[[str, str], list[list]] = download_history,
        attempts: int = 3,
        backoff: float = 2.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.universe, self.cache, self.refresher = universe, cache, refresher
        self.fetch_financials, self.fetch_history = fetch_financials, fetch_history
        self.attempts, self.backoff, self.sleep, self.clock = attempts, backoff, sleep, clock
        self._constituents: dict[str, tuple[str, Constituent]] = {c.ticker: (m, c) for m, c in members(universe)}
        self._matcher = UniverseMatcher(universe)
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    # --- Résolution des valeurs ------------------------------------------------------

    def resolve_tickers(self, candidates: list[str], limit: int = MAX_TICKERS) -> list[str]:
        """Tickers de l'univers, sans doublon, dans l'ordre donné ; 5 au plus par défaut. Insensible à la casse."""
        by_upper = {t.upper(): t for t in self._constituents}
        out: list[str] = []
        for c in candidates:
            t = by_upper.get(c.strip().upper())
            if t and t not in out:
                out.append(t)
        return out[:limit]

    def match_text(self, text: str) -> list[str]:
        """Tickers et noms de sociétés cités dans un texte, dans l'ordre d'apparition."""
        upper = text.upper()

        def position(ticker: str) -> int:  # cité par son nom seulement : après les tickers
            i = upper.find(ticker.split(".")[0].upper())
            return i if i >= 0 else len(upper)

        return sorted(self._matcher.match(text, None), key=lambda t: (position(t), t))

    def name_of(self, ticker: str) -> str:
        return self._constituents[ticker][1].name

    def same_company(self, a: str, b: str) -> bool:
        """Deux cotations d'une même société (ASML à New York, ASML.AS à Amsterdam) : même symbole de base et même
        premier mot du nom (BA, Boeing, et BA.L, BAE Systems, restent distinctes)."""
        def first_word(t: str) -> str:
            return self.name_of(t).split()[0].upper()
        return a == b or (a.split(".")[0] == b.split(".")[0] and first_word(a) == first_word(b))

    # --- Récupération à la demande ---------------------------------------------------

    def _fresh(self, as_of: datetime | None) -> bool:
        return as_of is not None and self.clock() - as_of <= FRESH_FOR

    def _stock_fresh(self, ticker: str) -> bool:
        market, _ = self._constituents[ticker]
        snap = self.cache.read_market(market).get(ticker)
        return snap is not None and snap.data_status == "ok" and self._fresh(snap.as_of)

    def _on_demand_fresh(self, key: str) -> bool:
        entry = self.cache.read_on_demand(key)
        return entry is not None and self._fresh(entry.as_of)

    def fetch_plan(self, tickers: list[str], financials: bool = False,
                   long_history: str | None = None) -> list[FetchTask]:
        """Récupérations nécessaires : fiche absente ou de plus de 24 h, états financiers ou historique long
        demandés et absents (ou périmés) du cache. Liste vide : tout est servi depuis SQLite."""
        tasks: list[FetchTask] = []
        for t in tickers:
            if not self._stock_fresh(t):
                tasks.append(FetchTask("stock", t))
            if financials and not self._on_demand_fresh(f"financials:{t}"):
                tasks.append(FetchTask("financials", t))
            if long_history in LONG_PERIODS and not self._on_demand_fresh(f"history_long:{t}:{long_history}"):
                tasks.append(FetchTask("history_long", t, long_history))
        return tasks

    def _lock(self, key: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(key, threading.Lock())

    def run_fetch(self, task: FetchTask) -> bool:
        """Exécute une récupération (bloquant). Un seul appel Yahoo par clé, même sur appels simultanés :
        le second appelant attend puis trouve la donnée fraîche. False si Yahoo a échoué (donnée périmée ou absente)."""
        with self._lock(task.key):
            if task.kind == "stock":
                if self._stock_fresh(task.ticker):
                    return True
                market, constituent = self._constituents[task.ticker]
                return self.refresher.refresh_one(market, constituent) == "ok"
            if self._on_demand_fresh(task.key):
                return True
            try:
                if task.kind == "financials":
                    payload = normalize_financials(self._retry(lambda: self.fetch_financials(task.ticker)))
                    ok = bool(payload["lines"])
                else:
                    payload = self._retry(lambda: self.fetch_history(task.ticker, task.period))
                    ok = len(payload) >= 2
            except Exception:
                return False
            if ok:
                self.cache.write_on_demand(task.key, task.kind, payload, self.clock())
            return ok

    def _retry(self, call: Callable):
        return with_retry(call, self.attempts, self.backoff, self.sleep)

    # --- Lecture du cache -------------------------------------------------------------

    def lookup_stock(self, ticker: str) -> StockFacts:
        return self.compare_stocks([ticker])[0]

    def compare_stocks(self, tickers: list[str]) -> list[StockFacts]:
        quotes = self.cache.read_universe()
        out = []
        for t in tickers:
            market, _ = self._constituents[t]
            snap = self.cache.read_market(market).get(t)
            record = self.cache.read_details(market, t)
            snaps = {t: snap} if snap else {}
            details = {t: record} if record else {}
            row = next(r for r in screener_rows(self._single(t), quotes, snaps, details) if r.ticker == t)
            if snap is not None:  # sans couche légère, les métriques communes viennent de la fiche
                row = row.model_copy(update={
                    f: getattr(snap, f) for f in _SHARED_FIELDS
                    if getattr(row, f) is None and getattr(snap, f) is not None})
            quote = quotes.get(t)
            as_of = (snap.as_of if snap else None) or (quote.as_of if quote else None)
            sources = (["yahoo:fiche"] if snap and snap.as_of else []) + (["yahoo:cotation"] if quote and quote.as_of else [])
            out.append(StockFacts(
                row=row,
                snapshot=snap,
                details=record.details if record else None,
                target_range=record.target_range if record else None,
                consensus_trend=record.consensus_trend if record else [],
                history=record.history if record else [],
                provenance=Provenance(sources=sources, as_of=as_of,
                                      stale=not (snap and snap.data_status == "ok" and self._fresh(snap.as_of))),
            ))
        return out

    def _single(self, ticker: str) -> Universe:
        """Univers réduit à une valeur, pour fusionner ses données avec `screener_rows`."""
        market, c = self._constituents[ticker]
        return Universe(index_members={}, market_members={market: {ticker: c}})

    def run_screener_query(self, query: ScreenerQuery) -> ScreenerFacts:
        rows = screener_rows(self.universe, self.cache.read_universe(), self.cache.read_all_snapshots(),
                             self.cache.read_all_details())
        matched, _ = screen(rows, query.match, query.criteria)
        matched = sort_rows(matched, query.sort, query.order)
        last = self.cache.last_refreshed_at(UNIVERSE_KEY)
        return ScreenerFacts(
            match_count=len(matched),
            stocks=matched[query.offset:query.offset + query.limit],
            provenance=Provenance(sources=["yahoo:cotation"], as_of=last, stale=not self._fresh(last)),
        )

    def stock_rows(self, tickers: list[str]) -> dict[str, ScreenerStock]:
        """Lignes fusionnées (tous les indicateurs du catalogue) des valeurs demandées, lues dans le cache."""
        wanted = set(tickers)
        rows = screener_rows(self.universe, self.cache.read_universe(), self.cache.read_all_snapshots(),
                             self.cache.read_all_details())
        return {r.ticker: r for r in rows if r.ticker in wanted}

    def screen_drops(self, params: DropScreenParams) -> DropScreen:
        """Screening de tout l'univers en cache (aucun appel réseau), avec les actualités liées de chaque valeur."""
        rows = screener_rows(self.universe, self.cache.read_universe(), self.cache.read_all_snapshots(),
                             self.cache.read_all_details())
        scope_count, matched, match_count = screen_drops(rows, params)
        news = self.cache.read_market_news()
        for row in matched:
            row.news = [f"{i.title} ({i.sentiment})" for i in news if row.ticker in i.related_tickers][:3]
        last = self.cache.last_refreshed_at(UNIVERSE_KEY)
        return DropScreen(
            period=params.period, criteria=drop_criteria(params), scope_count=scope_count, match_count=match_count,
            count=params.count, rows=matched,
            provenance=Provenance(sources=["yahoo:cotation", "yahoo:fiche"], as_of=last, stale=not self._fresh(last)),
        )

    def get_macro_snapshot(self) -> MacroSnapshot:
        markets, economy, _ = self.cache.read_macro()
        last = self.cache.last_refreshed_at(MACRO_KEY)
        return MacroSnapshot(
            markets=[markets[i].model_copy(update={"history": []}) for i in MACRO_IDS if i in markets],
            economy=[economy[i].model_copy(update={"history": []}) for i in MACRO_IDS if i in economy],
            provenance=Provenance(sources=["yahoo:macro", "fred"], as_of=last, stale=not self._fresh(last)),
        )

    def get_relevant_news(self, tickers: list[str], limit: int = 6) -> NewsFacts:
        """Actualités liées aux valeurs analysées ; à défaut, les plus importantes du marché."""
        items = self.cache.read_market_news()
        related = [i for i in items if set(i.related_tickers) & set(tickers)]
        last = self.cache.last_refreshed_at(MARKET_NEWS_KEY)
        return NewsFacts(
            items=(related or items)[:limit],
            provenance=Provenance(sources=["rss"], as_of=last,
                                  stale=last is None or self.clock() - last > timedelta(hours=2)),
        )

    def get_financials(self, ticker: str) -> FinancialStatements | None:
        entry = self.cache.read_on_demand(f"financials:{ticker}")
        if entry is None:
            return None
        market, _ = self._constituents[ticker]
        snap = self.cache.read_market(market).get(ticker)
        return FinancialStatements(
            ticker=ticker,
            currency=(snap.financial_currency or snap.currency) if snap else None,
            periods=entry.payload["periods"],
            lines=entry.payload["lines"],
            provenance=Provenance(sources=["yahoo:financials"], as_of=entry.as_of, stale=not self._fresh(entry.as_of)),
        )

    def price_history(self, ticker: str) -> tuple[str, list[PricePoint], Provenance]:
        """Historique le plus long disponible : 5 ans, 2 ans, puis 1 an (cache à la demande), puis 6 mois (fiche)."""
        for period in reversed(CHART_PERIODS):
            entry = self.cache.read_on_demand(f"history_long:{ticker}:{period}")
            if entry is not None:
                points = [PricePoint(date=d, close=c) for d, c in entry.payload]
                return period, points, Provenance(sources=["yahoo:history"], as_of=entry.as_of,
                                                  stale=not self._fresh(entry.as_of))
        facts = self.lookup_stock(ticker)
        return "6mo", facts.history, facts.provenance.model_copy(update={"sources": ["yahoo:fiche"]})

    def compute_risk_metrics(self, ticker: str) -> RiskMetrics:
        period, points, provenance = self.price_history(ticker)
        closes = [p.close for p in points]
        facts = self.lookup_stock(ticker)
        return RiskMetrics(
            ticker=ticker,
            currency=facts.row.currency,
            period=period,
            sessions=len(closes),
            vol30=facts.row.vol30,
            annual_vol=annual_vol(closes),
            max_drawdown=max_drawdown(closes),
            period_return=(closes[-1] / closes[0] - 1) * 100 if len(closes) >= 2 and closes[0] else None,
            beta=facts.row.beta,
            from_high52w=facts.row.from_high52w,
            from_low52w=facts.row.from_low52w,
            provenance=provenance,
        )

    def market_breadth(self, sectors: list[str] | None = None) -> MarketBreadth:
        """Largeur de marché sur tout l'univers en cache, sans appel réseau."""
        rows = screener_rows(self.universe, self.cache.read_universe(), self.cache.read_all_snapshots(),
                             self.cache.read_all_details())
        markets, by_sector = market_breadth(rows, sectors)
        last = self.cache.last_refreshed_at(UNIVERSE_KEY)
        return MarketBreadth(markets=markets, sectors=by_sector,
                             provenance=Provenance(sources=["yahoo:cotation"], as_of=last, stale=not self._fresh(last)))

    def technical_snapshot(self, ticker: str,
                           history: tuple[str, list[PricePoint], Provenance] | None = None) -> TechnicalFacts:
        """Indicateurs techniques sur l'historique le plus long en cache (2 ans récupérés à la demande), ou sur
        `history` s'il est donné (panier construit)."""
        period, points, provenance = history or self.price_history(ticker)
        snap = technical_indicators(ticker, points, self.lookup_stock(ticker).row.currency)
        return TechnicalFacts(**snap.model_dump(), period=period, provenance=provenance)

    # --- Panier construit (spec basket-analytics) ----------------------------------

    def long_series(self, ticker: str) -> tuple[str, list[PricePoint], Provenance] | None:
        """Historique récupéré le plus long en cache : complet (`max`), puis 5 ans, 2 ans, 1 an. None sans
        historique récupéré : les 6 mois de la fiche donneraient un faux plus haut historique."""
        for period in reversed(LONG_PERIODS):
            entry = self.cache.read_on_demand(f"history_long:{ticker}:{period}")
            if entry is not None:
                return period, [PricePoint(date=d, close=c) for d, c in entry.payload], Provenance(
                    sources=["yahoo:history"], as_of=entry.as_of, stale=not self._fresh(entry.as_of))
        return None

    def basket_history(self, ticker: str) -> tuple[tuple[str, list[PricePoint], Provenance],
                                                     tuple[str, list[PricePoint], Provenance]]:
        """Fenêtres d'une valeur d'un panier lues dans sa série complète : 1 an (graphique et jeu `history`) et
        2 ans (indicateurs techniques). Sans série complète, l'historique ordinaire."""
        found = self.long_series(ticker)
        if found is None or found[0] != BASKET_PERIOD:
            history = self.price_history(ticker)
            return history, history
        _, points, prov = found
        year = [p for p in points if p.date >= points[-1].date - timedelta(days=366)]
        return ("1y", year, prov), ("2y", points[-TECHNICAL_SESSIONS:], prov)

    def basket_fetch_plan(self, tickers: list[str]) -> list[FetchTask]:
        """Historiques complets absents ou de plus de 24 h ; la fiche n'est pas récupérée (cache de l'univers)."""
        return [t for t in self.fetch_plan(tickers, False, BASKET_PERIOD) if t.kind == "history_long"]

    def _basket_inputs(self, tickers: list[str]) -> tuple[list[StockInputs], list[Provenance]]:
        rows = self.stock_rows(tickers)
        quotes = self.cache.read_universe()
        inputs, provenances = [], []
        for t in tickers:
            if t not in rows:
                continue
            market, _ = self._constituents[t]
            record = self.cache.read_details(market, t)
            snap = self.cache.read_market(market).get(t)
            quote = quotes.get(t)
            found = self.long_series(t)
            inputs.append(StockInputs(
                stock=rows[t],
                free_cashflow=record.details.free_cashflow if record else None,
                next_earnings_date=(quote.next_earnings_date if quote else None)
                or (snap.next_earnings_date if snap else None),
                history=found[1] if found else []))
            if found:
                provenances.append(found[2])
        return inputs, provenances

    def build_basket(self, tickers: list[str], basket_id: str, mode: Literal["named", "criteria"] = "named",
                     criteria: list[str] | None = None) -> BasketFacts:
        """Panier équipondéré des valeurs données (10 au plus), lu dans le cache : aucun appel réseau."""
        inputs, provenances = self._basket_inputs(list(dict.fromkeys(tickers))[:MAX_BASKET])
        last = self.cache.last_refreshed_at(UNIVERSE_KEY)
        provenances.append(Provenance(sources=["yahoo:cotation"], as_of=last, stale=not self._fresh(last)))
        dates = [p.as_of for p in provenances if p.as_of is not None]
        return BasketFacts(
            basket_id=basket_id, mode=mode, criteria=criteria or [],
            analysis=analyze(inputs, today=self.clock().date()),
            missing_history=[i.stock.ticker for i in inputs if len(i.history) < 2],
            provenance=Provenance(sources=sorted({s for p in provenances for s in p.sources}),
                                  as_of=min(dates, default=None), stale=any(p.stale for p in provenances)),
        )

    def basket_candidates(self, params: BasketParams) -> list[str]:
        """Candidates d'un panier par critères (aucun appel réseau) : les 15 plus grandes capitalisations qui
        passent les critères, hors valeurs imposées et exclues."""
        rows = screener_rows(self.universe, self.cache.read_universe(), self.cache.read_all_snapshots(),
                             self.cache.read_all_details())
        verdicts = {}
        if params.solid_fundamentals:
            details = self.cache.read_all_details()
            for r in rows:
                record = details.get(r.ticker)
                fcf = record.details.free_cashflow if record else None
                verdicts[r.ticker] = verdict(fundamental_tests(fundamentals_of(r, fcf)))
        return [s.ticker for s in filter_candidates(rows, params, verdicts)]

    def propose_basket(self, params: BasketParams, candidates: list[str], basket_id: str) -> BasketFacts | None:
        """Panier par critères : sélection gloutonne sur les historiques en cache des candidates et des valeurs
        imposées, puis analyse. None si aucune valeur n'est retenue."""
        include = [t for t in params.include if t in self._constituents]
        rows = self.stock_rows(candidates + include)
        returns: dict[tuple[str, str], dict] = {}

        def series_returns(ticker: str, method: str) -> dict:
            if (ticker, method) not in returns:
                found = self.long_series(ticker)
                returns[ticker, method] = log_returns(found[1] if found else [], method)
            return returns[ticker, method]

        def correlation(a: str, b: str) -> float | None:
            method = correlation_method([rows[a].market, rows[b].market])
            window = WEEKLY_WINDOW if method == "weekly" else DAILY_WINDOW
            return pair_correlation(series_returns(a, method), series_returns(b, method), window)[0]

        chosen = select_basket([rows[t] for t in candidates if t in rows], include, params.count,
                               params.correlation, correlation)
        if not chosen:
            return None
        return self.build_basket(chosen, basket_id, "criteria", basket_criteria(params))

    # --- Produit structuré (spec product-structurer) ------------------------------------

    def risk_free_rate(self, currency: str | None, maturity_months: int) -> RiskFreeRate:
        """USD : Trésor américain le plus proche de la maturité ; EUR : taux de dépôt de la BCE ; sinon 3,0 %."""
        markets, economy, _ = self.cache.read_macro()
        found: tuple[float | None, str] = (None, "")
        if currency == "USD":
            years = maturity_months / 12
            _, sid, label = min(TREASURIES, key=lambda t: abs(t[0] - years))
            series = markets.get(sid)
            found = (series.last if series else None, label)
        elif currency == "EUR":
            series = economy.get("ecb-deposit")
            found = (series.last if series else None, "Taux de dépôt de la BCE")
        if found[0] is not None:
            return RiskFreeRate(currency=currency, rate=found[0], label=found[1])
        reason = f"taux {found[1]} indisponible" if found[1] else f"pas de taux suivi pour la devise {currency or 'inconnue'}"
        return RiskFreeRate(currency=currency, rate=FALLBACK_RATE, label="Taux de repli",
                            note=f"Taux sans risque de repli à {FALLBACK_RATE:g} % : {reason}.")

    def product_rates(self, currency: str | None, months: list[int]) -> dict[int, float]:
        """Taux sans risque continu de chaque maturité (spec product-analytics), comme `product_market` : une lecture du
        cache macro par série (Trésor 2, 5 ou 10 ans en USD, une seule ailleurs)."""
        by_series: dict[str, float] = {}
        out = {}
        for m in months:
            key = min(TREASURIES, key=lambda t: abs(t[0] - m / 12))[1] if currency == "USD" else str(currency)
            if key not in by_series:
                by_series[key] = math.log(1 + self.risk_free_rate(currency, m).rate / 100)
            out[m] = by_series[key]
        return out

    def product_closes(self, built: BasketFacts) -> tuple[list[date], np.ndarray] | str:
        """Clôtures quotidiennes des sous-jacents (séances × sous-jacents, dans l'ordre du panier), restreintes aux
        séances où toutes ont une clôture : historique complet en cache, aucun appel réseau (spec product-analytics).
        Rend le motif d'un refus."""
        series = []
        for r in built.analysis.rows:
            found = self.long_series(r.ticker)
            if found is None or not found[1]:
                return f"historique indisponible pour {r.ticker}"
            series.append({p.date: p.close for p in found[1] if p.close > 0})
        common = sorted(set.intersection(*(set(s) for s in series)))
        return common, np.array([[s[d] for s in series] for d in common], dtype=float).reshape(len(common), len(series))

    def product_market(self, built: BasketFacts, maturity_months: int) -> ProductMarket | str:
        """Données de marché d'un produit sur un panier construit (une valeur ou plus), lues dans le cache. Rend le
        motif du refus quand une volatilité 1 an ou une corrélation manque."""
        rows = built.analysis.rows
        unknown = [r.ticker for r in rows if r.vol252 is None]
        if unknown:
            return f"volatilité sur 1 an inconnue pour {', '.join(unknown)} (historique trop court)"
        corr = built.analysis.correlation
        pairs = [f"{corr.tickers[i]} et {corr.tickers[j]}" for i in range(len(corr.tickers))
                 for j in range(i + 1, len(corr.tickers)) if corr.matrix[i][j] is None]
        if pairs:
            return (f"corrélation inconnue entre {', '.join(pairs)} : moins de {MIN_COMMON_RETURNS} rendements "
                    f"communs")
        underlyings = []
        for r in rows:
            found = self.long_series(r.ticker)
            if found is None or not found[1]:
                return f"historique indisponible pour {r.ticker}"
            last = found[1][-1]
            underlyings.append(Underlying(ticker=r.ticker, name=r.name, currency=r.currency, initial_level=last.close,
                                          initial_date=last.date, vol252=r.vol252,
                                          dividend_yield=r.dividend_yield or 0.0))
        rate = self.risk_free_rate(rows[0].currency, maturity_months)
        by_ticker = {t: i for i, t in enumerate(corr.tickers)}
        order = [by_ticker[r.ticker] for r in rows]
        matrix = [[corr.matrix[i][j] for j in order] for i in order]
        last = self.cache.last_refreshed_at(MACRO_KEY)
        sources = sorted(set(built.provenance.sources) | ({"yahoo:macro", "fred"} if rate.note is None else set()))
        dates = [d for d in (built.provenance.as_of, last if rate.note is None else None) if d is not None]
        return ProductMarket(
            underlyings=underlyings, rate=rate,
            inputs=MarketInputs(tickers=[u.ticker for u in underlyings], vols=[u.vol252 / 100 for u in underlyings],
                                dividends=[u.dividend_yield / 100 for u in underlyings], correlation=matrix,
                                rate=math.log(1 + rate.rate / 100)),
            provenance=Provenance(sources=sources, as_of=min(dates, default=None),
                                  stale=built.provenance.stale or (rate.note is None and not self._fresh(last))))
