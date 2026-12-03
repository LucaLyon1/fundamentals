"""Source Yahoo Finance : seul module qui importe yfinance.

- `download(ticker)` fait les appels réseau et renvoie un payload JSON-sérialisable
  (c'est aussi le format des fixtures de test).
- `normalize(payload, now)` est pure : elle transforme ce payload en `RawQuote`.
"""
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import yfinance as yf
from yfinance.data import YfData
from curl_cffi.requests.exceptions import RequestException
from yfinance.exceptions import YFDataException, YFRateLimitError

# Erreurs transitoires (rate-limit, réseau) qui justifient une nouvelle tentative.
RETRYABLE_ERRORS = (YFRateLimitError, RequestException, ConnectionError, TimeoutError)
# Limitation de débit de Yahoo, distinguée des autres échecs par le compte-gouttes.
RATE_LIMIT_ERRORS = (YFRateLimitError,)

INFO_KEYS = (
    "longName", "shortName", "sector", "currency", "financialCurrency", "exchangeTimezoneName",
    "trailingPE", "trailingEps", "trailingPegRatio", "pegRatio", "marketCap",
    "dividendYield", "dividendRate", "trailingAnnualDividendRate", "exDividendDate",
    "recommendationMean", "numberOfAnalystOpinions", "targetMeanPrice",
    "earningsTimestamp", "earningsTimestampStart", "earningsTimestampEnd",
    # Données approfondies et fourchette des objectifs (page d'une valeur)
    "totalRevenue", "revenueGrowth", "earningsGrowth", "grossMargins", "operatingMargins", "profitMargins",
    "totalDebt", "totalCash", "debtToEquity", "freeCashflow", "returnOnEquity", "beta",
    "fiftyTwoWeekHigh", "fiftyTwoWeekLow", "targetLowPrice", "targetHighPrice", "targetMedianPrice",
)

# Données approfondies : clé de sortie → (clé Yahoo, facteur). Les fractions passent en %, `debtToEquity`
# (en % chez Yahoo) devient un ratio ; les montants ne sont pas convertis.
DETAIL_FIELDS = {
    "total_revenue": ("totalRevenue", 1),
    "revenue_growth": ("revenueGrowth", 100),
    "earnings_growth": ("earningsGrowth", 100),
    "gross_margin": ("grossMargins", 100),
    "operating_margin": ("operatingMargins", 100),
    "profit_margin": ("profitMargins", 100),
    "return_on_equity": ("returnOnEquity", 100),
    "total_debt": ("totalDebt", 1),
    "total_cash": ("totalCash", 1),
    "debt_to_equity": ("debtToEquity", 0.01),
    "free_cashflow": ("freeCashflow", 1),
    "beta": ("beta", 1),
    "fifty_two_week_high": ("fiftyTwoWeekHigh", 1),
    "fifty_two_week_low": ("fiftyTwoWeekLow", 1),
}
TREND_PERIODS = ("-3m", "-2m", "-1m", "0m")  # du plus ancien au plus récent
VOTE_KEYS = ("strongBuy", "buy", "hold", "sell", "strongSell")

# Heure de clôture locale par fuseau de place, plus une marge pour la publication de la barre journalière.
CLOSE_TIMES = {
    "America/New_York": time(16, 0),
    "Europe/London": time(16, 30),
    "Asia/Tokyo": time(15, 30),
}
DEFAULT_EUROPE_CLOSE = time(17, 30)
CLOSE_MARGIN = timedelta(minutes=20)


class NoDataError(Exception):
    """Yahoo n'a renvoyé aucune donnée exploitable pour ce ticker."""


@dataclass(frozen=True)
class RawQuote:
    name: str | None
    sector: str | None
    currency: str | None
    financial_currency: str | None
    pe: float | None
    eps: float | None
    peg: float | None
    market_cap: float | None
    dividend_yield: float | None
    ex_dividend_date: date | None
    recommendation_score: float | None
    analyst_count: int | None
    breakdown: dict[str, int] | None
    target_price: float | None
    sessions: list[tuple[date, float]]  # séances closes, de la plus ancienne à la plus récente
    last_close: float
    last_close_date: date
    next_earnings_date: date | None
    details: dict[str, float | None]
    consensus_trend: list[dict]  # {period, strongBuy, buy, hold, sell, strongSell}
    target_range: dict[str, float | None]  # {low, mean, median, high}

    @property
    def closes(self) -> list[float]:
        return [c for _, c in self.sessions]


# --- Réseau -----------------------------------------------------------------

def _jsonable(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def download(ticker: str) -> dict:
    tk = yf.Ticker(ticker)
    info = tk.info or {}
    hist = tk.history(period="6mo", interval="1d", auto_adjust=False)
    closes = [[ts.date().isoformat(), float(c)] for ts, c in hist["Close"].dropna().items()] if not hist.empty else []
    recs = tk.recommendations
    recs = recs.to_dict("records") if recs is not None and not recs.empty else []
    calendar = tk.calendar or {}
    return {
        "ticker": ticker,
        "info": {k: info.get(k) for k in INFO_KEYS},
        "closes": closes,
        "recommendations": recs,
        "calendar": {k: _jsonable(v) for k, v in calendar.items()},
    }


def fetch_raw(ticker: str) -> RawQuote:
    return normalize(download(ticker), datetime.now(timezone.utc))


def _frame(df: Any) -> dict:
    """DataFrame Yahoo (lignes = postes, colonnes = exercices) → `{columns: [dates ISO], rows: {poste: [valeurs]}}`."""
    if df is None or df.empty:
        return {"columns": [], "rows": {}}
    return {
        "columns": [ts.date().isoformat() for ts in df.columns],
        "rows": {str(name): [_num(v) for v in values] for name, values in zip(df.index, df.values.tolist())},
    }


def download_financials(ticker: str) -> dict:
    """États financiers annuels (Terminal, fetch à la demande) : trois appels Yahoo."""
    tk = yf.Ticker(ticker)
    return {
        "ticker": ticker,
        "income": _frame(tk.income_stmt),
        "balance": _frame(tk.balance_sheet),
        "cashflow": _frame(tk.cashflow),
    }


def download_history(ticker: str, period: str) -> list[list]:
    """Clôtures quotidiennes sur `period` (`2y`, `5y`) : `[[date ISO, clôture], …]`."""
    hist = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False)
    return [[ts.date().isoformat(), float(c)] for ts, c in hist["Close"].dropna().items()] if not hist.empty else []


def fetch_news(ticker: str) -> list[dict]:
    """Actualités d'une valeur (un appel Yahoo), normalisées."""
    return normalize_news(yf.Ticker(ticker).news or [])


# --- Appels groupés (couche légère de l'univers) ------------------------------

QUOTE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"
SPARK_URL = "https://query1.finance.yahoo.com/v7/finance/spark"
SPARK_BATCH = 20  # nombre maximal de valeurs par requête d'historiques


def batches(symbols: list[str], size: int) -> list[list[str]]:
    return [symbols[i:i + size] for i in range(0, len(symbols), size)]


def _session(session: Any) -> Any:
    # La session de yfinance gère cookies, crumb et user-agent.
    return session if session is not None else YfData()


def fetch_quotes(symbols: list[str], session: Any = None) -> dict[str, dict]:
    """Cotation groupée : une seule requête pour tous les symboles. Renvoie la cotation brute par symbole."""
    payload = _session(session).get_raw_json(QUOTE_URL, params={"symbols": ",".join(symbols), "formatted": "false"})
    return {q["symbol"]: q for q in payload["quoteResponse"]["result"]}


def fetch_sparks(symbols: list[str], range: str = "6mo", session: Any = None) -> dict[str, list[list]]:
    """Clôtures quotidiennes par historiques groupés, une requête par paquet de 20 symboles."""
    out: dict[str, list[list]] = {}
    for batch in batches(symbols, SPARK_BATCH):
        payload = _session(session).get_raw_json(
            SPARK_URL, params={"symbols": ",".join(batch), "range": range, "interval": "1d"})
        out.update(parse_spark(payload))
    return out


def parse_spark(payload: dict) -> dict[str, list[list]]:
    """Clôtures `[[date ISO, clôture], …]` par symbole, datées dans le fuseau de la place de cotation.
    Les clôtures absentes sont écartées ; un symbole sans réponse est omis."""
    out: dict[str, list[list]] = {}
    for result in (payload.get("spark") or {}).get("result") or []:
        response = (result.get("response") or [None])[0]
        if not response:
            continue
        tz = ZoneInfo(response["meta"].get("exchangeTimezoneName") or "UTC")
        closes = (response.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
        out[result["symbol"]] = [
            [datetime.fromtimestamp(ts, tz).date().isoformat(), float(c)]
            for ts, c in zip(response.get("timestamp") or [], closes)
            if _num(c) is not None
        ]
    return out


# --- Normalisation (pure) ---------------------------------------------------

def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def _close_time(tz_name: str) -> time:
    if tz_name in CLOSE_TIMES:
        return CLOSE_TIMES[tz_name]
    return DEFAULT_EUROPE_CLOSE


def completed_sessions(closes: list[list], tz_name: str, now: datetime) -> list[tuple[date, float]]:
    """Écarte la barre du jour si la séance locale n'est pas terminée (clôture + marge)."""
    rows = [(date.fromisoformat(d), float(c)) for d, c in closes]
    tz = ZoneInfo(tz_name)
    local_now = now.astimezone(tz)
    if rows and rows[-1][0] >= local_now.date():
        session_end = datetime.combine(local_now.date(), _close_time(tz_name), tz) + CLOSE_MARGIN
        if local_now < session_end:
            rows = rows[:-1]
    return rows


def _dividend_yield(info: dict) -> float | None:
    """Rendement en % (yfinance 1.8 le fournit déjà en %). 0 si la société ne verse rien."""
    yld = _num(info.get("dividendYield"))
    if yld is not None:
        return yld
    pays = any((_num(info.get(k)) or 0) > 0 for k in ("dividendRate", "trailingAnnualDividendRate"))
    return None if pays else 0.0


def _epoch_date(value: Any, tz: ZoneInfo) -> date | None:
    v = _num(value)
    return datetime.fromtimestamp(v, tz).date() if v is not None else None


def _next_earnings(info: dict, calendar: dict, tz: ZoneInfo, today: date) -> date | None:
    candidates = [date.fromisoformat(d[:10]) for d in calendar.get("Earnings Date") or [] if isinstance(d, str)]
    for key in ("earningsTimestampStart", "earningsTimestamp"):
        d = _epoch_date(info.get(key), tz)
        if d is not None:
            candidates.append(d)
    future = [d for d in candidates if d >= today]
    return min(future) if future else None


def _votes(row: dict) -> dict[str, int]:
    return {k: int(row.get(k) or 0) for k in VOTE_KEYS}


def _breakdown(recommendations: list[dict]) -> dict[str, int] | None:
    row = next((r for r in recommendations if r.get("period") == "0m"), None)
    return _votes(row) if row is not None else None


def _consensus_trend(recommendations: list[dict]) -> list[dict]:
    by_period = {r.get("period"): r for r in recommendations}
    return [{"period": p, **_votes(by_period[p])} for p in TREND_PERIODS if p in by_period]


def _details(info: dict) -> dict[str, float | None]:
    out = {}
    for field, (key, factor) in DETAIL_FIELDS.items():
        v = _num(info.get(key))
        out[field] = v * factor if v is not None else None
    return out


def normalize(payload: dict, now: datetime) -> RawQuote:
    info = payload.get("info") or {}
    tz_name = info.get("exchangeTimezoneName") or "UTC"
    tz = ZoneInfo(tz_name)
    sessions = completed_sessions(payload.get("closes") or [], tz_name, now)
    if not sessions:
        raise NoDataError(payload.get("ticker"))

    ex_div = _epoch_date(info.get("exDividendDate"), ZoneInfo("UTC"))
    if ex_div is None and isinstance(payload.get("calendar", {}).get("Ex-Dividend Date"), str):
        ex_div = date.fromisoformat(payload["calendar"]["Ex-Dividend Date"][:10])

    count = _num(info.get("numberOfAnalystOpinions"))
    peg = _num(info.get("trailingPegRatio"))
    return RawQuote(
        name=info.get("longName") or info.get("shortName"),
        sector=info.get("sector"),
        currency=info.get("currency"),
        financial_currency=info.get("financialCurrency"),
        pe=_num(info.get("trailingPE")),
        eps=_num(info.get("trailingEps")),
        peg=peg if peg is not None else _num(info.get("pegRatio")),
        market_cap=_num(info.get("marketCap")),
        dividend_yield=_dividend_yield(info),
        ex_dividend_date=ex_div,
        recommendation_score=_num(info.get("recommendationMean")),
        analyst_count=int(count) if count is not None else None,
        breakdown=_breakdown(payload.get("recommendations") or []),
        target_price=_num(info.get("targetMeanPrice")),
        sessions=sessions,
        last_close=sessions[-1][1],
        last_close_date=sessions[-1][0],
        next_earnings_date=_next_earnings(info, payload.get("calendar") or {}, tz, now.astimezone(tz).date()),
        details=_details(info),
        consensus_trend=_consensus_trend(payload.get("recommendations") or []),
        target_range={
            "low": _num(info.get("targetLowPrice")),
            "mean": _num(info.get("targetMeanPrice")),
            "median": _num(info.get("targetMedianPrice")),
            "high": _num(info.get("targetHighPrice")),
        },
    )


# --- Actualités (pure) -------------------------------------------------------

NEWS_LIMIT = 10


def _parse_utc(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def normalize_news(payload: list[dict]) -> list[dict]:
    """Articles `{title, publisher, published_at, url, summary}`, du plus récent au plus ancien, 10 au plus.
    Un article sans titre, sans lien ou sans date exploitable est écarté, de même qu'un doublon
    (même lien ou même titre : Yahoo renvoie parfois deux fois le même article)."""
    items = []
    seen: set[str] = set()
    for raw in payload:
        c = raw.get("content") if isinstance(raw.get("content"), dict) else raw
        links = [c.get(k) for k in ("clickThroughUrl", "canonicalUrl")]
        url = next((l["url"] for l in links if isinstance(l, dict) and l.get("url")), None)
        title = c.get("title")
        published = _parse_utc(c.get("pubDate") or c.get("displayTime"))
        if not title or not url or published is None or url in seen or title in seen:
            continue
        seen.update((url, title))
        provider = c.get("provider") if isinstance(c.get("provider"), dict) else {}
        items.append({
            "title": title,
            "publisher": provider.get("displayName"),
            "published_at": published,
            "url": url,
            "summary": c.get("summary") or None,
        })
    items.sort(key=lambda i: i["published_at"], reverse=True)
    return items[:NEWS_LIMIT]


# --- États financiers (pure) -----------------------------------------------------

# Postes retenus par état : (clé Yahoo, libellé affiché).
STATEMENT_LINES = {
    "income": (("Total Revenue", "Chiffre d'affaires"), ("Gross Profit", "Marge brute"),
               ("Operating Income", "Résultat opérationnel"), ("Net Income", "Résultat net"),
               ("Diluted EPS", "BPA dilué")),
    "balance": (("Total Assets", "Total actif"), ("Cash And Cash Equivalents", "Trésorerie"),
                ("Total Debt", "Dette totale"), ("Stockholders Equity", "Capitaux propres"),
                ("Ordinary Shares Number", "Nombre d'actions")),
    "cashflow": (("Operating Cash Flow", "Flux de trésorerie opérationnel"),
                 ("Capital Expenditure", "Investissements"), ("Free Cash Flow", "Free cash flow")),
}
STATEMENT_YEARS = 4


def normalize_financials(payload: dict) -> dict:
    """`{periods: [dates ISO, du plus récent au plus ancien], lines: [{statement, line, label, values}]}`.
    Au plus 4 exercices ; un poste absent de Yahoo est omis, un exercice manquant vaut null."""
    periods = sorted({d for s in STATEMENT_LINES for d in (payload.get(s) or {}).get("columns", [])},
                     reverse=True)[:STATEMENT_YEARS]
    lines = []
    for statement, wanted in STATEMENT_LINES.items():
        frame = payload.get(statement) or {}
        columns, rows = frame.get("columns", []), frame.get("rows", {})
        for key, label in wanted:
            if key not in rows:
                continue
            by_date = dict(zip(columns, rows[key]))
            values = [_num(by_date.get(p)) for p in periods]
            if any(v is not None for v in values):
                lines.append({"statement": statement, "line": key, "label": label, "values": values})
    return {"periods": periods, "lines": lines}


# --- Révisions des analystes (spec analyst-revisions) ----------------------------

REVISION_DAYS = 90  # actions des courtiers gardées
ACTION_CODES = ("up", "down", "init", "main", "reit")
EPS_PERIODS = ("0q", "+1q", "0y", "+1y")


def _rows_by_period(df: Any) -> dict[str, dict]:
    return {} if df is None or df.empty else {str(p): row for p, row in df.to_dict("index").items()}


def download_revisions(ticker: str) -> dict:
    """Actions des courtiers et tendance des estimations de BPA : deux appels Yahoo (les deux lectures
    de BPA partagent le module `earningsTrend`, mis en cache dans le `Ticker`)."""
    tk = yf.Ticker(ticker)
    try:
        df = tk.upgrades_downgrades
    except YFDataException:  # historique vide
        df = None
    actions = [] if df is None or df.empty else [
        {"date": ts.date().isoformat(), **row}
        for ts, row in zip(df.index, df.to_dict("records"))
    ]
    return {
        "ticker": ticker,
        "actions": actions,
        "eps_trend": _rows_by_period(tk.get_eps_trend()),
        "eps_revisions": _rows_by_period(tk.get_eps_revisions()),
    }


def _target(value: Any) -> float | None:
    v = _num(value)
    return v if v else None  # Yahoo met 0 quand il n'a pas l'objectif


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def normalize_revisions(payload: dict, today: date) -> dict:
    """`{actions, eps}` au format de `RevisionsRecord` : actions des 90 derniers jours aux codes connus,
    de la plus récente à la plus ancienne ; périodes BPA dans l'ordre 0q, +1q, 0y, +1y, sans celles
    qui n'ont pas de BPA attendu."""
    oldest = today - timedelta(days=REVISION_DAYS)
    actions = []
    for raw in payload.get("actions") or []:
        day = date.fromisoformat(str(raw.get("date"))[:10])
        if raw.get("Action") not in ACTION_CODES or not oldest <= day <= today:
            continue
        actions.append({
            "date": day,
            "firm": _text(raw.get("Firm")),
            "action": raw["Action"],
            "from_grade": _text(raw.get("FromGrade")),
            "to_grade": _text(raw.get("ToGrade")),
            "prior_target": _target(raw.get("priorPriceTarget")),
            "target": _target(raw.get("currentPriceTarget")),
        })
    actions.sort(key=lambda a: a["date"], reverse=True)

    trend, revisions = payload.get("eps_trend") or {}, payload.get("eps_revisions") or {}
    eps = []
    for period in EPS_PERIODS:
        row, rev = trend.get(period) or {}, revisions.get(period) or {}
        if _num(row.get("current")) is None:
            continue
        up, down = _num(rev.get("upLast30days")), _num(rev.get("downLast30days"))
        eps.append({
            "period": period,
            "current": _num(row.get("current")),
            "ago7d": _num(row.get("7daysAgo")),
            "ago30d": _num(row.get("30daysAgo")),
            "ago90d": _num(row.get("90daysAgo")),
            "up_last30d": int(up) if up is not None else None,
            "down_last30d": int(down) if down is not None else None,
            "currency": _text(row.get("currency")) or _text(rev.get("currency")),
        })
    return {"actions": actions, "eps": eps}
