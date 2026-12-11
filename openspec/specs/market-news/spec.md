# market-news Specification

## Purpose

Provides a market-wide financial news feed in the `News` tab (`/news`), aggregating high-signal headlines across global equities, central banks, rates, commodities, FX, and geopolitics, filtered by importance and enriched with sentiment, affected tickers, and live cached day P&L.

## Requirements

### Requirement: Market-wide news endpoint
The backend SHALL expose `GET /api/news` returning `{ lastRefreshedAt, refreshing, totalCount, matchCount, items }`. It accepts optional parameters `category` (repeatable), `sentiment` (repeatable: `bullish`, `bearish`, `neutral`), `minImportance` (`1` to `5`, default `3`), and `limit` (`1` to `100`, default `30`), returning `422` on invalid values.

#### Scenario: Default high-signal feed
- **WHEN** a client requests `GET /api/news`
- **THEN** the response contains `items` with `importance >= 3`, capped at `30`, ordered by descending importance then `publishedAt`

#### Scenario: Show all stories
- **WHEN** a client requests `GET /api/news?minImportance=1&limit=100`
- **THEN** all cached stories up to `100` are returned regardless of importance threshold

#### Scenario: Category and sentiment filter
- **WHEN** a client requests `GET /api/news?category=macro&sentiment=bearish`
- **THEN** only stories classified as `macro` and `bearish` with `importance >= 3` are returned

### Requirement: News item schema, sentiment, and affected ticker P&L
Each returned item SHALL include `id`, `title`, `summary`, `publisher`, `publishedAt` (ISO 8601 UTC), `url`, `category`, `importance` (`1`–`5`), `sentiment` (`"bullish"`, `"bearish"`, or `"neutral"`), `scoringMethod`, `whyItMatters`, `relatedTickers`, and `affectedTickers` (each with `ticker`, `name`, `lastClose`, `currency`, and cached `dayChangePct`). Entries without a title or HTTP(S) URL SHALL be discarded.

#### Scenario: Matching universe tickers with cached P&L
- **WHEN** an article mentions `NVDA` and `universe_quotes` caches `dayChangePct = 3.4` for `NVDA`
- **THEN** `relatedTickers` includes `"NVDA"` and `affectedTickers` includes `{ ticker: "NVDA", dayChangePct: 3.4, ... }`

#### Scenario: Invalid source entry
- **WHEN** a feed entry has an empty `url` or non-HTTP scheme
- **THEN** the entry is discarded during ingestion

### Requirement: Multi-source aggregation
The news fetcher SHALL aggregate articles from Yahoo Finance macro/index proxies (`^GSPC`, `^NDX`, `^STOXX50E`, `^FTSE`, `^N225`, `^TNX`, `CL=F`, `GC=F`, `DX-Y.NYB`) and a curated list of public financial/central-bank RSS feeds.

#### Scenario: Partial source failure
- **WHEN** one RSS feed times out while Yahoo proxies and remaining RSS feeds succeed
- **THEN** successful articles are stored and the failed feed does not fail the refresh

### Requirement: Cross-source deduplication
Duplicate articles across sources SHALL be collapsed by canonical URL (stripping tracking query parameters) and normalized title similarity, preserving the higher-tier or earliest entry.

#### Scenario: Cross-source duplicate
- **WHEN** proxy `^GSPC` and proxy `^NDX` return the same Reuters headline and URL
- **THEN** only one deduplicated item is stored

### Requirement: Importance and sentiment scoring
When `TYPESAFE_API_KEY` is configured, TypeSafe **Jev** SHALL score each batch in parallel (`Noul` market-moving, `Choice` category, `Choice` sentiment, `Score` importance `1`–`5`) with `scoringMethod = "jev"`. Otherwise, or on Jev error, a deterministic scorer SHALL run (`scoringMethod = "deterministic"`).

#### Scenario: Jev scoring active
- **WHEN** `TYPESAFE_API_KEY` is present and an article covers a surprise rate cut
- **THEN** Jev classifies `category = "macro"`, `sentiment = "bullish"`, scores `importance = 5`, and sets `scoringMethod = "jev"`

#### Scenario: Deterministic fallback
- **WHEN** `TYPESAFE_API_KEY` is not set
- **THEN** the refresh completes using the deterministic scorer with `scoringMethod = "deterministic"`

### Requirement: Non-blocking SQLite cache
Market news SHALL be persisted in SQLite (`market_news` table) with a 2-hour TTL (`market_news` key in `market_refresh`). `GET /api/news` SHALL never wait on external network calls; stale or empty cache returns immediately with `refreshing: true` and launches a single-flight background refresh.

#### Scenario: Empty cache first open
- **WHEN** `GET /api/news` is called with an empty cache
- **THEN** the response returns immediately with `items: []` and `refreshing: true`, while background ingestion starts

### Requirement: Failure cooldown and CLI refresh
After a refresh where all sources fail, the backend SHALL enforce a 15-minute cooldown before automatically retrying while preserving previously cached items. A manual CLI command `python -m app.cli refresh news` SHALL run the refresh synchronously.

#### Scenario: Total failure cooldown
- **WHEN** all news sources fail during a background refresh
- **THEN** previously cached items remain served and no automatic refresh starts for 15 minutes

### Requirement: English News tab UI and visual hierarchy
The `/news` tab SHALL render in **English** using `DESIGN.md` Graphite tokens with a 3-level visual hierarchy: a top **Market Pulse** strip (high-impact count, sentiment distribution bar, top mentioned tickers with cached day P&L), featured **Lead Drivers** (`P5`) cards, standard `P4` cards, and compact secondary rows (`P1`–`P3`). Each card displays a 5-bar signal meter, sentiment pill (`BULLISH`/`BEARISH`/`NEUTRAL`), category chip, tabular timestamps, and polls every `2.5s` while `refreshing === true`.

#### Scenario: Visual hierarchy and sentiment display
- **WHEN** the user opens `/news` with `P5`, `P4`, and `P3` stories cached
- **THEN** `P5` stories render in the Lead Drivers section with sentiment pills and signal meters, distinct from compact `P3` items

#### Scenario: Loading state and progressive display
- **WHEN** the user opens `/news` while `refreshing` is `true` and cache is empty
- **THEN** Graphite skeleton cards are shown and the page polls every `2.5s` until `refreshing` becomes `false`

### Requirement: Affected ticker P&L chips
Each news item in `/news` SHALL render clickable `affectedTickers` chips showing ticker and optional cached day change `DayChange` (`▲`/`▼` P&L), navigating to `/valeur/{ticker}`. Items SHALL NOT carry an `"Analyze in Terminal"` button while the Terminal is paused.

#### Scenario: Ticker chip with cached day P&L
- **WHEN** an item has `affectedTickers` with `NVDA` (`dayChangePct: 3.4`)
- **THEN** the chip displays `NVDA` alongside `▲ +3,4 %` and links to `/valeur/NVDA`

#### Scenario: No Terminal handoff
- **WHEN** the `/news` tab is displayed
- **THEN** no item shows an `"Analyze in Terminal"` button
