"""Données d'un panier et de son produit, lues dans le cache (specs basket-analytics, product-structurer,
product-builder) : lignes du Screener, historiques complets, analyse du panier, taux sans risque, données de marché.

Partagé par le Terminal (`TerminalTools` en hérite) et l'onglet Structuration (`product_service`), sans dépendre de
l'un ni de l'autre. Seule `ensure_long_history` appelle Yahoo : un historique complet, verrou par clé, cache 24 h.
"""
import math
import threading
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Literal

import numpy as np

from app.basket import MAX_BASKET, MIN_COMMON_RETURNS, BasketAnalysis, StockInputs, analyze
from app.cache import MACRO_KEY, UNIVERSE_KEY, Cache
from app.macro import RATE_SERIES, SHORT_MONTHS
from app.markets import Constituent, Universe
from app.models import ApiModel, PricePoint, Provenance, ScreenerStock, StockDetailsRecord
from app.refresh import utcnow
from app.retry import with_retry
from app.screener import screener_rows
from app.source_yahoo import download_history
from app.structurer import FALLBACK_RATE, MarketInputs
from app.universe import members

FRESH_FOR = timedelta(hours=24)  # fiche complète, cache à la demande, macro
LONG_PERIODS = ("1y", "2y", "5y", "max")
BASKET_PERIOD = "max"  # historique complet d'une valeur d'un panier construit (spec basket-analytics)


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


class BasketData:
    """Lecture du cache pour un panier et son produit ; récupération d'un historique complet à la demande."""

    def __init__(
        self,
        universe: Universe,
        cache: Cache,
        fetch_history: Callable[[str, str], list[list]] = download_history,
        attempts: int = 3,
        backoff: float = 2.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.universe, self.cache, self.fetch_history = universe, cache, fetch_history
        self.attempts, self.backoff, self.sleep, self.clock = attempts, backoff, sleep, clock
        self._constituents: dict[str, tuple[str, Constituent]] = {c.ticker: (m, c) for m, c in members(universe)}
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def in_universe(self, ticker: str) -> bool:
        return ticker in self._constituents

    def ensure_long_history(self, ticker: str) -> bool:
        """Historique complet en cache, récupéré s'il manque ou date de plus de 24 h (un appel Yahoo par clé, même sur
        appels simultanés). False si Yahoo a échoué ; l'historique périmé éventuel reste lisible."""
        key = f"history_long:{ticker}:{BASKET_PERIOD}"
        with self._lock(key):
            if self._on_demand_fresh(key):
                return True
            try:
                payload = self._retry(lambda: self.fetch_history(ticker, BASKET_PERIOD))
            except Exception:
                return False
            if len(payload) < 2:
                return False
            self.cache.write_on_demand(key, "history_long", payload, self.clock())
            return True

    def _fresh(self, as_of: datetime | None) -> bool:
        return as_of is not None and self.clock() - as_of <= FRESH_FOR

    def _on_demand_fresh(self, key: str) -> bool:
        entry = self.cache.read_on_demand(key)
        return entry is not None and self._fresh(entry.as_of)

    def _lock(self, key: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(key, threading.Lock())

    def _retry(self, call: Callable):
        return with_retry(call, self.attempts, self.backoff, self.sleep)

    def stock_rows(self, tickers: list[str], details: dict[str, StockDetailsRecord] | None = None) -> dict[str, ScreenerStock]:
        """Lignes fusionnées (tous les indicateurs du catalogue) des valeurs demandées, lues dans le cache ; `details`
        évite de relire les fiches déjà lues par l'appelant."""
        wanted = set(tickers)
        rows = screener_rows(self.universe, self.cache.read_universe(), self.cache.read_all_snapshots(),
                             self.cache.read_all_details() if details is None else details)
        return {r.ticker: r for r in rows if r.ticker in wanted}

    def long_series(self, ticker: str) -> tuple[str, list[PricePoint], Provenance] | None:
        """Historique récupéré le plus long en cache : complet (`max`), puis 5 ans, 2 ans, 1 an. None sans
        historique récupéré : les 6 mois de la fiche donneraient un faux plus haut historique."""
        for period in reversed(LONG_PERIODS):
            entry = self.cache.read_on_demand(f"history_long:{ticker}:{period}")
            if entry is not None:
                return period, [PricePoint(date=d, close=c) for d, c in entry.payload], Provenance(
                    sources=["yahoo:history"], as_of=entry.as_of, stale=not self._fresh(entry.as_of))
        return None

    def _basket_inputs(self, tickers: list[str], extra_rows: dict[str, ScreenerStock] | None = None,
                       rows: dict[str, ScreenerStock] | None = None) -> tuple[list[StockInputs], list[Provenance]]:
        rows = self.stock_rows(tickers) if rows is None else rows
        quotes = self.cache.read_universe()
        inputs, provenances = [], []
        for t in tickers:
            if t not in rows and extra_rows and t in extra_rows:  # hors univers : ligne et historique, sans fiche du cache
                found = self.long_series(t)
                inputs.append(StockInputs(stock=extra_rows[t], history=found[1] if found else []))
                if found:
                    provenances.append(found[2])
                continue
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
                     criteria: list[str] | None = None, extra_rows: dict[str, ScreenerStock] | None = None,
                     rows: dict[str, ScreenerStock] | None = None) -> BasketFacts:
        """Panier équipondéré des valeurs données (10 au plus), lu dans le cache : aucun appel réseau. `extra_rows` :
        lignes des valeurs hors univers (spec product-builder) ; `rows` : lignes de l'univers déjà lues."""
        inputs, provenances = self._basket_inputs(list(dict.fromkeys(tickers))[:MAX_BASKET], extra_rows, rows)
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

    def risk_free_rate(self, currency: str | None, maturity_months: int) -> RiskFreeRate:
        """USD : Trésor américain le plus proche de la maturité ; EUR : taux de dépôt de la BCE ; dix autres devises :
        taux mensuel de l'OCDE, libellé avec son mois ; sinon 3,0 % (spec product-structurer)."""
        markets, economy, _ = self.cache.read_macro()
        found: tuple[float | None, str] = (None, "")
        # Le pence (GBp) prend le taux de la livre.
        rate_def = next((d for d in RATE_SERIES if d.id == f"rate-{(currency or '').lower()}"), None)
        if currency == "USD":
            years = maturity_months / 12
            _, sid, label = min(TREASURIES, key=lambda t: abs(t[0] - years))
            series = markets.get(sid)
            found = (series.last if series else None, label)
        elif currency == "EUR":
            series = economy.get("ecb-deposit")
            found = (series.last if series else None, "Taux de dépôt de la BCE")
        elif rate_def is not None:
            series = economy.get(rate_def.id)
            month = f", {SHORT_MONTHS[series.period.month - 1]} {series.period.year}" if series and series.period else ""
            found = (series.last if series else None, rate_def.label + month)
        if found[0] is not None:
            return RiskFreeRate(currency=currency, rate=found[0], label=found[1])
        reason = (f"{found[1][0].lower()}{found[1][1:]} indisponible" if found[1]
                  else f"pas de taux suivi pour la devise {currency or 'inconnue'}")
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
