"""Politique de tentatives commune aux appels réseau (Yahoo, FRED) : délai croissant sur erreur transitoire."""
import random
from collections.abc import Callable
from typing import TypeVar

from app.source_yahoo import RETRYABLE_ERRORS

T = TypeVar("T")


def with_retry(call: Callable[[], T], attempts: int, backoff: float, sleep: Callable[[float], None],
               errors: tuple[type[BaseException], ...] = RETRYABLE_ERRORS) -> T:
    """`errors` : erreurs retentées ; celles de Yahoo par défaut, celles de FRED pour la macro."""
    for attempt in range(attempts):
        try:
            return call()
        except errors:
            if attempt == attempts - 1:
                raise
            sleep(backoff * 2 ** attempt + random.uniform(0, backoff / 2))
    raise AssertionError("inaccessible")
