"""Données macro (spec macro-dashboard) : catalogue des séries et calculs purs.

Les séries de marché viennent de Yahoo (appels groupés) ou de FRED ; les indicateurs économiques de FRED ;
les indicateurs de valorisation de FRED et du fichier de Robert Shiller.
"""
import calendar
import statistics
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from app.models import (
    EconomySeriesOut, MacroPoint, MacroSource, MarketSeriesOut, MarketUnit, ValuationEstimate, ValuationSeriesOut,
)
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
    MarketDef("us10y3m", "Pente 10 ans – 3 mois", "rates", "fred", "T10Y3M", "spread"),
    MarketDef("us10y-real", "Taux réel 10 ans (TIPS)", "rates", "fred", "DFII10", "rate"),
    MarketDef("us10y-breakeven", "Point mort d'inflation 10 ans", "rates", "fred", "T10YIE", "rate"),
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
    MarketDef("ig-spread", "Écart investment grade US", "risk", "fred", "BAMLC0A0CM", "spread"),
)

EconomyFrequency = Literal["monthly", "quarterly", "weekly", "policy"]
# net_liquidity : bilan de la Fed − compte du Trésor − reverse repo (`fred_ids` dans cet ordre).
EconomyTransform = Literal["level", "yoy", "diff", "net_liquidity"]
EconomyUnit = Literal["percent", "thousands", "points", "billions", "index"]


@dataclass(frozen=True)
class EconomyDef:
    id: str
    label: str
    group: str
    zone: Literal["us", "ea", "intl"]
    fred_ids: tuple[str, ...]
    frequency: EconomyFrequency
    transform: EconomyTransform
    unit: EconomyUnit


ECONOMY_GROUPS = {
    "growth": "Croissance et emploi",
    "inflation": "Inflation",
    "policy": "Politique monétaire",
    "liquidity": "Liquidité",
}

ECONOMY_SERIES = (
    EconomyDef("us-gdp", "PIB réel (T/T annualisé)", "growth", "us", ("A191RL1Q225SBEA",), "quarterly", "level",
               "percent"),
    EconomyDef("us-payrolls", "Créations d'emplois", "growth", "us", ("PAYEMS",), "monthly", "diff", "thousands"),
    EconomyDef("us-unemployment", "Taux de chômage", "growth", "us", ("UNRATE",), "monthly", "level", "percent"),
    EconomyDef("us-sahm", "Règle de Sahm", "growth", "us", ("SAHMREALTIME",), "monthly", "level", "points"),
    EconomyDef("us-sentiment", "Confiance des consommateurs (Michigan)", "growth", "us", ("UMCSENT",), "monthly",
               "level", "points"),
    EconomyDef("us-cpi", "CPI", "inflation", "us", ("CPIAUCSL",), "monthly", "yoy", "percent"),
    EconomyDef("us-core-cpi", "CPI sous-jacent", "inflation", "us", ("CPILFESL",), "monthly", "yoy", "percent"),
    EconomyDef("us-core-pce", "PCE sous-jacent", "inflation", "us", ("PCEPILFE",), "monthly", "yoy", "percent"),
    EconomyDef("ea-hicp", "HICP", "inflation", "ea", ("CP0000EZ19M086NEST",), "monthly", "yoy", "percent"),
    EconomyDef("fed-funds", "Fed funds (borne haute)", "policy", "us", ("DFEDTARU",), "policy", "level", "percent"),
    EconomyDef("ecb-deposit", "Taux de dépôt BCE", "policy", "ea", ("ECBDFR",), "policy", "level", "percent"),
    EconomyDef("fed-net-liquidity", "Liquidité nette de la Fed", "liquidity", "us", ("WALCL", "WTREGEN", "RRPONTSYD"),
               "weekly", "net_liquidity", "billions"),
    EconomyDef("us-m2", "M2 sur 1 an", "liquidity", "us", ("M2SL",), "monthly", "yoy", "percent"),
    EconomyDef("us-nfci", "Conditions financières (NFCI)", "liquidity", "us", ("NFCI",), "weekly", "level", "index"),
)


# Taux sans risque des devises sans taux de l'onglet Macro (spec product-structurer, « Taux sans risque par devise ») :
# séries mensuelles de l'OCDE sur FRED, récupérées avec les indicateurs, jamais affichées dans l'onglet Macro.
# GBP et INR : taux au jour le jour (la série à 3 mois du Royaume-Uni s'arrête en janvier 2026, l'Inde n'en a pas).
def _rate(currency: str, place: str, fred_id: str, overnight: bool = False) -> EconomyDef:
    tenor = "Taux au jour le jour" if overnight else "Taux interbancaire 3 mois"
    return EconomyDef(f"rate-{currency.lower()}", f"{tenor} {place}", "rates", "intl", (fred_id,), "monthly", "level",
                      "percent")


RATE_SERIES = (
    _rate("JPY", "du Japon", "IR3TIB01JPM156N"),
    _rate("KRW", "de la Corée", "IR3TIB01KRM156N"),
    _rate("GBP", "du Royaume-Uni", "IRSTCI01GBM156N", overnight=True),
    _rate("CHF", "de la Suisse", "IR3TIB01CHM156N"),
    _rate("CAD", "du Canada", "IR3TIB01CAM156N"),
    _rate("AUD", "de l'Australie", "IR3TIB01AUM156N"),
    _rate("CNY", "de la Chine", "IR3TIB01CNM156N"),
    _rate("INR", "de l'Inde", "IRSTCI01INM156N", overnight=True),
    _rate("SEK", "de la Suède", "IR3TIB01SEM156N"),
    _rate("NOK", "de la Norvège", "IR3TIB01NOM156N"),
    _rate("DKK", "du Danemark", "IR3TIB01DKM156N"),
)
SHORT_MONTHS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")


@dataclass(frozen=True)
class ValuationDef:
    id: str
    label: str
    group: str
    unit: Literal["ratio", "percent"]
    frequency: Literal["monthly", "quarterly"]
    decimals: int
    # Termes « source:série » : un seul (lu tel quel), ou deux (rapport terme 1 / terme 2 × `scale`).
    terms: tuple[str, ...]
    scale: float = 1.0
    estimate: bool = False  # estimation à date par le S&P 500 (indicateurs trimestriels)

    @property
    def sources(self) -> list[MacroSource]:
        return list(dict.fromkeys(t.split(":")[0] for t in self.terms))  # type: ignore[misc]

    @property
    def fred_ids(self) -> tuple[str, ...]:
        return tuple(t.split(":")[1] for t in self.terms if t.startswith("fred:"))


VALUATION_GROUPS = {"us-equities": "Valorisation des actions"}

VALUATION_SERIES = (
    ValuationDef("cape", "CAPE de Shiller", "us-equities", "ratio", "monthly", 1, ("shiller:cape",)),
    ValuationDef("excess-cape-yield", "Excess CAPE Yield", "us-equities", "percent", "monthly", 1, ("shiller:ecy",)),
    # Actions (millions de $) / PIB nominal (milliards de $), en % : × 100 / 1 000.
    ValuationDef("buffett", "Indicateur de Buffett", "us-equities", "percent", "quarterly", 1,
                 ("fred:NCBEILQ027S", "fred:GDP"), scale=0.1, estimate=True),
    ValuationDef("tobin-q", "Q de Tobin", "us-equities", "ratio", "quarterly", 2,
                 ("fred:NCBEILQ027S", "fred:TNWMVBSNNCB"), estimate=True),
    ValuationDef("sp500-m2", "S&P 500 / M2", "us-equities", "ratio", "monthly", 3, ("shiller:price", "fred:M2SL")),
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
WEEKLY_HISTORY = timedelta(days=731)
WEEKLY_YEAR = timedelta(weeks=52)  # même jour de la semaine, un an plus tôt


def net_liquidity(balance: list[Observation], treasury: list[Observation], rrp: list[Observation]) -> list[Observation]:
    """Liquidité nette en milliards de dollars, à chaque date du bilan (millions) : moins le compte du Trésor du
    même jour (millions), moins le reverse repo de la dernière observation au plus tard ce jour (milliards).
    Une date sans compte du Trésor ou sans reverse repo est omise."""
    tga = dict(treasury)
    out = []
    for d, v in balance:
        repo = on_or_before(rrp, d)
        if d in tga and repo is not None:
            out.append((d, (v - tga[d]) / 1000 - repo[1]))
    return out


def economy_observations(defn: EconomyDef, fetched: dict[str, list[Observation]]) -> list[Observation]:
    """Observations de l'indicateur, avant transformation, à partir des séries FRED de `fred_ids`."""
    if defn.transform == "net_liquidity":
        return net_liquidity(*(fetched[i] for i in defn.fred_ids))
    return fetched[defn.fred_ids[0]]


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
        raise NoObservationError(defn.id)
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
        raise NoObservationError(defn.id)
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


def _weekly_series(defn: EconomyDef, obs: list[Observation], now: datetime) -> EconomySeriesOut:
    """Indicateur hebdomadaire : période = date de l'observation, précédente = observation précédente."""
    if not obs:
        raise NoObservationError(defn.id)
    period, last = obs[-1]
    previous = obs[-2] if len(obs) > 1 else None
    year_ago = on_or_before(obs, period - WEEKLY_YEAR)
    return EconomySeriesOut(
        id=defn.id, label=defn.label, zone=defn.zone, frequency=defn.frequency, unit=defn.unit,
        last=last,
        period=period,
        previous=previous[1] if previous else None,
        previous_period=previous[0] if previous else None,
        change=last - previous[1] if previous else None,
        year_ago=year_ago[1] if year_ago else None,
        history=[MacroPoint(date=d, value=v) for d, v in obs if d > period - WEEKLY_HISTORY],
        data_status="ok",
        as_of=now,
    )


def economy_series(defn: EconomyDef, obs: list[Observation], now: datetime) -> EconomySeriesOut:
    """`obs` : observations de `economy_observations`, avant transformation."""
    if defn.frequency == "policy":
        return _policy_series(defn, obs, now)
    if defn.frequency == "weekly":
        return _weekly_series(defn, obs, now)
    return _periodic_series(defn, obs, now)


def identity_economy(defn: EconomyDef) -> EconomySeriesOut:
    """Indicateur jamais récupéré : identité seule."""
    return EconomySeriesOut(id=defn.id, label=defn.label, zone=defn.zone, frequency=defn.frequency, unit=defn.unit)


# --- Indicateurs de valorisation ------------------------------------------------

def valuation_observations(defn: ValuationDef, terms: dict[str, list[Observation]]) -> list[Observation]:
    """Valeurs de l'indicateur ; un rapport ne porte que sur les périodes où ses deux termes sont connus."""
    if len(defn.terms) == 1:
        return terms[defn.terms[0]]
    numerator, denominator = terms[defn.terms[0]], dict(terms[defn.terms[1]])
    return [(d, v / denominator[d] * defn.scale) for d, v in numerator if denominator.get(d)]


def percentile(values: list[float]) -> int | None:
    """Part, en %, des valeurs antérieures strictement inférieures à la dernière."""
    *before, last = values
    if not before:
        return None
    return round(100 * sum(v < last for v in before) / len(before))


def thresholds(values: list[float]) -> tuple[float, float, float, float]:
    """D1, Q1, Q3 et D9 de tout l'historique, dernière valeur comprise, par interpolation linéaire comme la médiane."""
    if len(values) == 1:
        return (values[0],) * 4
    deciles = statistics.quantiles(values, n=10, method="inclusive")
    quartiles = statistics.quantiles(values, n=4, method="inclusive")
    return deciles[0], quartiles[0], quartiles[2], deciles[8]


def _estimate(value: float, period: date, sp500: MarketSeriesOut | None) -> ValuationEstimate | None:
    """Valeur officielle × dernière clôture du S&P 500 / clôture au plus tard à la fin du trimestre."""
    if sp500 is None or not sp500.history:
        return None
    closes = [(p.date, p.value) for p in sp500.history]
    quarter_end = _month_end(shift_months(period, 2))
    at_quarter_end = on_or_before(closes, quarter_end)
    last_date, last = closes[-1]
    if at_quarter_end is None or at_quarter_end[1] <= 0:
        return None
    return ValuationEstimate(value=value * last / at_quarter_end[1], date=last_date)


def valuation_series(defn: ValuationDef, obs: list[Observation], now: datetime,
                     sp500: MarketSeriesOut | None = None) -> ValuationSeriesOut:
    """`obs` : valeurs de `valuation_observations` ; `sp500` : la série de marché en cache, pour l'estimation."""
    if not obs:
        raise NoObservationError(defn.id)
    values = [v for _, v in obs]
    period, last = obs[-1]
    decile1, quartile1, quartile3, decile9 = thresholds(values)
    return ValuationSeriesOut(
        id=defn.id, label=defn.label, sources=defn.sources, unit=defn.unit, frequency=defn.frequency,
        decimals=defn.decimals,
        last=last,
        period=period,
        median=statistics.median(values),
        decile1=decile1, quartile1=quartile1, quartile3=quartile3, decile9=decile9,
        percentile=percentile(values),
        since=obs[0][0],
        estimate=_estimate(last, period, sp500) if defn.estimate else None,
        history=[MacroPoint(date=d, value=v) for d, v in obs],
        data_status="ok",
        as_of=now,
    )


def identity_valuation(defn: ValuationDef) -> ValuationSeriesOut:
    """Indicateur jamais récupéré : identité seule."""
    return ValuationSeriesOut(id=defn.id, label=defn.label, sources=defn.sources, unit=defn.unit,
                              frequency=defn.frequency, decimals=defn.decimals)
