# Proposal

## Why

While individual stock pages (`/valeur/{ticker}`) show company-specific headlines via `stock-news`, the application lacks a market-wide news feed that surfaces the most important financial, macroeconomic, central bank, and geopolitical developments moving global markets. Checking multiple external news sites breaks the workflow inside Fundamentals.

A dedicated **News** tab (`/news`, in English) aggregates market-wide headlines, filters out noise by scoring importance and deduplicating stories, and caches results in SQLite with non-blocking background refresh—plus a one-click handoff to analyze any story's impact in the upcoming Terminal tab.

## What Changes

- **New global tab `News`** at `/news`, placed at the end of the navigation bar (`Dashboard`, `Screener`, `Secteurs`, `Calendrier corporate`, `Macro`, `News`).
- **Index-independent layout**: like `Screener` and `Macro`, `/news` hides the index `SummaryBand`, `FilterBar`, and `TopBar` market/index selectors; `TopBar` displays news freshness and refresh status.
- **Market-wide aggregation**: collects headlines from Yahoo Finance macro/index proxies (e.g., `^GSPC`, `^NDX`, `^STOXX50E`, `^FTSE`, `^N225`, `^TNX`, `CL=F`, `GC=F`, `DX-Y.NYB`) and curated public financial RSS feeds (central banks, major wire/financial outlets).
- **Noise filtering & importance ranking**:
  - Deduplicates stories across sources by canonical URL and normalized title similarity.
  - Classifies each story into a market category (`Macro & Central Banks`, `Equities & Indices`, `Rates & Credit`, `Commodities & FX`, `Corporate & Earnings`, `Geopolitics`) and assigns an importance score (`1` to `5`) plus a short `"why it matters"` tag when scored by TypeSafe **Jev** (`TYPESAFE_API_KEY`), with a deterministic source-tier + keyword + recency fallback when Jev is not configured.
  - Defaults to displaying only high-signal stories (`importance >= 3`, capped cleanly), with an optional `"Show all"` toggle and category filters.
- **Ticker linking & Terminal handoff**: matched tickers from the 542-stock universe link directly to `/valeur/{ticker}`, and each story offers an `"Analyze in Terminal"` action (ready to connect with `add-ai-terminal`).
- **SQLite caching & non-blocking refresh**: 2-hour TTL, progressive background refresh (`refreshing: true`, 2.5s polling), 15-minute failure cooldown, `GET /api/news`, and CLI command `python -m app.cli refresh news`.

## Capabilities

### New Capabilities
- `market-news`: Market-wide news ingestion (Yahoo macro proxies + public RSS), deduplication, importance scoring (Jev System-One triage with deterministic fallback), SQLite cache and refresh policy, `GET /api/news` endpoint, CLI command, and the English `News` tab UI (`/news`).

### Modified Capabilities
- `index-tabs`:
  - Adds the `News` tab at `/news` after `Macro` (building on top of `add-macro-dashboard`).
  - Excludes `News` from index `SummaryBand` and `FilterBar`.
- `index-navigation`:
  - Hides market and index selectors on `/news` while preserving the user's selected market/index for returning to index tabs.
  - Displays news last-refreshed timestamp and refresh indicator in `TopBar`.

## Impact

- **Backend**:
  - New module `backend/app/source_rss.py` for fetching and parsing public RSS/Atom feeds with strict timeouts and safe XML parsing.
  - New module `backend/app/market_news.py` for proxy symbol catalog, URL/title deduplication, deterministic fallback scorer, and optional TypeSafe Jev batch triage (`Noul` / `Choice` / `Score`).
  - `backend/app/cache.py`: new `market_news` table and freshness key `market_news` in `market_refresh`.
  - `backend/app/refresh.py`: `MarketNewsRefresher` with single-flight lock and 15-minute cooldown on total failure.
  - `backend/app/models.py`, `backend/app/main.py` (`GET /api/news`), and `backend/app/cli.py` (`refresh news`).
- **Frontend**:
  - `frontend/src/router.ts`, `frontend/src/components/TabNav.tsx`, `frontend/src/components/TopBar.tsx`, `frontend/src/App.tsx`.
  - New `NewsPage.tsx`, `useMarketNews.ts`, `api.ts` types/client, and Graphite styles in `app.css`.
- **Dependencies**: Optional `defusedxml` or `feedparser` (or Python stdlib `xml.etree.ElementTree` with entity expansion disabled) and optional `typesafe-sdk` (shared with `add-ai-terminal`).

## Out of Scope

- **Paid or API-key-gated commercial news wires** (Bloomberg, Reuters/Refinitiv, Benzinga, NewsAPI, Finnhub).
- **Full-text article scraping** behind paywalls or HTML extraction beyond feed titles/summaries.
- **Per-user personalized news feeds, saved bookmarks, or email/push alerts**.
- **Real-time WebSocket streaming** of breaking news (follows the project's non-blocking cache + polling pattern).
- **Non-English news translation** (`News` tab and feed stay in English).
