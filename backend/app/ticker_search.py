"""Recherche de valeurs auprès de Yahoo Finance (spec ticker-search) : texte normalisé, cache 24 h, échec signalé."""
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from app.cache import Cache
from app.models import SearchResultOut
from app.refresh import utcnow
from app.retry import with_retry
from app.source_yahoo import download_search, normalize_search

MIN_QUERY = 2
FRESH_FOR = timedelta(hours=24)


class SearchUnavailable(Exception):
    """Yahoo n'a pas répondu à une recherche absente du cache, après les nouvelles tentatives."""


def normalize_query(text: str) -> str:
    return text.strip().lower()


class TickerSearch:
    def __init__(self, cache: Cache, universe_tickers: set[str],
                 fetch: Callable[[str], list[dict]] = download_search, attempts: int = 3, backoff: float = 2.0,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], datetime] = utcnow):
        self.cache, self.universe_tickers, self.fetch = cache, universe_tickers, fetch
        self.attempts, self.backoff, self.sleep, self.clock = attempts, backoff, sleep, clock

    def search(self, text: str) -> list[SearchResultOut]:
        """Au plus 8 actions ou indices, dans l'ordre de Yahoo ; liste vide sous 2 caractères, sans appel. Lève
        `SearchUnavailable` si Yahoo échoue et que le cache n'a rien pour ce texte."""
        query = normalize_query(text)
        if len(query) < MIN_QUERY:
            return []
        key = f"search:v2:{query}"  # v2 : indices et type ; une entrée de l'ancienne clé n'est pas relue
        entry = self.cache.read_on_demand(key)
        if entry is not None and self.clock() - entry.as_of <= FRESH_FOR:
            found = entry.payload
        else:
            try:
                found = normalize_search(with_retry(lambda: self.fetch(query), self.attempts, self.backoff, self.sleep))
            except Exception as exc:
                if entry is None:
                    raise SearchUnavailable(query) from exc
                found = entry.payload  # résultat périmé, toujours servi plutôt qu'une erreur
            else:
                self.cache.write_on_demand(key, "search", found, self.clock())
        return [SearchResultOut(**r, in_universe=r["ticker"] in self.universe_tickers) for r in found]
