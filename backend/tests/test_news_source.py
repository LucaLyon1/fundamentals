"""Normalisation des actualités Yahoo, sur la fixture AAPL_news.json enregistrée le 2026-11-27 (sans réseau)."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.source_yahoo import normalize_news

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "AAPL_news.json").read_text(encoding="utf-8"))


def article(title="Titre", url="https://example.com/a", when="2026-11-27T13:41:24Z", **content):
    c = {"title": title, "pubDate": when, "provider": {"displayName": "Yahoo Finance"}, "summary": "Résumé", **content}
    if url:
        c["canonicalUrl"] = {"url": url}
    return {"id": title, "content": c}


def test_yahoo_article_scenario():
    items = normalize_news([article("Apple gains smartphone share")])
    assert items == [{
        "title": "Apple gains smartphone share", "publisher": "Yahoo Finance",
        "published_at": datetime(2026, 11, 27, 13, 41, 24, tzinfo=timezone.utc),
        "url": "https://example.com/a", "summary": "Résumé",
    }]


def test_incomplete_article_scenario():
    assert normalize_news([article(url=None), article(title="")]) == []


def test_duplicates_removed():
    items = normalize_news([article("A", url="https://x/1"), article("A", url="https://x/2"), article("B", url="https://x/1")])
    assert [i["title"] for i in items] == ["A"]


def test_click_through_url_preferred():
    items = normalize_news([article(clickThroughUrl={"url": "https://example.com/click"})])
    assert items[0]["url"] == "https://example.com/click"


def test_sorted_newest_first_and_limited_to_10():
    base = datetime(2026, 11, 1, tzinfo=timezone.utc)
    raw = [article(f"A{i}", url=f"https://example.com/{i}", when=(base + timedelta(hours=i)).isoformat().replace("+00:00", "Z")) for i in range(12)]
    items = normalize_news(raw)
    assert len(items) == 10
    assert items[0]["title"] == "A11" and items[-1]["title"] == "A2"


def test_recorded_fixture():
    items = normalize_news(FIXTURE)
    assert 1 <= len(items) <= 10
    assert all(i["title"] and i["url"].startswith("http") and i["publisher"] for i in items)
    assert [i["published_at"] for i in items] == sorted((i["published_at"] for i in items), reverse=True)
