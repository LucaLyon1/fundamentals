"""Agrégation, déduplication, liaison aux tickers et scoring des actualités marché (spec market-news)."""
import hashlib
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.ai_clients import AISettings, LayaClient
from app.markets import Universe
from app.models import MarketNewsItemOut, NewsCategory, NewsSentiment

log = logging.getLogger(__name__)

PROXY_SYMBOLS: tuple[str, ...] = (
    "^GSPC",
    "^NDX",
    "^STOXX50E",
    "^FTSE",
    "^N225",
    "^TNX",
    "CL=F",
    "GC=F",
    "DX-Y.NYB",
)


@dataclass(frozen=True)
class RssFeedDef:
    name: str
    url: str
    tier: int  # 1 = banque centrale / fil primaire, 2 = média financier majeur


RSS_FEEDS: tuple[RssFeedDef, ...] = (
    RssFeedDef("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml", tier=1),
    RssFeedDef("ECB", "https://www.ecb.europa.eu/rss/press.html", tier=1),
    RssFeedDef("CNBC Markets", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258", tier=2),
    RssFeedDef("CNBC Top News", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", tier=2),
    RssFeedDef("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", tier=2),
)

MAX_STORED_ITEMS = 150

_TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "guccounter", "guce_referrer", "guce_referrer_sig", "ref", "ncid", "fbclid", "gclid",
})
_TRAILING_PUB = re.compile(r"\s*[-|–—]\s*(reuters|bloomberg|cnbc|marketwatch|yahoo finance|wsj|ft).*$", re.I)
_NON_ALNUM = re.compile(r"[^a-z0-9\s]+")
_LEGAL_SUFFIX = re.compile(
    r"\b(inc|corp|corporation|company|co|plc|ltd|limited|sa|se|nv|ag|group|holdings|holding|class\s+[ab])\b\.?",
    re.I,
)
_STOPWORDS = frozenset({"the", "and", "for", "with", "that", "from", "after", "amid", "over", "into", "says", "will"})
_SHORT_EXCHANGE_TICKER = re.compile(r"(?:\$|\b(?:NASDAQ|NYSE|EPA|LON|TYO)\s*:\s*)([A-Z]{1,2})\b")

_TIER1_PUBLISHERS = ("federal reserve", "ecb", "reuters", "bloomberg", "financial times", "wall street journal")
_TIER2_PUBLISHERS = ("cnbc", "marketwatch", "yahoo finance", "barron", "dow jones", "associated press")

_CATEGORY_KEYWORDS: tuple[tuple[NewsCategory, tuple[str, ...]], ...] = (
    ("geopolitics", (
        "tariff", "tariffs", "sanction", "sanctions", "war", "conflict", "missile", "strait", "opec",
        "geopolit", "election", "embargo", "trade war", "nato", "china-us", "us-china",
    )),
    ("rates", (
        "treasury", "treasuries", "yield", "yields", "bond", "bonds", "10-year", "2-year", "spread",
        "credit", "high yield", "sovereign", "gilt", "bund", "auction", "basis points",
    )),
    ("macro", (
        "fed", "fomc", "federal reserve", "ecb", "powell", "lagarde", "central bank", "interest rate",
        "rate cut", "rate hike", "inflation", "cpi", "pce", "hicp", "gdp", "payrolls", "jobs report",
        "unemployment", "recession", "pmi", "monetary policy",
    )),
    ("commodities_fx", (
        "oil", "wti", "brent", "crude", "natural gas", "gold", "silver", "copper", "dollar", "dxy",
        "eur/usd", "usd/jpy", "gbp/usd", "yen", "euro", "forex", "commodity", "commodities", "bitcoin",
    )),
    ("equities", (
        "s&p 500", "nasdaq", "dow jones", "euro stoxx", "ftse", "nikkei", "stock market", "equities",
        "rally", "selloff", "sell-off", "futures", "vix", "wall street", "index", "indices",
    )),
    ("corporate", (
        "earnings", "guidance", "revenue", "profit", "merger", "acquisition", "buyback", "dividend",
        "ipo", "antitrust", "sec ", "ceo", "quarter", "q1", "q2", "q3", "q4",
    )),
)

_HIGH_IMPACT_KEYWORDS = (
    "fed", "fomc", "ecb", "rate cut", "rate hike", "inflation", "cpi", "pce", "gdp", "payrolls",
    "recession", "tariff", "sanction", "treasury", "yield", "surge", "plunge", "crash", "emergency",
    "surprise", "guidance", "downgrade", "default", "bank", "oil", "opec", "s&p 500", "nasdaq",
)
_LOW_SIGNAL_KEYWORDS = (
    "why ", "things to know", "should you buy", "3 stocks", "5 stocks", "top picks",
    "prediction", "millionaire", "retire", "motley fool", "zacks", "dividend aristocrats",
)

# Ton de marché d'un titre : mots entiers (inflexions listées) pour éviter « risk » ⊂ « rise », etc.
_BULLISH_WORDS = re.compile(
    r"\b(surge[sd]?|surging|soar(s|ed|ing)?|rall(y|ies|ied|ying)|jump(s|ed)?|gain(s|ed)?|beat(s)?|tops|"
    r"record high|all-time high|upgrade[sd]?|raises guidance|boost(s|ed)?|rebound(s|ed)?|climb(s|ed)?|"
    r"rise[sn]?|rising|rose|outperform(s|ed)?|strong(er)?|rate cut(s)?|cools|cooling|eases?|easing|"
    r"optimism|recover(s|y|ed)?|buyback)\b",
    re.I,
)
_BEARISH_WORDS = re.compile(
    r"\b(plunge[sd]?|plunging|tumble[sd]?|slump(s|ed)?|fall(s|en)?|fell|drop(s|ped)?|slide[s]?|slid|"
    r"sink(s)?|sank|miss(es|ed)?|downgrade[sd]?|cuts guidance|lowers guidance|weak(er|ness)?|warns?|warning|"
    r"recession|default(s|ed)?|layoffs?|sell-?off|crash(es|ed)?|fears?|concerns?|sanctions?|tariffs?|"
    r"rate hike(s)?|hotter|probe|lawsuit|bankrupt(cy)?|losses|slowdown|turmoil)\b",
    re.I,
)


def sentiment_deterministic(title: str, summary: str | None) -> NewsSentiment:
    """Solde des mots haussiers et baissiers ; le titre compte double, car il porte l'angle de l'article."""
    def balance(text: str) -> int:
        return len(_BULLISH_WORDS.findall(text)) - len(_BEARISH_WORDS.findall(text))

    score = 2 * balance(title) + balance(summary or "")
    if score > 0:
        return "bullish"
    if score < 0:
        return "bearish"
    return "neutral"


_CATEGORY_RATIONALE: dict[NewsCategory, str] = {
    "macro": "Macro & central bank policy signal",
    "rates": "Rates & credit market pricing signal",
    "equities": "Broad equity index & volatility driver",
    "commodities_fx": "Commodities or FX cross-asset driver",
    "corporate": "Major corporate / earnings catalyst",
    "geopolitics": "Geopolitical & trade policy risk",
}


def canonical_url(url: str) -> str:
    """Normalise une URL HTTP(S) en retirant les paramètres de tracking et le slash final."""
    parsed = urlparse(url.strip())
    kept_query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=False) if k.lower() not in _TRACKING_PARAMS]
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        path,
        "",
        urlencode(kept_query),
        "",
    ))


def _valid_http_url(url: str | None) -> str | None:
    if not url:
        return None
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return None
    return cleaned


def _title_tokens(title: str) -> set[str]:
    stripped = _TRAILING_PUB.sub("", title.lower())
    cleaned = _NON_ALNUM.sub(" ", stripped)
    return {tok for tok in cleaned.split() if len(tok) > 1 and tok not in _STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _publisher_tier(publisher: str | None) -> int:
    if not publisher:
        return 3
    low = publisher.lower()
    if any(p in low for p in _TIER1_PUBLISHERS):
        return 1
    if any(p in low for p in _TIER2_PUBLISHERS):
        return 2
    return 3


def deduplicate_articles(raw_articles: list[dict]) -> list[dict]:
    """Filtre les entrées sans titre/URL HTTP(S) valide et dédoublonne par URL canonique ou similarité de titre."""
    valid: list[dict] = []
    for raw in raw_articles:
        title = (raw.get("title") or "").strip()
        url = _valid_http_url(raw.get("url"))
        published_at = raw.get("published_at")
        if not title or not url or not isinstance(published_at, datetime):
            continue
        valid.append({
            **raw,
            "title": title,
            "url": url,
            "canonical_url": canonical_url(url),
            "tokens": _title_tokens(title),
            "tier": _publisher_tier(raw.get("publisher")),
            "published_at": published_at.astimezone(timezone.utc),
        })

    # Conserve d'abord les sources primaires puis les articles les plus anciens à source égale.
    valid.sort(key=lambda a: (a["tier"], a["published_at"]))

    kept: list[dict] = []
    seen_urls: set[str] = set()
    for art in valid:
        if art["canonical_url"] in seen_urls:
            continue
        if any(_jaccard(art["tokens"], existing["tokens"]) >= 0.78 for existing in kept):
            seen_urls.add(art["canonical_url"])
            continue
        seen_urls.add(art["canonical_url"])
        kept.append(art)
    return kept


class UniverseMatcher:
    """Indexe les tickers et noms de sociétés de l'univers pour la liaison d'articles."""

    def __init__(self, universe: Universe):
        self._long_tickers: dict[str, re.Pattern[str]] = {}
        self._short_tickers: set[str] = set()
        self._company_stems: list[tuple[re.Pattern[str], str]] = []
        seen_tickers: set[str] = set()
        for market_members in universe.market_members.values():
            for ticker, member in market_members.items():
                if ticker in seen_tickers:
                    continue
                seen_tickers.add(ticker)
                base = ticker.split(".")[0]
                if base.isdigit():
                    # Tickers purement numériques (ex. Nikkei 7203.T) : éviter les faux positifs sur des nombres.
                    self._long_tickers[ticker] = re.compile(rf"\b{re.escape(ticker)}\b")
                elif len(base) <= 2:
                    self._short_tickers.add(ticker)
                else:
                    self._long_tickers[ticker] = re.compile(rf"(?<![A-Z0-9.]){re.escape(ticker)}(?![A-Z0-9.])")
                    if base != ticker:
                        self._long_tickers.setdefault(
                            ticker + "::base",
                            re.compile(rf"(?:\$|\b){re.escape(base)}(?![A-Z0-9.])"),
                        )
                stem = _LEGAL_SUFFIX.sub("", member.name).strip(" ,.-")
                if len(stem) >= 4:
                    self._company_stems.append((re.compile(rf"\b{re.escape(stem)}\b", re.I), ticker))

    def match(self, title: str, summary: str | None) -> list[str]:
        text = f"{title} {summary or ''}"
        found: set[str] = set()
        for key, pattern in self._long_tickers.items():
            ticker = key.split("::")[0]
            if pattern.search(text):
                found.add(ticker)
        for m in _SHORT_EXCHANGE_TICKER.finditer(text):
            sym = m.group(1)
            if sym in self._short_tickers:
                found.add(sym)
        for pattern, ticker in self._company_stems:
            if pattern.search(text):
                found.add(ticker)
        return sorted(found)


def _classify_category(text_low: str, related_tickers: list[str]) -> NewsCategory:
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(kw in text_low for kw in keywords):
            return category
    if related_tickers:
        return "corporate"
    return "equities"


def score_article_deterministic(
    article: dict,
    related_tickers: list[str],
    now: datetime,
) -> tuple[NewsCategory, int, str | None]:
    """Classement et score 1..5 purement déterministe (fallback sans clé Jev)."""
    text_low = f"{article['title']} {article.get('summary') or ''}".lower()
    category = _classify_category(text_low, related_tickers)
    score = 2
    tier = article.get("tier") or _publisher_tier(article.get("publisher"))
    if tier == 1:
        score += 2
    elif tier == 2:
        score += 1

    impact_hits = sum(1 for kw in _HIGH_IMPACT_KEYWORDS if kw in text_low)
    if impact_hits >= 2:
        score += 2
    elif impact_hits == 1:
        score += 1

    if len(related_tickers) >= 2:
        score += 1
    if any(kw in text_low for kw in _LOW_SIGNAL_KEYWORDS):
        score -= 2
    if now - article["published_at"] > timedelta(hours=24):
        score -= 1

    importance = max(1, min(5, score))
    why = _CATEGORY_RATIONALE[category] if importance >= 3 else None
    return category, importance, why


def _news_questions() -> dict[str, Any]:
    from typesafe_sdk import Choice, Noul, Score

    return {
        "is_market_moving": Noul(
            instructions="Does this news headline represent a market-moving macro, central bank, rates, commodity, geopolitical, or major corporate catalyst?",
            criteria={
                "true": "Macroeconomic data, central bank action, systemic risk, major index move, or market-moving corporate event",
                "false": "Routine stock opinion piece, minor single-stock commentary, or clickbait",
            },
        ),
        "category": Choice(
            instructions="Classify the primary financial market category of this article.",
            criteria={
                "macro": "Central banks, inflation, GDP, employment, monetary or fiscal policy",
                "equities": "Broad equity indices, market breadth, volatility, index flows",
                "rates": "Government yields, bond auctions, credit spreads",
                "commodities_fx": "Oil, gas, metals, currencies, crypto",
                "corporate": "Major earnings, M&A, guidance, regulatory actions on companies",
                "geopolitics": "Tariffs, sanctions, wars, elections impacting markets",
            },
        ),
        "importance": Score(
            instructions="Rate market-wide importance from 1 (noise) to 5 (systemic market-moving event).",
            criteria=[
                "1 - Noise, clickbait, or irrelevant opinion",
                "2 - Minor single-stock update with limited broader impact",
                "3 - Notable sector, corporate, or secondary macro news",
                "4 - Significant index, rate, commodity, or mega-cap catalyst",
                "5 - Systemic central bank, inflation/jobs surprise, or major geopolitical shock",
            ],
        ),
        "sentiment": Choice(
            instructions="What is the likely market tone of this news for risk assets, or for the related tickers if any?",
            criteria={
                "bullish": "Positive for prices: beats, upgrades, easing policy, de-escalation, strong data",
                "neutral": "Mixed, informational, or no clear directional read",
                "bearish": "Negative for prices: misses, downgrades, tightening, escalation, weak data",
            },
        ),
    }


class JevNewsScorer:
    """Évalue un lot d'articles via le moteur System One (Laya local ou TypeSafe Jev : Choice/Score/Noul),
    avec repli déterministe."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        evaluate_fn: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
        system_one: "LayaClient | None" = None,
    ):
        self.api_key = api_key if api_key is not None else os.environ.get("TYPESAFE_API_KEY")
        self.model = model or os.environ.get("JEV_MODEL", "jev-latest")
        self._evaluate_fn = evaluate_fn
        # Laya, moteur System One par défaut (`SYSTEM_ONE`), remplace Jev sauf client ou clé fournis explicitement.
        if system_one is None and evaluate_fn is None and api_key is None:
            settings = AISettings.from_env()
            if settings.system_one == "laya":
                system_one = LayaClient(settings.laya_url, settings.laya_api_key, settings.laya_model)
        self.system_one = system_one

    @property
    def enabled(self) -> bool:
        return self._evaluate_fn is not None or self.system_one is not None or bool(self.api_key)

    def _call_jev(self, state: str) -> dict[str, Any]:
        if self._evaluate_fn is not None:
            return self._evaluate_fn(state, {"model": self.model})
        if self.system_one is not None:
            answers = self.system_one.decide_sync(state, _news_questions())
            return {
                "is_market_moving": answers.nouls["is_market_moving"],
                "category": answers.choices["category"],
                # Laya renvoie l'indice espéré du niveau (0 = « 1 - Noise ») : importance de 1 à 5.
                "importance": answers.scores["importance"] + 1,
                "sentiment": answers.choices["sentiment"],
            }
        from typesafe_sdk import TypeSafeClient

        with TypeSafeClient(api_key=self.api_key) as client:
            response = client.system_one(state=state, model=self.model, questions=_news_questions())
            answers = response.answers
            return {
                "is_market_moving": float(answers["is_market_moving"].noul),
                "category": str(answers["category"].choice),
                "importance": float(answers["importance"].score),
                "sentiment": str(answers["sentiment"].choice),
            }

    def score_batch(
        self,
        articles: list[dict],
        matcher: UniverseMatcher,
        now: datetime,
    ) -> list[MarketNewsItemOut]:
        items: list[MarketNewsItemOut] = []
        for art in articles:
            related = matcher.match(art["title"], art.get("summary"))
            item_id = hashlib.sha256(art["canonical_url"].encode("utf-8")).hexdigest()[:16]
            scored_with_jev = False
            if self.enabled:
                try:
                    state = (
                        f"Publisher: {art.get('publisher') or 'Unknown'}\n"
                        f"Title: {art['title']}\n"
                        f"Summary: {art.get('summary') or ''}\n"
                        f"Related tickers: {', '.join(related) or 'None'}"
                    )
                    res = self._call_jev(state)
                    category = res["category"]
                    if category not in ("macro", "equities", "rates", "commodities_fx", "corporate", "geopolitics"):
                        raise ValueError(f"Invalid category from Jev: {category}")
                    raw_score = int(round(float(res["importance"])))
                    if float(res.get("is_market_moving", 1.0)) < 0.35 and raw_score > 2:
                        raw_score = 2
                    importance = max(1, min(5, raw_score))
                    why = _CATEGORY_RATIONALE[category] if importance >= 3 else None
                    sentiment = res.get("sentiment")
                    if sentiment not in ("bullish", "neutral", "bearish"):
                        sentiment = sentiment_deterministic(art["title"], art.get("summary"))
                    method = "jev"
                    scored_with_jev = True
                except Exception as exc:
                    log.warning("Jev scoring failed for %s, falling back to deterministic: %r", item_id, exc)
            if not scored_with_jev:
                category, importance, why = score_article_deterministic(art, related, now)
                sentiment = sentiment_deterministic(art["title"], art.get("summary"))
                method = "deterministic"

            items.append(MarketNewsItemOut(
                id=item_id,
                title=art["title"],
                summary=art.get("summary"),
                publisher=art.get("publisher"),
                published_at=art["published_at"],
                url=art["url"],
                category=category,
                importance=importance,
                scoring_method=method,
                why_it_matters=why,
                related_tickers=related,
                sentiment=sentiment,
            ))

        items.sort(key=lambda i: (i.importance, i.published_at), reverse=True)
        return items[:MAX_STORED_ITEMS]
