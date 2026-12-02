"""Actualités d'une valeur : récupérées à la demande, en arrière-plan, et gardées en cache 6 h."""
import logging
import threading
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from app.cache import Cache
from app.models import NewsItem, NewsOut, NewsRecord
from app.refresh import utcnow
from app.retry import with_retry
from app.source_yahoo import fetch_news

log = logging.getLogger(__name__)

NEWS_TTL = timedelta(hours=6)
# Après un échec, pas de nouvelle tentative avant ce délai : sinon chaque interrogation périodique de la page
# (toutes les 2,5 s) relancerait un appel Yahoo.
NEWS_RETRY_AFTER = timedelta(minutes=15)


class NewsFetcher:
    def __init__(
        self,
        cache: Cache,
        fetch: Callable[[str], list[dict]] = fetch_news,
        attempts: int = 3,
        backoff: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = utcnow,
    ):
        self.cache, self.fetch = cache, fetch
        self.attempts, self.backoff, self.sleep, self.clock = attempts, backoff, sleep, clock
        self._running: set[str] = set()
        self._failed_at: dict[str, datetime] = {}
        self._lock = threading.Lock()

    def is_fetching(self, ticker: str) -> bool:
        with self._lock:
            return ticker in self._running

    def news_for(self, ticker: str) -> NewsOut:
        """Actualités en cache ; lance une récupération en arrière-plan si elles manquent ou ont plus de 6 h."""
        record = self.cache.read_news(ticker)
        now = self.clock()
        stale = record is None or now - record.fetched_at > NEWS_TTL
        with self._lock:
            failed_at = self._failed_at.get(ticker)
        if stale and (failed_at is None or now - failed_at >= NEWS_RETRY_AFTER):
            self.start_background(ticker)
        return NewsOut(
            items=record.items if record else [],
            fetched_at=record.fetched_at if record else None,
            refreshing=self.is_fetching(ticker),
        )

    def start_background(self, ticker: str) -> bool:
        """Une seule récupération à la fois par valeur."""
        with self._lock:
            if ticker in self._running:
                return False
            self._running.add(ticker)

        def run():
            try:
                self._fetch(ticker)
                with self._lock:
                    self._failed_at.pop(ticker, None)
            except Exception as exc:
                # Échec : les actualités déjà en cache restent servies ; nouvel essai après NEWS_RETRY_AFTER.
                log.warning("Échec de récupération des actualités de %s : %r", ticker, exc)
                with self._lock:
                    self._failed_at[ticker] = self.clock()
            finally:
                with self._lock:
                    self._running.discard(ticker)

        threading.Thread(target=run, name=f"news-{ticker}", daemon=True).start()
        return True

    def _fetch(self, ticker: str) -> None:
        raw = with_retry(lambda: self.fetch(ticker), self.attempts, self.backoff, self.sleep)
        items = [NewsItem(**item) for item in raw]
        self.cache.write_news(ticker, NewsRecord(items=items, fetched_at=self.clock()))
