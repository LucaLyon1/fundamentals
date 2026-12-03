"""Indicateurs techniques du Technical Analyst (spec terminal-specialists) : calculs purs sur les clôtures quotidiennes.

Aucune lecture de cache ni appel réseau : `snapshot` reçoit une série `[PricePoint]` triée par date et rend les
indicateurs. Un indicateur sans assez d'historique vaut `None`.
"""
from datetime import date
from typing import Literal

from app.models import ApiModel, PricePoint

Trend = Literal["up", "down", "neutral"]
PIVOT_SPAN = 5  # séances de part et d'autre d'un pivot
PIVOT_WINDOW = 126  # séances examinées pour les pivots
LEVELS = 2  # supports et résistances retenus de chaque côté
SLOPE_SESSIONS = 20  # pente de la moyenne 200
RANGE_SESSIONS = 252


class TechnicalSnapshot(ApiModel):
    ticker: str
    currency: str | None = None
    sessions: int
    last_close: float | None = None
    last_date: date | None = None
    sma20: float | None = None
    sma50: float | None = None
    sma200: float | None = None
    vs_sma20: float | None = None  # écart du cours à la moyenne, en %
    vs_sma50: float | None = None
    vs_sma200: float | None = None
    cross50_200: Literal["golden", "death"] | None = None
    cross50_200_date: date | None = None
    rsi14: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    macd_hist: float | None = None
    macd_cross: Literal["bullish", "bearish"] | None = None
    macd_cross_date: date | None = None
    trend: Trend = "neutral"
    supports: list[float] = []  # du plus proche au plus éloigné
    resistances: list[float] = []
    range52w: float | None = None  # 0 au plus bas, 100 au plus haut
    window_high: float | None = None  # plus haut de l'historique fourni
    window_high_date: date | None = None
    from_window_high: float | None = None  # en % (négatif ou nul)


def sma(values: list[float], n: int) -> list[float | None]:
    """Moyenne mobile simple : None tant que la fenêtre n'est pas pleine."""
    out: list[float | None] = [None] * len(values)
    total = 0.0
    for i, v in enumerate(values):
        total += v
        if i >= n:
            total -= values[i - n]
        if i >= n - 1:
            out[i] = total / n
    return out


def ema(values: list[float], n: int) -> list[float | None]:
    """Moyenne mobile exponentielle, initialisée par la moyenne simple de la première fenêtre."""
    out: list[float | None] = [None] * len(values)
    if len(values) < n:
        return out
    k = 2 / (n + 1)
    prev = sum(values[:n]) / n
    out[n - 1] = prev
    for i in range(n, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def rsi(values: list[float], n: int = 14) -> float | None:
    """RSI de Wilder sur la série entière ; 100 si aucune baisse."""
    if len(values) < n + 1:
        return None
    changes = [b - a for a, b in zip(values, values[1:])]
    gain = sum(max(c, 0.0) for c in changes[:n]) / n
    loss = sum(max(-c, 0.0) for c in changes[:n]) / n
    for c in changes[n:]:
        gain = (gain * (n - 1) + max(c, 0.0)) / n
        loss = (loss * (n - 1) + max(-c, 0.0)) / n
    if loss == 0:
        return 100.0
    return 100 - 100 / (1 + gain / loss)


def rsi_series(values: list[float], n: int = 14) -> list[float | None]:
    """RSI de Wilder à chaque séance (None avant la `n + 1`-ième clôture) ; le dernier point vaut `rsi(values)`."""
    out: list[float | None] = [None] * len(values)
    if len(values) < n + 1:
        return out
    changes = [b - a for a, b in zip(values, values[1:])]
    gain = sum(max(c, 0.0) for c in changes[:n]) / n
    loss = sum(max(-c, 0.0) for c in changes[:n]) / n

    def value() -> float:
        return 100.0 if loss == 0 else 100 - 100 / (1 + gain / loss)

    out[n] = value()
    for i, c in enumerate(changes[n:], n + 1):
        gain = (gain * (n - 1) + max(c, 0.0)) / n
        loss = (loss * (n - 1) + max(-c, 0.0)) / n
        out[i] = value()
    return out


def last_cross(diff: list[float | None], dates: list[date]) -> tuple[int, date] | None:
    """Dernier changement de signe d'une différence : (+1 passage au-dessus, −1 en dessous, date)."""
    prev = None
    found = None
    for d, v in zip(dates, diff):
        if v is None:
            continue
        if prev is not None and (prev <= 0 < v or prev >= 0 > v):
            found = (1 if v > 0 else -1, d)
        prev = v
    return found


def pivots(values: list[float], span: int = PIVOT_SPAN, window: int = PIVOT_WINDOW) -> list[float]:
    """Clôtures les plus hautes ou les plus basses à `span` séances de part et d'autre, sur les `window` dernières."""
    start = max(len(values) - window, span)
    found = []
    for i in range(start, len(values) - span):
        around = values[i - span:i + span + 1]
        if values[i] == max(around) or values[i] == min(around):
            found.append(values[i])
    return found


def levels(values: list[float], last: float) -> tuple[list[float], list[float]]:
    """Deux supports (pivots sous le cours) et deux résistances (au-dessus), du plus proche au plus éloigné."""
    found = set(pivots(values))
    supports = sorted((p for p in found if p < last), reverse=True)[:LEVELS]
    resistances = sorted(p for p in found if p > last)[:LEVELS]
    return supports, resistances


def _pct(value: float | None, ref: float | None) -> float | None:
    return (value / ref - 1) * 100 if value is not None and ref else None


def trend(last: float, sma50: float | None, sma200: list[float | None]) -> Trend:
    """Haussière : cours > moyenne 50 > moyenne 200 croissante sur 20 séances ; baissière : l'inverse."""
    now = sma200[-1] if sma200 else None
    before = sma200[-1 - SLOPE_SESSIONS] if len(sma200) > SLOPE_SESSIONS else None
    if sma50 is None or now is None or before is None:
        return "neutral"
    if last > sma50 > now and now > before:
        return "up"
    if last < sma50 < now and now < before:
        return "down"
    return "neutral"


def snapshot(ticker: str, points: list[PricePoint], currency: str | None = None) -> TechnicalSnapshot:
    closes = [p.close for p in points]
    dates = [p.date for p in points]
    if not closes:
        return TechnicalSnapshot(ticker=ticker, currency=currency, sessions=0)
    last = closes[-1]
    s20, s50, s200 = sma(closes, 20), sma(closes, 50), sma(closes, 200)
    cross = last_cross([a - b if a is not None and b is not None else None for a, b in zip(s50, s200)], dates)
    e12, e26 = ema(closes, 12), ema(closes, 26)
    line = [a - b for a, b in zip(e12, e26) if a is not None and b is not None]
    line_dates = dates[len(dates) - len(line):]
    signal = ema(line, 9)
    hist = [m - s if s is not None else None for m, s in zip(line, signal)]
    macd_cross = last_cross(hist, line_dates)
    supports, resistances = levels(closes, last)
    year = closes[-RANGE_SESSIONS:]
    low, high = min(year), max(year)
    top = max(range(len(closes)), key=lambda i: closes[i])
    return TechnicalSnapshot(
        ticker=ticker, currency=currency, sessions=len(closes), last_close=last, last_date=dates[-1],
        sma20=s20[-1], sma50=s50[-1], sma200=s200[-1],
        vs_sma20=_pct(last, s20[-1]), vs_sma50=_pct(last, s50[-1]), vs_sma200=_pct(last, s200[-1]),
        cross50_200=({1: "golden", -1: "death"}[cross[0]] if cross else None),
        cross50_200_date=cross[1] if cross else None,
        rsi14=rsi(closes),
        macd=line[-1] if line else None,
        macd_signal=signal[-1] if signal else None,
        macd_hist=hist[-1] if hist else None,
        macd_cross=({1: "bullish", -1: "bearish"}[macd_cross[0]] if macd_cross else None),
        macd_cross_date=macd_cross[1] if macd_cross else None,
        trend=trend(last, s50[-1], s200),
        supports=supports, resistances=resistances,
        range52w=(last - low) / (high - low) * 100 if len(year) >= 20 and high > low else None,
        window_high=closes[top], window_high_date=dates[top], from_window_high=_pct(last, closes[top]),
    )
