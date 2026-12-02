"""Source RSS/Atom publique : téléchargement HTTP sûr et parsing XML sans entités externes."""
import html
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

USER_AGENT = "fundamentals-news/1.0"
TIMEOUT = 10  # secondes
MAX_SUMMARY_LEN = 400

_UNSAFE_XML = re.compile(r"<!\s*(DOCTYPE|ENTITY)\b", re.IGNORECASE)
_HTML_TAGS = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"\s+")


class RssTransientError(Exception):
    """Erreur réseau, délai dépassé ou HTTP 429/5xx sur un flux RSS."""


class RssParseError(Exception):
    """Flux XML invalide ou contenant des déclarations DTD interdites."""


def download_rss(url: str) -> str:
    """Télécharge le XML d'un flux RSS/Atom avec délai court et User-Agent dédié."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code == 429 or exc.code >= 500:
            raise RssTransientError(f"{url} : HTTP {exc.code}") from exc
        raise
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise RssTransientError(f"{url} : {exc!r}") from exc


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _clean_text(raw: str | None) -> str | None:
    if not raw:
        return None
    text = html.unescape(_HTML_TAGS.sub(" ", raw))
    text = _WHITESPACE.sub(" ", text).strip()
    if not text:
        return None
    if len(text) > MAX_SUMMARY_LEN:
        text = text[: MAX_SUMMARY_LEN - 1].rstrip() + "…"
    return text


def _valid_http_url(url: str | None) -> str | None:
    if not url:
        return None
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return None
    return cleaned


def _parse_date(raw: str | None, fallback: datetime) -> datetime:
    if not raw or not raw.strip():
        return fallback
    text = raw.strip()
    try:
        dt = parsedate_to_datetime(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        pass
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return fallback


def _child_text(parent: ET.Element, *names: str) -> str | None:
    wanted = set(names)
    for child in parent:
        if _local_name(child.tag) in wanted and child.text:
            text = child.text.strip()
            if text:
                return text
    return None


def _atom_link(entry: ET.Element) -> str | None:
    fallback = None
    for child in entry:
        if _local_name(child.tag) != "link":
            continue
        href = (child.attrib.get("href") or child.text or "").strip()
        if not href:
            continue
        rel = (child.attrib.get("rel") or "alternate").lower()
        if rel == "alternate":
            return href
        fallback = fallback or href
    return fallback


def parse_rss(xml_text: str, source_name: str, default_now: datetime | None = None) -> list[dict]:
    """Parse un flux RSS 2.0 ou Atom en articles normalisés `{title, publisher, published_at, url, summary}`."""
    if not xml_text or not xml_text.strip():
        return []
    if _UNSAFE_XML.search(xml_text):
        raise RssParseError(f"{source_name} : DTD ou entité XML refusée")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise RssParseError(f"{source_name} : XML invalide ({exc})") from exc

    fallback_dt = (default_now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    root_name = _local_name(root.tag)
    entries: list[ET.Element] = []
    if root_name == "rss":
        for child in root:
            if _local_name(child.tag) == "channel":
                entries.extend(c for c in child if _local_name(c.tag) == "item")
    elif root_name == "feed":
        entries.extend(c for c in root if _local_name(c.tag) == "entry")
    elif root_name == "rdf":
        entries.extend(c for c in root if _local_name(c.tag) == "item")

    items: list[dict] = []
    for entry in entries:
        title = _clean_text(_child_text(entry, "title"))
        raw_url = _atom_link(entry) if root_name == "feed" else _child_text(entry, "link")
        url = _valid_http_url(raw_url)
        if not title or not url:
            continue
        raw_date = _child_text(entry, "pubdate", "published", "updated", "date")
        published_at = _parse_date(raw_date, fallback_dt)
        summary = _clean_text(_child_text(entry, "description", "summary", "content"))
        items.append({
            "title": title,
            "publisher": source_name,
            "published_at": published_at,
            "url": url,
            "summary": summary,
        })
    return items
