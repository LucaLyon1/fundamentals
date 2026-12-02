from datetime import datetime, timedelta, timezone

from app.market_news import (
    JevNewsScorer, UniverseMatcher, canonical_url, deduplicate_articles, score_article_deterministic,
    sentiment_deterministic,
)
from app.markets import Constituent, Universe

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def test_canonical_url_strips_tracking_params():
    u1 = "https://Example.COM/markets/story/?utm_source=x&id=42&fbclid=abc"
    u2 = "https://example.com/markets/story?id=42"
    assert canonical_url(u1) == canonical_url(u2)


def test_deduplicate_collapses_url_and_title_duplicates():
    raw = [
        {
            "title": "Fed signals rate pause ahead of December meeting - Reuters",
            "publisher": "Yahoo Finance",
            "published_at": NOW - timedelta(minutes=10),
            "url": "https://finance.yahoo.com/news/fed-pause?utm_source=feed",
            "summary": None,
        },
        {
            "title": "Fed signals rate pause ahead of December meeting",
            "publisher": "Reuters",
            "published_at": NOW - timedelta(minutes=5),
            "url": "https://reuters.com/markets/fed-pause",
            "summary": "Central bank notes cooling inflation.",
        },
        {
            "title": "Same Yahoo URL duplicate",
            "publisher": "Yahoo Finance",
            "published_at": NOW,
            "url": "https://finance.yahoo.com/news/fed-pause",
            "summary": None,
        },
        {
            "title": "Missing scheme",
            "publisher": "Bad",
            "published_at": NOW,
            "url": "ftp://bad.example.com/a",
            "summary": None,
        },
    ]
    deduped = deduplicate_articles(raw)
    assert len(deduped) == 1
    # Tier-1 Reuters wins over Tier-2 Yahoo Finance
    assert deduped[0]["publisher"] == "Reuters"


def _sample_universe() -> Universe:
    members = {
        "NVDA": Constituent("NVDA", "NVIDIA Corp", ("sp100",)),
        "AAPL": Constituent("AAPL", "Apple Inc.", ("sp100",)),
        "V": Constituent("V", "Visa Inc.", ("sp100",)),
    }
    return Universe(
        index_members={"sp100": ["NVDA", "AAPL", "V"], "nasdaq100": [], "eurostoxx50": [], "ftse100": [], "nikkei225": []},
        market_members={"us": members, "europe": {}, "asia": {}},
    )


def test_universe_matcher_links_tickers_and_company_names():
    matcher = UniverseMatcher(_sample_universe())
    assert matcher.match("Nvidia surges on AI demand as $V holds steady", "Apple watches closely") == ["AAPL", "NVDA", "V"]


def test_deterministic_scoring_ranks_central_bank_higher_than_fluff():
    matcher = UniverseMatcher(_sample_universe())
    macro = {
        "title": "Federal Reserve announces surprise rate cut as CPI inflation cools",
        "publisher": "Federal Reserve",
        "published_at": NOW - timedelta(hours=1),
        "url": "https://federalreserve.gov/1",
        "summary": "FOMC cuts target range by 25 bps.",
        "tier": 1,
    }
    fluff = {
        "title": "3 stocks to make you a millionaire before 2030",
        "publisher": "Blog",
        "published_at": NOW - timedelta(hours=30),
        "url": "https://blog.example.com/1",
        "summary": "Top picks for retirement.",
        "tier": 3,
    }
    cat_m, imp_m, why_m = score_article_deterministic(macro, matcher.match(macro["title"], macro["summary"]), NOW)
    cat_f, imp_f, why_f = score_article_deterministic(fluff, [], NOW)
    assert cat_m == "macro"
    assert imp_m == 5
    assert why_m is not None
    assert imp_f == 1
    assert why_f is None


def test_jev_scorer_uses_mock_and_falls_back_on_error():
    matcher = UniverseMatcher(_sample_universe())
    articles = deduplicate_articles([
        {
            "title": "Fed signals pause on rates",
            "publisher": "Federal Reserve",
            "published_at": NOW,
            "url": "https://fed.gov/a",
            "summary": "FOMC statement",
        },
        {
            "title": "NVDA unveils new chip",
            "publisher": "CNBC",
            "published_at": NOW - timedelta(minutes=2),
            "url": "https://cnbc.com/b",
            "summary": "Data center demand",
        },
    ])

    def fake_jev(state: str, _meta: dict) -> dict:
        if "Fed signals" in state:
            return {"is_market_moving": 0.96, "category": "macro", "importance": 5.0, "sentiment": "bearish"}
        raise RuntimeError("Simulated Jev timeout")

    scorer = JevNewsScorer(evaluate_fn=fake_jev)
    items = scorer.score_batch(articles, matcher, NOW)
    assert len(items) == 2
    by_title = {i.title: i for i in items}
    assert by_title["Fed signals pause on rates"].scoring_method == "jev"
    assert by_title["Fed signals pause on rates"].importance == 5
    assert by_title["NVDA unveils new chip"].scoring_method == "deterministic"
    assert by_title["NVDA unveils new chip"].related_tickers == ["NVDA"]
    assert by_title["Fed signals pause on rates"].sentiment == "bearish"
    assert by_title["NVDA unveils new chip"].sentiment == "neutral"


def test_deterministic_sentiment_weighs_title_over_summary():
    assert sentiment_deterministic("Nvidia shares surge on record data center sales", None) == "bullish"
    assert sentiment_deterministic("Stocks tumble as recession fears mount", None) == "bearish"
    assert sentiment_deterministic("Fed publishes meeting minutes", "Officials discussed the outlook.") == "neutral"
    # Le titre compte double : un titre haussier l'emporte sur un mot baissier du résumé.
    assert sentiment_deterministic("Apple beats estimates", "Some analysts voiced concern.") == "bullish"
    # Mots entiers seulement : « risk » ne compte pas comme « rise ».
    assert sentiment_deterministic("Risk appetite in focus", None) == "neutral"


def test_laya_scores_news_with_level_index_and_falls_back_when_down():
    import json as _json

    import httpx

    from app.ai_clients import LayaClient

    def laya(request: httpx.Request) -> httpx.Response:
        if "Fed signals" not in _json.loads(request.content)["state"]:
            raise httpx.ConnectError("refused")
        return httpx.Response(200, json={"answers": {
            "is_market_moving": {"type": "noul", "noul": 0.93},
            "category": {"type": "choice", "choice": "macro"},
            "importance": {"type": "score", "score": 3.2},  # indice espéré : niveau « 4 - Significant »
            "sentiment": {"type": "choice", "choice": "bearish"},
        }})

    articles = deduplicate_articles([
        {"title": "Fed signals pause on rates", "publisher": "Federal Reserve", "published_at": NOW,
         "url": "https://fed.gov/a", "summary": "FOMC statement"},
        {"title": "NVDA unveils new chip", "publisher": "CNBC", "published_at": NOW - timedelta(minutes=2),
         "url": "https://cnbc.com/b", "summary": "Data center demand"},
    ])
    scorer = JevNewsScorer(system_one=LayaClient(transport=httpx.MockTransport(laya)))
    assert scorer.enabled
    by_title = {i.title: i for i in scorer.score_batch(articles, UniverseMatcher(_sample_universe()), NOW)}
    fed = by_title["Fed signals pause on rates"]
    assert (fed.scoring_method, fed.category, fed.importance, fed.sentiment) == ("jev", "macro", 4, "bearish")
    assert by_title["NVDA unveils new chip"].scoring_method == "deterministic"


def test_news_scorer_uses_laya_by_default(monkeypatch):
    from app.ai_clients import LayaClient

    monkeypatch.setenv("SYSTEM_ONE", "laya")
    monkeypatch.setenv("LAYA_URL", "http://127.0.0.1:8123")
    scorer = JevNewsScorer()
    assert isinstance(scorer.system_one, LayaClient) and scorer.system_one.url == "http://127.0.0.1:8123"
    monkeypatch.setenv("SYSTEM_ONE", "jev")
    assert JevNewsScorer().system_one is None
