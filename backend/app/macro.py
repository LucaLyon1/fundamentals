"""Données macro (spec macro-dashboard) : catalogue des séries et calculs purs.

Les séries de marché viennent de Yahoo (appels groupés) ou de FRED ; les indicateurs économiques de FRED.
"""
import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from app.models import EconomySeriesOut, MacroPoint, MacroSource, MarketSeriesOut, MarketUnit
from app.source_yahoo import completed_sessions

Observation = tuple[date, float]


class NoObservationError(Exception):
    """La source n'a renvoyé aucune observation exploitable pour cette série."""


# --- Catalogue ----------------------------------------------------------------

@dataclass(frozen=True)
class MarketDef:
    id: str
    label: str
    group: str
    source: MacroSource
    symbol: str  # symbole Yahoo ou identifiant FRED
    unit: MarketUnit
    continuous: bool = False  # cotation continue (devises, Bitcoin) : seule la journée en cours est écartée


MARKET_GROUPS = {
    "equities": "Indices actions",
    "rates": "Taux américains",
    "fx": "Devises et crypto",
    "commodities": "Matières premières",
    "risk": "Risque",
}

MARKET_SERIES = (
    MarketDef("sp500", "S&P 500", "equities", "yahoo", "^GSPC", "price"),
    MarketDef("nasdaq100", "Nasdaq 100", "equities", "yahoo", "^NDX", "price"),
    MarketDef("eurostoxx50", "Euro Stoxx 50", "equities", "yahoo", "^STOXX50E", "price"),
    MarketDef("cac40", "CAC 40", "equities", "yahoo", "^FCHI", "price"),
    MarketDef("dax", "DAX", "equities", "yahoo", "^GDAXI", "price"),
    MarketDef("ftse100", "FTSE 100", "equities", "yahoo", "^FTSE", "price"),
    MarketDef("nikkei225", "Nikkei 225", "equities", "yahoo", "^N225", "price"),
    MarketDef("us3m", "3 mois", "rates", "yahoo", "^IRX", "rate"),
    MarketDef("us2y", "2 ans", "rates", "fred", "DGS2", "rate"),
    MarketDef("us5y", "5 ans", "rates", "yahoo", "^FVX", "rate"),
    MarketDef("us10y", "10 ans", "rates", "yahoo", "^TNX", "rate"),
    MarketDef("us30y", "30 ans", "rates", "yahoo", "^TYX", "rate"),
    MarketDef("us2s10s", "Pente 10 ans – 2 ans", "rates", "fred", "T10Y2Y", "spread"),
    MarketDef("dxy", "Dollar Index", "fx", "yahoo", "DX-Y.NYB", "price"),
    MarketDef("eurusd", "EUR/USD", "fx", "yahoo", "EURUSD=X", "price", continuous=True),
    MarketDef("gbpusd", "GBP/USD", "fx", "yahoo", "GBPUSD=X", "price", continuous=True),
    MarketDef("usdjpy", "USD/JPY", "fx", "yahoo", "USDJPY=X", "price", continuous=True),
    MarketDef("bitcoin", "Bitcoin", "fx", "yahoo", "BTC-USD", "price", continuous=True),
    MarketDef("wti", "Pétrole WTI", "commodities", "yahoo", "CL=F", "price"),
    MarketDef("brent", "Pétrole Brent", "commodities", "yahoo", "BZ=F", "price"),
    MarketDef("natgas", "Gaz naturel", "commodities", "yahoo", "NG=F", "price"),
    MarketDef("gold", "Or", "commodities", "yahoo", "GC=F", "price"),
    MarketDef("silver", "Argent", "commodities", "yahoo", "SI=F", "price"),
    MarketDef("copper", "Cuivre", "commodities", "yahoo", "HG=F", "price"),
    MarketDef("vix", "VIX", "risk", "yahoo", "^VIX", "index"),
    MarketDef("hy-spread", "Écart high yield US", "risk", "fred", "BAMLH0A0HYM2", "spread"),
)

EconomyFrequency = Literal["monthly", "quarterly", "policy"]
EconomyTransform = Literal["level", "yoy", "diff"]
EconomyUnit = Literal["percent", "thousands", "points"]


@dataclass(frozen=True)
class EconomyDef:
    id: str
    label: str
    group: str
    zone: Literal["us", "ea"]
    fred_id: str
    frequency: EconomyFrequency
    transform: EconomyTransform
    unit: EconomyUnit


ECONOMY_GROUPS = {
    "growth": "Croissance et emploi",
    "inflation": "Inflation",
    "policy": "Politique monétaire",
}

ECONOMY_SERIES = (
    EconomyDef("us-gdp", "PIB réel (T/T annualisé)", "growth", "us", "A191RL1Q225SBEA", "quarterly", "level", "percent"),
    EconomyDef("us-payrolls", "Créations d'emplois", "growth", "us", "PAYEMS", "monthly", "diff", "thousands"),
    EconomyDef("us-unemployment", "Taux de chômage", "growth", "us", "UNRATE", "monthly", "level", "percent"),
    EconomyDef("us-sentiment", "Confiance des consommateurs (Michigan)", "growth", "us", "UMCSENT", "monthly", "level",
               "points"),
    EconomyDef("us-cpi", "CPI", "inflation", "us", "CPIAUCSL", "monthly", "yoy", "percent"),
    EconomyDef("us-core-cpi", "CPI sous-jacent", "inflation", "us", "CPILFESL", "monthly", "yoy", "percent"),
    EconomyDef("us-core-pce", "PCE sous-jacent", "inflation", "us", "PCEPILFE", "monthly", "yoy", "percent"),
    EconomyDef("ea-hicp", "HICP", "inflation", "ea", "CP0000EZ19M086NEST", "monthly", "yoy", "percent"),
    EconomyDef("fed-funds", "Fed funds (borne haute)", "policy", "us", "DFEDTARU", "policy", "level", "percent"),
    EconomyDef("ecb-deposit", "Taux de dépôt BCE", "policy", "ea", "ECBDFR", "policy", "level", "percent"),
)


# --- Dates --------------------------------------------------------------------

def shift_months(d: date, months: int) -> date:
    """Même jour, `months` mois plus tôt (négatif) ou plus tard, borné à la fin du mois (31 mars − 1 mois → 28 ou 29 février)."""
    index = d.year * 12 + d.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def on_or_before(obs: list[Observation], target: date) -> Observation | None:
    """Dernière observation datée au plus tard de `target` (observations dans l'ordre chronologique)."""
    found = None
    for o in obs:
        if o[0] > target:
            break
        found = o
    return found


# --- Séries de marché ---------------------------------------------------------

def closed_observations(defn: MarketDef, closes: list[list], tz_name: str, now: datetime) -> list[Observation]:
    """Clôtures Yahoo des séances terminées. Cotation continue : on écarte seulement la journée en cours,
    dans le fuseau de cotation ; sinon, règle des séances closes des actions."""
    if defn.continuous:
        today = now.astimezone(ZoneInfo(tz_name)).date()
        return [(d, v) for d, v in ((date.fromisoformat(d), float(v)) for d, v in closes) if d < today]
    return completed_sessions(closes, tz_name, now)


def _change(unit: MarketUnit, last: float, ref: Observation | None) -> float | None:
    if ref is None:
        return None
    if unit in ("rate", "spread"):
        return (last - ref[1]) * 100  # points de base
    return (last / ref[1] - 1) * 100 if ref[1] > 0 else None


def market_series(defn: MarketDef, obs: list[Observation], now: datetime) -> MarketSeriesOut:
    if not obs:
        raise NoObservationError(defn.symbol)
    last_date, last = obs[-1]
    year_ago = shift_months(last_date, -12)
    ref = lambda target: on_or_before(obs, target)  # noqa: E731
    return MarketSeriesOut(
        id=defn.id,
        label=defn.label,
        source=defn.source,
        unit=defn.unit,
        last=last,
        last_date=last_date,
        change_1d=_change(defn.unit, last, obs[-2] if len(obs) > 1 else None),
        change_1w=_change(defn.unit, last, ref(last_date - timedelta(days=7))),
        change_1m=_change(defn.unit, last, ref(shift_months(last_date, -1))),
        change_ytd=_change(defn.unit, last, ref(date(last_date.year - 1, 12, 31))),
        change_1y=_change(defn.unit, last, ref(year_ago)),
        history=[MacroPoint(date=d, value=v) for d, v in obs if d >= year_ago],
        data_status="ok",
        as_of=now,
    )


def identity_market(defn: MarketDef) -> MarketSeriesOut:
    """Série jamais récupérée : identité seule."""
    return MarketSeriesOut(id=defn.id, label=defn.label, source=defn.source, unit=defn.unit)


# --- Indicateurs économiques ----------------------------------------------------

HISTORY_MONTHS = 24


def _transformed(defn: EconomyDef, obs: list[Observation]) -> list[Observation]:
    """Valeurs calculées, datées du 1er jour du mois ou du trimestre (dates FRED). Une valeur dont la période
    de référence manque est absente, sans décaler les autres."""
    values = dict(obs)
    out = []
    for d, v in obs:
        if defn.transform == "yoy":
            ref = values.get(shift_months(d, -12))
            if ref:
                out.append((d, (v / ref - 1) * 100))
        elif defn.transform == "diff":
            ref = values.get(shift_months(d, -1))
            if ref is not None:
                out.append((d, v - ref))
        else:
            out.append((d, v))
    return out


def _periodic_series(defn: EconomyDef, obs: list[Observation], now: datetime) -> EconomySeriesOut:
    series = _transformed(defn, obs)
    if not series:
        raise NoObservationError(defn.fred_id)
    values = dict(series)
    period, last = series[-1]
    previous_period = shift_months(period, -3 if defn.frequency == "quarterly" else -1)
    previous = values.get(previous_period)
    start = shift_months(period, -HISTORY_MONTHS)
    return EconomySeriesOut(
        id=defn.id, label=defn.label, zone=defn.zone, frequency=defn.frequency, unit=defn.unit,
        last=last,
        period=period,
        previous=previous,
        previous_period=previous_period,
        change=last - previous if previous is not None else None,
        year_ago=values.get(shift_months(period, -12)),
        history=[MacroPoint(date=d, value=v) for d, v in series if d > start],
        data_status="ok",
        as_of=now,
    )


def _run_start(obs: list[Observation], end: int) -> int:
    """Indice du début de la plage de valeurs égales qui finit en `end`."""
    i = end
    while i > 0 and obs[i - 1][1] == obs[end][1]:
        i -= 1
    return i


def _month_end(d: date) -> date:
    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def _policy_series(defn: EconomyDef, obs: list[Observation], now: datetime) -> EconomySeriesOut:
    """Taux directeur, série quotidienne en marches d'escalier : niveau actuel, date et sens du dernier changement."""
    if not obs:
        raise NoObservationError(defn.fred_id)
    last_date, last = obs[-1]
    start = _run_start(obs, len(obs) - 1)
    previous = obs[start - 1][1] if start > 0 else None
    previous_period = obs[_run_start(obs, start - 1)][0] if start > 0 else None
    year_ago = on_or_before(obs, shift_months(last_date, -12))
    # Niveau de fin de mois sur 24 mois ; le mois en cours est daté de la dernière observation.
    months = [_month_end(shift_months(last_date.replace(day=1), -k)) for k in range(HISTORY_MONTHS - 1, -1, -1)]
    history = []
    for m in months:
        point = on_or_before(obs, min(m, last_date))
        if point is not None:
            history.append(MacroPoint(date=min(m, last_date), value=point[1]))
    return EconomySeriesOut(
        id=defn.id, label=defn.label, zone=defn.zone, frequency=defn.frequency, unit=defn.unit,
        last=last,
        period=obs[start][0],
        previous=previous,
        previous_period=previous_period,
        change=(last - previous) * 100 if previous is not None else None,  # points de base
        year_ago=year_ago[1] if year_ago else None,
        history=history,
        data_status="ok",
        as_of=now,
    )


def economy_series(defn: EconomyDef, obs: list[Observation], now: datetime) -> EconomySeriesOut:
    if defn.frequency == "policy":
        return _policy_series(defn, obs, now)
    return _periodic_series(defn, obs, now)


def identity_economy(defn: EconomyDef) -> EconomySeriesOut:
    """Indicateur jamais récupéré : identité seule."""
    return EconomySeriesOut(id=defn.id, label=defn.label, zone=defn.zone, frequency=defn.frequency, unit=defn.unit)
