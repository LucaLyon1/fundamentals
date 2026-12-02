# Design

> **Rule: Specs always take priority.** In case of discrepancy between this document (or `DESIGN.md`) and `specs/`, the specs are authoritative.

## Context

`stock-news` already provides per-ticker Yahoo Finance news on `/valeur/{ticker}` (`backend/app/news.py`) with a 6-hour SQLite cache and 15-minute failure cooldown. `add-macro-dashboard` established the pattern for global index-independent tabs (`isIndexTab`, `TopBar` variant, polling hook, single-flight refresher with lock in `backend/app/refresh.py`).

`add-market-news` reuses both patterns to provide a fast, noise-filtered market-wide English news feed at `/news`.

## Goals / Non-Goals

**Goals:**
- Zero mandatory paid API keys: works out-of-the-box with Yahoo Finance proxies + public RSS feeds, and upgrades seamlessly to TypeSafe Jev importance scoring when `TYPESAFE_API_KEY` is present in `.env`.
- Never block HTTP requests on network I/O: all reads come from SQLite; stale/empty cache triggers background ingestion.
- Clean separation of ingestion (`source_rss.py`, `source_yahoo.py`), scoring/dedup (`market_news.py`), refresh orchestration (`refresh.py`), and cache (`cache.py`).
- Reuses `DESIGN.md` Graphite palette and typography while keeping all `News` tab text in English.

**Non-Goals:**
- Scraping full article HTML behind publisher websites.
- Real-time streaming / WebSockets.
- Saving/bookmarking news items per user.

## Decisions

### 1. Sources & Proxy Tickers (`app/market_news.py`, `app/source_rss.py`)
- **Yahoo Finance proxies:** Fetch `.news` (via existing `source_yahoo.py` ticker news helper) for 9 diversified macro/index proxies (`^GSPC`, `^NDX`, `^STOXX50E`, `^FTSE`, `^N225`, `^TNX`, `CL=F`, `GC=F`, `DX-Y.NYB`), sequentially or with bounded concurrency (max 2) and `with_retry` to avoid Yahoo rate limits.
- **Public financial RSS feeds (`source_rss.py`):** Curated list of reliable English market/central-bank feeds (e.g., Federal Reserve press releases, ECB press releases, CNBC Top News / Markets, MarketWatch Top Stories). Parsed safely using stdlib `xml.etree.ElementTree` (rejecting DTD/entity declarations) with a 10s request timeout and `fundamentals-news/1.0` User-Agent.
- **Ticker entity linking:** Match uppercase word-boundary tickers and normalized company name stems against the loaded 542-stock `Universe` (excluding ambiguous 1-2 letter common English words unless prefixed with `$` or `NASDAQ:`/`NYSE:` or matching exact company name) to populate `relatedTickers`.

### 2. Deduplication & Scoring (`app/market_news.py`)
- **Canonical URL dedup:** Strip UTM/tracking query params (`utm_*`, `guccounter`, `ref`, `ncid`), normalize scheme/host, deduplicate exact URL matches.
- **Title similarity dedup:** Normalize lowercase alphanumeric tokens, remove common trailing publisher suffixes (`- Reuters`, `| Bloomberg`), drop near-duplicates (Jaccard token similarity `>= 0.78`), keeping the higher-tier publisher or earlier timestamp.
- **Importance scoring:**
  - **With Jev (`TYPESAFE_API_KEY`):** Batch articles (e.g., chunks of 10–15) into `TypeSafeClient.system_one` with `Noul` (`is_market_moving`), `Choice` (`category`: 6 categories), and `Score` (`importance`: 5 ordered criteria from "Routine single-stock fluff / clickbait" = 1 to "Systemic central bank, macro shock, or major market-moving event" = 5).
  - **Deterministic fallback:** Score `1..5` based on publisher tier (central bank / tier-1 wire = +2), macro/rate/earnings shock keywords (+1/+2), multiple universe ticker hits (+1), and age decay (>24h = -1).
  - Cap stored feed at the latest 150 deduplicated items (pruning older records on write).

### 3. SQLite Schema & Refresher (`cache.py`, `refresh.py`)
- Table `market_news`: `id TEXT PRIMARY KEY`, `published_at TEXT NOT NULL`, `importance INTEGER NOT NULL`, `category TEXT NOT NULL`, `payload TEXT NOT NULL`.
- Freshness key `MARKET_NEWS_KEY = "market_news"` in `market_refresh`, TTL = **2 hours**.
- `MarketNewsRefresher` uses a threading lock (same single-flight pattern as `MacroRefresher`), stores a `last_failure_at` timestamp in memory for the 15-minute cooldown when all sources fail.

### 4. Frontend (`NewsPage.tsx`, `useMarketNews.ts`, `router.ts`)
- Add `{ name: 'news' }` to `Route` and `{ route: 'news', path: '/news', label: 'News' }` at the end of `TABS` in `frontend/src/router.ts`; exclude `'news'` from `isIndexTab`.
- `NewsPage` uses `useMarketNews` (polls `GET /api/news` every `2.5s` while `refreshing === true`).
- Each card includes an `"Analyze in Terminal"` action button that triggers a callback / navigation hook (`/terminal?prompt=...` or prefilled context once `add-ai-terminal` is implemented, gracefully disabled or hidden until Terminal route exists, or storing draft handoff cleanly).
