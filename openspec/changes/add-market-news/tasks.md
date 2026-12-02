# Tasks

## 1. Backend: RSS Ingestion, Deduplication & Scoring

- [x] 1.1 Create `backend/app/source_rss.py` with safe XML/RSS/Atom fetching (`urllib.request`, 10s timeout, entity/DTD guard) and pure `parse_rss(xml_text, source_name)` returning normalized raw article records. Add unit tests with saved RSS/Atom fixtures and malformed/empty URL edge cases.
- [x] 1.2 Create `backend/app/market_news.py` defining proxy ticker catalog, curated RSS feed catalog, canonical URL + Jaccard title deduplication, universe ticker matching (`relatedTickers`), and pure deterministic scorer (`scoringMethod = "deterministic"`). Add unit tests covering dedup, ticker matching, and scoring.
- [x] 1.3 Add optional TypeSafe Jev batch triage adapter (`JevNewsScorer`) in `market_news.py` using `TYPESAFE_API_KEY` (`Noul` + `Choice` + `Score` in parallel) with automatic fallback to deterministic scoring on missing key or API error. Add mock-client unit tests.

## 2. Backend: Cache, Refresher, API & CLI

- [x] 2.1 Add `MarketNewsItemOut` and `MarketNewsOut` to `backend/app/models.py`, and add `market_news` table + `MARKET_NEWS_KEY` + read/write/prune helpers to `backend/app/cache.py`. Add SQLite round-trip tests.
- [x] 2.2 Implement `MarketNewsRefresher` in `backend/app/refresh.py` (single-flight lock, partial source failure tolerance, 15-minute total-failure cooldown, 2h TTL). Add unit tests with injected source mocks.
- [x] 2.3 Expose `GET /api/news` (`category`, `minImportance`, `limit`) in `backend/app/main.py` and `refresh news` in `backend/app/cli.py`. Add `TestClient` tests for empty cache, filtering, 422 validation, and CLI execution.

## 3. Frontend: Route, TopBar & News Tab

- [x] 3.1 Update `frontend/src/router.ts`, `TabNav.tsx`, `TopBar.tsx`, and `App.tsx` to add `/news` (`News`) at the end of `TABS`, exclude it from `isIndexTab`, preserve selected market/index, and display English freshness/refreshing status in `TopBar`.
- [x] 3.2 Add `MarketNewsItem` / `MarketNewsResponse` types and `fetchMarketNews` to `frontend/src/api.ts`, and create `frontend/src/useMarketNews.ts` with 2.5s polling while `refreshing === true`.
- [x] 3.3 Create `frontend/src/components/NewsPage.tsx` (category pills, High-signal/Show-all toggle, Graphite importance badge, tabular timestamps, ticker chips to `/valeur/{ticker}`, `"Analyze in Terminal"` action, skeleton loading state) and styles in `frontend/src/styles/app.css` per `DESIGN.md`.
- [x] 3.4 Add component and hook tests (`NewsPage.test.tsx`, `TopBar.test.tsx`, router tests) and update `PLAN.md` + `DESIGN.md`.
