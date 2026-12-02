from datetime import datetime, timezone

import pytest

from app.source_rss import RssParseError, parse_rss

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)

RSS_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Markets Wire</title>
    <item>
      <title>Fed signals patience as inflation cools</title>
      <link>https://example.com/fed-patience?utm_source=rss</link>
      <pubDate>Wed, 02 Dec 2026 10:30:00 GMT</pubDate>
      <description>&lt;p&gt;Officials see balanced risks ahead.&lt;/p&gt;</description>
    </item>
    <item>
      <title>Missing URL item</title>
      <link>javascript:alert(1)</link>
    </item>
    <item>
      <title></title>
      <link>https://example.com/empty-title</link>
    </item>
  </channel>
</rss>
"""

ATOM_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>ECB Press</title>
  <entry>
    <title>ECB holds deposit rate steady</title>
    <link rel="alternate" href="https://ecb.europa.eu/press/2026/rate.html" />
    <updated>2026-12-02T09:15:00Z</updated>
    <summary>Governing Council keeps key rates unchanged.</summary>
  </entry>
</feed>
"""


def test_parse_rss_filters_invalid_and_cleans_html():
    items = parse_rss(RSS_SAMPLE, "Markets Wire", default_now=NOW)
    assert len(items) == 1
    item = items[0]
    assert item["title"] == "Fed signals patience as inflation cools"
    assert item["publisher"] == "Markets Wire"
    assert item["url"] == "https://example.com/fed-patience?utm_source=rss"
    assert item["summary"] == "Officials see balanced risks ahead."
    assert item["published_at"] == datetime(2026, 12, 2, 10, 30, tzinfo=timezone.utc)


def test_parse_atom_extracts_alternate_link_and_iso_date():
    items = parse_rss(ATOM_SAMPLE, "ECB", default_now=NOW)
    assert len(items) == 1
    assert items[0]["url"] == "https://ecb.europa.eu/press/2026/rate.html"
    assert items[0]["published_at"] == datetime(2026, 12, 2, 9, 15, tzinfo=timezone.utc)


def test_parse_rss_rejects_dtd_and_entities():
    malicious = '<!DOCTYPE foo [<!ENTITY xxe "boom">]><rss><channel></channel></rss>'
    with pytest.raises(RssParseError):
        parse_rss(malicious, "BadFeed", default_now=NOW)


def test_parse_rss_empty_returns_empty():
    assert parse_rss("", "Empty", default_now=NOW) == []
