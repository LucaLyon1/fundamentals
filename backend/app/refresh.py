"""Rafraîchissement d'un marché (récupération parallèle, tentatives, isolation des échecs),
de la couche légère de l'univers (appels groupés, en séquence) et des données macro (Yahoo groupé, puis FRED)."""
import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

from app.cache import MACRO_KEY, MARKET_NEWS_KEY, UNIVERSE_KEY, Cache
from app.macro import (
    ECONOMY_SERIES, MARKET_SERIES, RATE_SERIES, VALUATION_SERIES, EconomyDef, MarketDef, closed_observations,
    economy_observations, economy_series, market_series, valuation_observations, valuation_series,
)
from app.market_news import (
    PROXY_SYMBOLS, RSS_FEEDS, JevNewsScorer, RssFeedDef, UniverseMatcher, deduplicate_articles,
)
from app.markets import Constituent, Universe
from app.models import StockSnapshot, UniverseQuote
from app.retry import with_retry
from app.source_fred import FredTransientError, parse_csv
from app.source_fred import download as fred_download
from app.source_shiller import ShillerTransientError, download_file, download_page, find_data_url, parse_xls
from app.source_rss import RssTransientError, download_rss, parse_rss
from app.snapshot import build_details, build_snapshot
from app.source_yahoo import (
    RATE_LIMIT_ERRORS, RETRYABLE_ERRORS, SPARK_BATCH, RawQuote, batches, fetch_news, fetch_quotes, fetch_raw,
    fetch_sparks,
)
from app.universe import FX_SYMBOLS, fx_from_quotes, light_quote, members

log = logging.getLogger(__name__)

# Issue de la récupération d'une valeur : la limitation de débit est distinguée des autres échecs.
FetchOutcome = Literal["ok", "failed", "rate_limited"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class RefreshResult:
    ok: int
    failed: int


class Refresher:
    def __init__(
        self,
        universe: Universe,
        cache: Cache,
        fetch: Callable[[str], RawQuote] = fetch_raw,
        workers: int = 4,
        attempts: int = 3,
        backoff: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.universe, self.cache, self.fetch = universe, cache, fetch
        self.workers, self.attempts, self.backoff = workers, attempts, backoff
        self.sleep, self.clock = sleep, clock
        self._running: set[str] = set()
        self._lock = threading.Lock()

    # --- Verrou par marché ---------------------------------------------------

    def is_refreshing(self, market: str) -> bool:
        with self._lock:
            return market in self._running

    def _acquire(self, market: str) -> bool:
        with self._lock:
            if market in self._running:
                return False
            self._running.add(market)
            return True

    def _release(self, market: str) -> None:
        with self._lock:
            self._running.discard(market)

    def start_background(self, market: str) -> bool:
        """Lance un rafraîchissement en arrière-plan, sauf s'il y en a déjà un pour ce marché."""
        if not self._acquire(market):
            return False

        def run():
            try:
                self._refresh(market)
            except Exception:
                log.exception("Rafraîchissement du marché %s interrompu", market)
            finally:
                self._release(market)

        threading.Thread(target=run, name=f"refresh-{market}", daemon=True).start()
        return True

    def refresh_now(self, market: str) -> RefreshResult:
        """Rafraîchissement synchrone (commande en ligne)."""
        if not self._acquire(market):
            raise RuntimeError(f"Un rafraîchissement du marché {market} est déjà en cours")
        try:
            return self._refresh(market)
        finally:
            self._release(market)

    # --- Rafraîchissement ----------------------------------------------------

    def any_running(self) -> bool:
        """Vrai si au moins un marché est en cours de rafraîchissement (le compte-gouttes attend alors)."""
        with self._lock:
            return bool(self._running)

    def _refresh(self, market: str) -> RefreshResult:
        members = self.universe.market_members[market]
        previous = self.cache.read_market(market)
        with ThreadPoolExecutor(self.workers) as pool:
            results = list(pool.map(lambda c: self._refresh_one(market, c, previous.get(c.ticker)), members.values()))
        self.cache.set_last_refreshed_at(market, self.clock())
        ok = results.count("ok")
        log.info("Marché %s rafraîchi : %d ok, %d en échec", market, ok, len(results) - ok)
        return RefreshResult(ok=ok, failed=len(results) - ok)

    def refresh_one(self, market: str, c: Constituent) -> FetchOutcome:
        """Récupère une seule valeur, comme pendant le rafraîchissement de son marché (compte-gouttes)."""
        return self._refresh_one(market, c, self.cache.read_market(market).get(c.ticker))

    def _refresh_one(self, market: str, c: Constituent, previous: StockSnapshot | None) -> FetchOutcome:
        try:
            quote = self._fetch_with_retry(c.ticker)
            snapshot = build_snapshot(c, quote, self.clock(), self.cache.read_fx())
            details = build_details(quote)
        except Exception as exc:
            log.warning("Échec de récupération de %s : %r", c.ticker, exc)
            if previous is not None and previous.as_of is not None:
                self.cache.upsert(market, previous.model_copy(update={"data_status": "stale", "indices": list(c.indices)}))
            return "rate_limited" if isinstance(exc, RATE_LIMIT_ERRORS) else "failed"
        self.cache.upsert(market, snapshot, details)
        return "ok"

    def _fetch_with_retry(self, ticker: str) -> RawQuote:
        return with_retry(lambda: self.fetch(ticker), self.attempts, self.backoff, self.sleep)


class UniverseRefresher:
    """Couche légère de tout l'univers : 1 cotation groupée, puis les historiques par paquets de 20.
    Son verrou est indépendant de celui des marchés : les deux écrivent dans des tables différentes."""

    def __init__(
        self,
        universe: Universe,
        cache: Cache,
        fetch_quotes: Callable[[list[str]], dict[str, dict]] = fetch_quotes,
        fetch_sparks: Callable[[list[str]], dict[str, list[list]]] = fetch_sparks,
        attempts: int = 3,
        backoff: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.universe, self.cache = universe, cache
        self.fetch_quotes, self.fetch_sparks = fetch_quotes, fetch_sparks
        self.attempts, self.backoff, self.sleep, self.clock = attempts, backoff, sleep, clock
        self._running = False
        self._lock = threading.Lock()

    def is_refreshing(self) -> bool:
        with self._lock:
            return self._running

    def _acquire(self) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
            return True

    def _release(self) -> None:
        with self._lock:
            self._running = False

    def start_background(self) -> bool:
        """Lance un rafraîchissement en arrière-plan, sauf s'il y en a déjà un."""
        if not self._acquire():
            return False

        def run():
            try:
                self._refresh()
            except Exception:
                log.exception("Rafraîchissement de l'univers interrompu")
            finally:
                self._release()

        threading.Thread(target=run, name="refresh-universe", daemon=True).start()
        return True

    def refresh_now(self) -> RefreshResult:
        """Rafraîchissement synchrone (commande en ligne)."""
        if not self._acquire():
            raise RuntimeError("Un rafraîchissement de l'univers est déjà en cours")
        try:
            return self._refresh()
        finally:
            self._release()

    def _retry(self, call: Callable):
        return with_retry(call, self.attempts, self.backoff, self.sleep)

    def _refresh(self) -> RefreshResult:
        found = members(self.universe)
        tickers = [c.ticker for _, c in found]
        now = self.clock()
        # Un échec de la cotation remonte : rien n'est écrit, la date de fraîcheur ne change pas.
        quotes = self._retry(lambda: self.fetch_quotes(tickers + list(FX_SYMBOLS)))
        fx = fx_from_quotes(quotes, now.date())

        closes: dict[str, list[list]] = {}
        failed: set[str] = set()
        for batch in batches(tickers, SPARK_BATCH):
            try:
                closes.update(self._retry(lambda: self.fetch_sparks(batch)))
            except Exception as exc:
                log.warning("Échec des historiques de %s… (%d valeurs) : %r", batch[0], len(batch), exc)
                failed.update(batch)

        previous = self.cache.read_universe()
        written: list[UniverseQuote] = []
        for market, c in found:
            quote = quotes.get(c.ticker)
            if quote is not None and c.ticker not in failed:
                written.append(light_quote(market, c, quote, closes.get(c.ticker, []), fx, now))
                continue
            # Valeur absente de la cotation, ou paquet d'historiques en échec : champs précédents, en `stale`.
            prev = previous.get(c.ticker)
            if prev is not None and prev.as_of is not None:
                written.append(prev.model_copy(update={"data_status": "stale", "indices": list(c.indices)}))
        self.cache.write_universe(written, fx)
        self.cache.set_last_refreshed_at(UNIVERSE_KEY, now)
        ok = sum(q.data_status == "ok" for q in written)
        log.info("Univers rafraîchi : %d ok, %d en échec", ok, len(found) - ok)
        return RefreshResult(ok=ok, failed=len(found) - ok)


def _macro_sparks(symbols: list[str]) -> dict[str, list[list]]:
    # 2 ans : la variation sur 1 an exige une clôture datée au plus tard un an avant la dernière.
    return fetch_sparks(symbols, range="2y")


class MacroRefresher:
    """Données macro (spec macro-dashboard) : les séries Yahoo par appels groupés (1 cotation, puis les
    historiques par paquets de 20), puis les séries FRED une à une, espacées de `pause` secondes, puis le fichier
    de Robert Shiller ; la valorisation est calculée en dernier. Chaque série est écrite dès qu'elle est calculée ;
    une série en échec garde sa version précédente, en `stale`."""

    def __init__(
        self,
        cache: Cache,
        fetch_quotes: Callable[[list[str]], dict[str, dict]] = fetch_quotes,
        fetch_sparks: Callable[[list[str]], dict[str, list[list]]] = _macro_sparks,
        fetch_fred: Callable[[str], str] = fred_download,
        fetch_shiller_page: Callable[[], str] = download_page,
        fetch_shiller_file: Callable[[str], bytes] = download_file,
        attempts: int = 3,
        backoff: float = 1.0,
        pause: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.cache = cache
        self.fetch_quotes, self.fetch_sparks, self.fetch_fred = fetch_quotes, fetch_sparks, fetch_fred
        self.fetch_shiller_page, self.fetch_shiller_file = fetch_shiller_page, fetch_shiller_file
        self.attempts, self.backoff, self.pause, self.sleep, self.clock = attempts, backoff, pause, sleep, clock
        self._running = False
        self._lock = threading.Lock()

    def is_refreshing(self) -> bool:
        with self._lock:
            return self._running

    def _acquire(self) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
            return True

    def _release(self) -> None:
        with self._lock:
            self._running = False

    def start_background(self) -> bool:
        """Lance un rafraîchissement en arrière-plan, sauf s'il y en a déjà un."""
        if not self._acquire():
            return False

        def run():
            try:
                self._refresh()
            except Exception:
                log.exception("Rafraîchissement macro interrompu")
            finally:
                self._release()

        threading.Thread(target=run, name="refresh-macro", daemon=True).start()
        return True

    def refresh_now(self) -> RefreshResult:
        """Rafraîchissement synchrone (commande en ligne)."""
        if not self._acquire():
            raise RuntimeError("Un rafraîchissement macro est déjà en cours")
        try:
            return self._refresh()
        finally:
            self._release()

    def _retry(self, call: Callable, errors: tuple[type[BaseException], ...] = RETRYABLE_ERRORS):
        return with_retry(call, self.attempts, self.backoff, self.sleep, errors=errors)

    def _refresh(self) -> RefreshResult:
        now = self.clock()
        markets, economy, valuation = self.cache.read_macro()
        self._previous = {**markets, **economy, **valuation}
        ok = self._refresh_yahoo(now)
        fred_ok, terms = self._refresh_fred(now)
        terms.update(self._refresh_shiller())
        ok += fred_ok + self._refresh_valuation(now, terms)
        total = len(MARKET_SERIES) + len(ECONOMY_SERIES) + len(RATE_SERIES) + len(VALUATION_SERIES)
        # Réseau coupé : la date de fraîcheur ne bouge pas, la requête suivante relance un rafraîchissement.
        if ok:
            self.cache.set_last_refreshed_at(MACRO_KEY, now)
        log.info("Données macro rafraîchies : %d ok, %d en échec", ok, total - ok)
        return RefreshResult(ok=ok, failed=total - ok)

    def _keep_previous(self, series_id: str) -> None:
        prev = self._previous.get(series_id)
        if prev is not None and prev.as_of is not None:
            self.cache.write_macro_series(prev.model_copy(update={"data_status": "stale"}))

    def _refresh_yahoo(self, now: datetime) -> int:
        defs = [d for d in MARKET_SERIES if d.source == "yahoo"]
        symbols = [d.symbol for d in defs]
        try:
            quotes = self._retry(lambda: self.fetch_quotes(symbols))
        except Exception as exc:
            log.warning("Échec de la cotation macro : %r", exc)
            for d in defs:
                self._keep_previous(d.id)
            return 0

        closes: dict[str, list[list]] = {}
        for batch in batches(symbols, SPARK_BATCH):
            try:
                closes.update(self._retry(lambda: self.fetch_sparks(batch)))
            except Exception as exc:
                log.warning("Échec des historiques macro de %s… : %r", batch[0], exc)

        ok = 0
        for d in defs:
            quote = quotes.get(d.symbol)
            try:
                if quote is None or d.symbol not in closes:
                    raise LookupError(f"{d.symbol} absent de la réponse")
                tz = quote.get("exchangeTimezoneName") or "UTC"
                self.cache.write_macro_series(
                    market_series(d, closed_observations(d, closes[d.symbol], tz, now), now))
                ok += 1
            except Exception as exc:
                log.warning("Échec de la série macro %s : %r", d.id, exc)
                self._keep_previous(d.id)
        return ok

    def _refresh_fred(self, now: datetime) -> tuple[int, dict[str, list]]:
        """Chaque identifiant FRED distinct (marchés, indicateurs, termes de valorisation) est téléchargé une fois,
        dans l'ordre du catalogue. Chaque série de marché ou indicateur est calculé et écrit dès que ses
        identifiants ont tous été demandés ; si l'un a échoué, il garde sa version précédente.
        Renvoie aussi les observations obtenues, en termes `fred:<id>`, pour la valorisation."""
        pending: list[MarketDef | EconomyDef] = [d for d in MARKET_SERIES if d.source == "fred"]
        pending += list(ECONOMY_SERIES) + list(RATE_SERIES)
        ids = list(dict.fromkeys([i for d in pending for i in _fred_ids(d)]
                                 + [i for d in VALUATION_SERIES for i in d.fred_ids]))
        fetched: dict[str, list] = {}
        attempted: set[str] = set()
        ok = 0
        for n, series_id in enumerate(ids):
            if n:
                self.sleep(self.pause)  # FRED coupe les rafales : une requête à la fois, espacées
            attempted.add(series_id)
            try:
                fetched[series_id] = parse_csv(
                    self._retry(lambda: self.fetch_fred(series_id), errors=(FredTransientError,)))
            except Exception as exc:
                log.warning("Échec de la série FRED %s : %r", series_id, exc)
            ready = [d for d in pending if attempted.issuperset(_fred_ids(d))]
            pending = [d for d in pending if d not in ready]
            for d in ready:
                try:
                    if isinstance(d, MarketDef):
                        series = market_series(d, fetched[d.symbol], now)
                    else:
                        series = economy_series(d, economy_observations(d, fetched), now)
                    self.cache.write_macro_series(series)
                    ok += 1
                except Exception as exc:
                    log.warning("Échec de la série macro %s : %r", d.id, exc)
                    self._keep_previous(d.id)
        return ok, {f"fred:{i}": obs for i, obs in fetched.items()}

    def _refresh_shiller(self) -> dict[str, list]:
        """Page d'accueil de shillerdata.com, puis fichier `ie_data.xls` ; en échec, aucun terme `shiller:`."""
        errors = (ShillerTransientError,)
        try:
            url = find_data_url(self._retry(self.fetch_shiller_page, errors=errors))
            data = parse_xls(self._retry(lambda: self.fetch_shiller_file(url), errors=errors))
        except Exception as exc:
            log.warning("Échec du fichier de Robert Shiller : %r", exc)
            return {}
        return {"shiller:price": data.price, "shiller:cape": data.cape, "shiller:ecy": data.excess_cape_yield}

    def _refresh_valuation(self, now: datetime, terms: dict[str, list]) -> int:
        """Indicateurs de valorisation ; l'estimation à date lit le S&P 500 en cache (rafraîchi plus tôt)."""
        sp500 = self.cache.read_macro()[0].get("sp500")
        ok = 0
        for d in VALUATION_SERIES:
            try:
                self.cache.write_macro_series(valuation_series(d, valuation_observations(d, terms), now, sp500))
                ok += 1
            except Exception as exc:
                log.warning("Échec de l'indicateur de valorisation %s : %r", d.id, exc)
                self._keep_previous(d.id)
        return ok


def _fred_ids(d: MarketDef | EconomyDef) -> tuple[str, ...]:
    return (d.symbol,) if isinstance(d, MarketDef) else d.fred_ids


MARKET_NEWS_RETRY_AFTER = timedelta(minutes=15)


class MarketNewsRefresher:
    """Rafraîchissement des actualités marché (proxies Yahoo + flux RSS publics, spec market-news)."""

    def __init__(
        self,
        universe: Universe,
        cache: Cache,
        fetch_yahoo_news: Callable[[str], list[dict]] = fetch_news,
        fetch_rss: Callable[[str], str] = download_rss,
        scorer: JevNewsScorer | None = None,
        proxy_symbols: tuple[str, ...] = PROXY_SYMBOLS,
        rss_feeds: tuple[RssFeedDef, ...] = RSS_FEEDS,
        attempts: int = 3,
        backoff: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.universe, self.cache = universe, cache
        self.fetch_yahoo_news, self.fetch_rss = fetch_yahoo_news, fetch_rss
        self.scorer = scorer or JevNewsScorer()
        self.matcher = UniverseMatcher(universe)
        self.proxy_symbols, self.rss_feeds = proxy_symbols, rss_feeds
        self.attempts, self.backoff, self.sleep, self.clock = attempts, backoff, sleep, clock
        self._running = False
        self._last_failure_at: datetime | None = None
        self._lock = threading.Lock()

    def is_refreshing(self) -> bool:
        with self._lock:
            return self._running

    def in_cooldown(self) -> bool:
        with self._lock:
            if self._last_failure_at is None:
                return False
            return self.clock() - self._last_failure_at < MARKET_NEWS_RETRY_AFTER

    def _acquire(self) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
            return True

    def _release(self) -> None:
        with self._lock:
            self._running = False

    def start_background(self) -> bool:
        if self.in_cooldown() or not self._acquire():
            return False

        def run():
            try:
                self._refresh()
            except Exception:
                log.exception("Rafraîchissement des actualités marché interrompu")
                with self._lock:
                    self._last_failure_at = self.clock()
            finally:
                self._release()

        threading.Thread(target=run, name="refresh-market-news", daemon=True).start()
        return True

    def refresh_now(self) -> RefreshResult:
        if not self._acquire():
            raise RuntimeError("Un rafraîchissement des actualités marché est déjà en cours")
        try:
            return self._refresh()
        finally:
            self._release()

    def _refresh(self) -> RefreshResult:
        now = self.clock()
        raw: list[dict] = []
        ok = 0
        failed = 0

        for symbol in self.proxy_symbols:
            try:
                items = with_retry(lambda s=symbol: self.fetch_yahoo_news(s), self.attempts, self.backoff, self.sleep)
                raw.extend(items)
                ok += 1
            except Exception as exc:
                log.warning("Échec des actualités Yahoo pour %s : %r", symbol, exc)
                failed += 1

        for feed in self.rss_feeds:
            try:
                xml_text = with_retry(
                    lambda u=feed.url: self.fetch_rss(u),
                    self.attempts,
                    self.backoff,
                    self.sleep,
                    errors=(RssTransientError,),
                )
                raw.extend(parse_rss(xml_text, feed.name, default_now=now))
                ok += 1
            except Exception as exc:
                log.warning("Échec du flux RSS %s : %r", feed.name, exc)
                failed += 1

        if ok == 0:
            with self._lock:
                self._last_failure_at = now
            return RefreshResult(ok=0, failed=failed)

        deduped = deduplicate_articles(raw)
        scored = self.scorer.score_batch(deduped, self.matcher, now)
        self.cache.write_market_news(scored)
        self.cache.set_last_refreshed_at(MARKET_NEWS_KEY, now)
        with self._lock:
            self._last_failure_at = None
        return RefreshResult(ok=ok, failed=failed)
