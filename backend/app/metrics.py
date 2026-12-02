"""Indicateurs calculés : fonctions pures, sans accès réseau."""
import math
import statistics
from collections.abc import Sequence

TRADING_DAYS = 252
VOL_WINDOWS = (10, 20, 30, 50)


def consensus_label(score: float | None) -> str | None:
    """Étiquette dérivée du score moyen Yahoo (1 = strong buy, 5 = strong sell)."""
    if score is None:
        return None
    if score < 1.5:
        return "strong_buy"
    if score < 2.5:
        return "buy"
    if score < 3.5:
        return "hold"
    if score < 4.5:
        return "sell"
    return "strong_sell"


def upside(target: float | None, close: float | None) -> tuple[float | None, float | None]:
    """Potentiel absolu et en % de l'objectif de cours par rapport à la clôture."""
    if target is None or close is None or close <= 0:
        return None, None
    diff = target - close
    return diff, diff / close * 100


def day_change(closes: Sequence[float]) -> tuple[float | None, float | None]:
    """Variation absolue et en % de la dernière clôture par rapport à la séance précédente."""
    if len(closes) < 2 or closes[-2] <= 0:
        return None, None
    prev, last = closes[-2], closes[-1]
    return last - prev, (last / prev - 1) * 100


def realized_vol(closes: Sequence[float], n: int) -> float | None:
    """Volatilité annualisée en % des n derniers rendements log journaliers (écart-type échantillon)."""
    if len(closes) < n + 1:
        return None
    window = closes[-(n + 1):]
    returns = [math.log(b / a) for a, b in zip(window, window[1:])]
    return statistics.stdev(returns) * math.sqrt(TRADING_DAYS) * 100
