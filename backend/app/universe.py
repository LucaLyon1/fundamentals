"""Couche légère de l'univers : fonctions pures, de la cotation groupée et des clôtures à `UniverseQuote`."""
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.markets import Constituent, Universe
from app.metrics import consensus_label, day_change, realized_vol
from app.models import FxOut, UniverseQuote
from app.source_yahoo import _dividend_yield, _epoch_date, _num, completed_sessions

# Taux de change de l'euro : symbole Yahoo → devise. Leur cours donne les unités de la devise pour 1 €.
FX_SYMBOLS = {"EURUSD=X": "USD", "EURGBP=X": "GBP", "EURJPY=X": "JPY"}
PERF_1M, PERF_3M = 21, 63  # en séances


def members(universe: Universe) -> list[tuple[str, Constituent]]:
    """Toutes les valeurs de tous les marchés, une seule fois chacune, triées par ticker : `(marché, constituant)`."""
    found: dict[str, tuple[str, Constituent]] = {}
    for market, by_ticker in universe.market_members.items():
        for ticker, c in by_ticker.items():
            found.setdefault(ticker, (market, c))
    return [found[t] for t in sorted(found)]


def identity_quote(market: str, c: Constituent) -> UniverseQuote:
    """Valeur jamais récupérée : identité seule."""
    return UniverseQuote(ticker=c.ticker, name=c.name, market=market, indices=list(c.indices), data_status="unavailable")


def parse_rating(value: Any) -> float | None:
    """Note moyenne des analystes : « 2.0 - Buy » → 2.0."""
    if not isinstance(value, str):
        return None
    try:
        return float(value.split("-")[0].strip())
    except ValueError:
        return None


def fx_from_quotes(quotes: dict[str, dict], as_of: date) -> FxOut:
    rates = {}
    for symbol, currency in FX_SYMBOLS.items():
        rate = _num((quotes.get(symbol) or {}).get("regularMarketPrice"))
        if rate is not None and rate > 0:
            rates[currency] = rate
    return FxOut(date=as_of, rates=rates)


def to_eur(amount: float | None, currency: str | None, fx: FxOut) -> float | None:
    """Montant converti en euros. Les capitalisations des valeurs cotées en pence (GBp) sont publiées
    par Yahoo en livres : on leur applique le taux GBP."""
    if amount is None or currency is None:
        return None
    if currency == "EUR":
        return amount
    rate = fx.rates.get("GBP" if currency == "GBp" else currency)
    return amount / rate if rate else None


def _pct(value: float | None, ref: float | None) -> float | None:
    if value is None or ref is None or ref <= 0:
        return None
    return (value / ref - 1) * 100


def _perf(closes: list[float], sessions: int) -> float | None:
    return _pct(closes[-1], closes[-1 - sessions]) if len(closes) > sessions else None


def _next_earnings(quote: dict, tz: ZoneInfo, today: date) -> date | None:
    d = _epoch_date(quote.get("earningsTimestampStart"), tz) or _epoch_date(quote.get("earningsTimestamp"), tz)
    return d if d is not None and d >= today else None


def light_quote(market: str, c: Constituent, quote: dict, closes: list[list], fx: FxOut, now: datetime) -> UniverseQuote:
    tz_name = quote.get("exchangeTimezoneName") or "UTC"
    tz = ZoneInfo(tz_name)
    sessions = completed_sessions(closes, tz_name, now)
    values = [v for _, v in sessions]
    last = values[-1] if values else None
    high, low = _num(quote.get("fiftyTwoWeekHigh")), _num(quote.get("fiftyTwoWeekLow"))
    from_high, from_low = _pct(last, high), _pct(last, low)
    score = parse_rating(quote.get("averageAnalystRating"))
    market_cap = _num(quote.get("marketCap"))
    return UniverseQuote(
        ticker=c.ticker,
        name=quote.get("longName") or quote.get("shortName") or c.name,
        market=market,
        indices=list(c.indices),
        currency=quote.get("currency"),
        market_cap=market_cap,
        market_cap_eur=to_eur(market_cap, quote.get("currency"), fx),
        pe=_num(quote.get("trailingPE")),
        forward_pe=_num(quote.get("forwardPE")),
        price_to_book=_num(quote.get("priceToBook")),
        dividend_yield=_dividend_yield(quote),
        recommendation_score=score,
        recommendation_label=consensus_label(score),
        next_earnings_date=_next_earnings(quote, tz, now.astimezone(tz).date()),
        fifty_two_week_high=high,
        fifty_two_week_low=low,
        last_close=last,
        last_close_date=sessions[-1][0] if sessions else None,
        day_change_pct=day_change(values)[1],
        vol10=realized_vol(values, 10),
        vol30=realized_vol(values, 30),
        vol50=realized_vol(values, 50),
        vol252=realized_vol(values, 252),
        perf1m=_perf(values, PERF_1M),
        perf3m=_perf(values, PERF_3M),
        # La clôture d'une séance terminée reste entre les bornes de 52 semaines.
        from_high52w=min(from_high, 0.0) if from_high is not None else None,
        from_low52w=max(from_low, 0.0) if from_low is not None else None,
        from_ma200=_pct(last, _num(quote.get("twoHundredDayAverage"))),
        data_status="ok",
        as_of=now,
    )
