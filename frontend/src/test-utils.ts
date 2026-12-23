import { vi } from 'vitest'
import type {
  Criterion, MetricId, ScreenerQuery, ScreenerResult, ScreenerStock, UniverseStatus,
  BacktestResponse, IndexStocks, IndexSummary, Market, MonteCarloResult, ProductConfig, ProductDiagnosis, ProductPrice, ProductUnderlying,
  RecommendationLabel, Sector, SectorStats, SortKey, Stock, StockPageData,
} from './api'
import type { ProductStats } from './terminalTypes'
import markets from './__fixtures__/markets.json'
import { METRICS } from './screenerCatalog'

type Handler = (url: string, init?: RequestInit) => unknown | Promise<unknown>

/**
 * Remplace `fetch` : chaque URL est servie par `handlers[chemin]`, query ignorée (sinon 404).
 * Un handler fonction reçoit l'URL complète et les options de la requête (corps d'un POST). Renvoie le mock.
 * Un handler qui renvoie une `Response` (flux SSE, 204) la sert telle quelle.
 */
export function mockApi(handlers: Record<string, Handler | unknown>) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const h = handlers[url.split('?')[0]]
    if (h === undefined) return { ok: false, status: 404, json: async () => ({}) } as Response
    const body = typeof h === 'function' ? await (h as Handler)(url, init) : h
    // Une vraie réponse (flux SSE, statut 204…) est servie telle quelle.
    if (body instanceof Response) return body
    return { ok: true, status: 200, json: async () => body } as Response
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export const MARKETS = markets as Market[]

export function stock(overrides: Partial<Stock> = {}): Stock {
  return {
    ticker: 'AAA', name: 'Alpha Corp', sector: 'Technology', currency: 'USD', financialCurrency: 'USD',
    indices: ['sp100'], pe: 20, eps: 5, peg: 1.5, evToEbitda: 12, priceToCf: 22, marketCap: 1e11, dividendYield: 1.2,
    exDividendDate: '2026-11-12', recommendationScore: 2.1, recommendationLabel: 'buy', analystCount: 10,
    recommendationBreakdown: { strongBuy: 2, buy: 5, hold: 2, sell: 1, strongSell: 0 }, recommendationScoreChangePct: null,
    targetPrice: 120, lastClose: 100, lastCloseDate: '2026-11-26', dayChange: 0.5, dayChangePct: 0.5,
    upside: 20, upsidePct: 20,
    vol10: 20, vol20: 21, vol30: 22, vol50: 23, vol252: 24, nextEarningsDate: '2027-01-28',
    dataStatus: 'ok', asOf: '2026-11-27T11:00:00Z',
    ...overrides,
  }
}

const NO_MEAN = { value: null, count: 0 }
export const EMPTY_SUMMARY: IndexSummary = {
  pe: NO_MEAN, dividendYield: NO_MEAN, recommendationScore: NO_MEAN, recommendationLabel: null,
  buyCount: NO_MEAN, vol30: NO_MEAN, upsidePct: NO_MEAN,
}

function sectorsOf(stocks: Stock[]): Sector[] {
  const counts = new Map<string, number>()
  for (const s of stocks) if (s.sector) counts.set(s.sector, (counts.get(s.sector) ?? 0) + 1)
  return [...counts].map(([name, count]) => ({ name, count })).sort((a, b) => a.name.localeCompare(b.name, 'fr'))
}

/** Agrégats d'un secteur : Technology, 12 valeurs, 34,5 % de l'indice, sauf surcharge. */
export function sectorStats(overrides: Partial<SectorStats> = {}): SectorStats {
  return {
    name: 'Technology', count: 12, weight: 34.5, dayChangePct: { value: 0.8, count: 12 },
    summary: {
      pe: { value: 31.2, count: 12 }, dividendYield: { value: 0.9, count: 12 },
      recommendationScore: { value: 1.8, count: 12 }, recommendationLabel: 'buy', buyCount: { value: 9, count: 12 },
      vol30: { value: 38.4, count: 12 }, upsidePct: { value: 14.2, count: 12 },
    },
    ...overrides,
  }
}

/** Réponse d'indice ; les métadonnées sont déduites de `stocks` (tout l'indice) sauf surcharge. */
export function indexStocks(market: string, index: string, stocks: Stock[], overrides: Partial<IndexStocks> = {}): IndexStocks {
  const dates = stocks.map((s) => s.lastCloseDate).filter((d): d is string => d != null).sort()
  return {
    market, index, lastRefreshedAt: '2026-11-27T11:00:00Z', refreshing: false,
    total: stocks.length,
    okCount: stocks.filter((s) => s.dataStatus === 'ok').length,
    lastCloseDate: dates.at(-1) ?? null,
    summary: EMPTY_SUMMARY,
    sectors: sectorsOf(stocks),
    matchCount: stocks.length,
    stocks,
    ...overrides,
  }
}

const fold = (s: string) => s.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()

/** Faux serveur : filtre, trie (valeurs nulles en fin de liste) et pagine `stocks` comme l'API. */
export function serveIndex(market: string, index: string, stocks: Stock[], overrides: Partial<IndexStocks> = {}): Handler {
  return (url) => {
    const q = new URL(url, 'http://test').searchParams
    const key = q.get('sort') as SortKey | null
    const sign = q.get('order') === 'desc' ? -1 : 1
    const text = fold(q.get('q') ?? '')
    const sectors = q.getAll('sector')
    const labels = q.getAll('consensus') as RecommendationLabel[]
    let rows = stocks.filter((s) =>
      (!text || fold(s.name).includes(text) || fold(s.ticker).includes(text))
      && (sectors.length === 0 || (s.sector != null && sectors.includes(s.sector)))
      && (labels.length === 0 || (s.recommendationLabel != null && labels.includes(s.recommendationLabel)))
      && (q.get('positiveUpside') !== 'true' || (s.upsidePct ?? 0) > 0))
    const matchCount = rows.length
    if (key) {
      const present = rows.filter((s) => s[key] != null)
      present.sort((a, b) => {
        const va = a[key]!, vb = b[key]!
        return sign * (typeof va === 'string' ? va.localeCompare(vb as string, 'fr') : (va as number) - (vb as number))
      })
      rows = [...present, ...rows.filter((s) => s[key] == null)]
    }
    const offset = Number(q.get('offset') ?? 0)
    const limit = q.has('limit') ? Number(q.get('limit')) : rows.length
    return { ...indexStocks(market, index, stocks, overrides), matchCount, stocks: rows.slice(offset, offset + limit) }
  }
}

/** Réponse de `GET /api/stocks/{ticker}` : Apple, historique de 200 à 224,80, sauf surcharge. */
export function stockPage(overrides: Partial<StockPageData> = {}): StockPageData {
  const history = Array.from({ length: 6 }, (_, i) => ({
    date: ['2026-06-30', '2026-07-01', '2026-08-03', '2026-09-01', '2026-10-14', '2026-11-25'][i],
    close: [200, 205, 210, 215, 220, 224.8][i],
  }))
  return {
    market: 'us', indices: ['sp100', 'nasdaq100'], lastRefreshedAt: '2026-11-27T11:00:00Z', refreshing: false,
    stock: stock({
      ticker: 'AAPL', name: 'Apple Inc.', sector: 'Technology', lastClose: 355.58, lastCloseDate: '2026-11-25',
      dayChangePct: 0.43, peg: 0.8,
    }),
    history,
    details: {
      totalRevenue: 478834000000, revenueGrowth: 11.7, earningsGrowth: 14.1, grossMargin: 48.8, operatingMargin: 33,
      profitMargin: 27.6, returnOnEquity: 142.3, totalDebt: 94.5e9, totalCash: 56.7e9, debtToEquity: 0.84,
      freeCashflow: 105.7e9, beta: 1.09, fiftyTwoWeekHigh: 360.83, fiftyTwoWeekLow: 243.42,
    },
    consensusTrend: (['-3m', '-2m', '-1m', '0m'] as const).map((period) => ({
      period, strongBuy: 6, buy: 20, hold: 13, sell: 3, strongSell: 3,
    })),
    targetRange: { low: 250, mean: 345.63, median: 355, high: 425 },
    news: { items: [], fetchedAt: null, refreshing: false },
    revisions: { votes: [] },
    ...overrides,
  }
}

// --- Screener -----------------------------------------------------------------------------

const NO_METRICS = Object.fromEntries(METRICS.map((m) => [m.id, null])) as Record<MetricId, number | null>

/** Valeur du Screener : Alpha Corp, américaine, indicateurs absents sauf surcharge. */
export function screenerStock(overrides: Partial<ScreenerStock> = {}): ScreenerStock {
  return {
    ...NO_METRICS,
    ticker: 'AAA', name: 'Alpha Corp', market: 'us', indices: ['sp100'], sector: 'Technology', currency: 'USD',
    recommendationLabel: null, deepAsOf: null,
    ...overrides,
  }
}

export const UNIVERSE_STATUS: UniverseStatus = {
  lastRefreshedAt: '2026-11-30T09:15:00Z', refreshing: false,
  fx: { date: '2026-11-30', rates: { USD: 1.0954, GBP: 0.8521, JPY: 160.41 } },
  deep: { fresh: 480, total: 542, running: true },
}

function evaluate(s: ScreenerStock, c: Criterion): boolean | null {
  if (c.kind === 'range') {
    const v = s[c.metric]
    return v == null ? null : (c.min == null || v >= c.min) && (c.max == null || v <= c.max)
  }
  if (c.field === 'market') return c.values.includes(s.market)
  if (c.field === 'index') return s.indices.some((i) => c.values.includes(i))
  const v = c.field === 'sector' ? s.sector : s.recommendationLabel
  return v == null ? null : c.values.includes(v)
}

/** Faux serveur du Screener : évalue, trie (valeurs nulles en fin de liste) et pagine `stocks` comme l'API. */
export function serveScreener(stocks: ScreenerStock[], universe: Partial<UniverseStatus> = {}): Handler {
  return (_url, init) => {
    const q = JSON.parse(String(init?.body)) as ScreenerQuery
    let missing = 0
    const kept = stocks.filter((s) => {
      if (q.criteria.length === 0) return true
      const results = q.criteria.map((c) => evaluate(s, c))
      const ok = q.match === 'all' ? results.every((r) => r === true) : results.some((r) => r === true)
      if (!ok && results.includes(null)) missing += 1
      return ok
    })
    const key = q.sort
    const sign = q.order === 'desc' ? -1 : 1
    const present = kept.filter((s) => s[key] != null)
    present.sort((a, b) => (key === 'name' ? sign * a.name.localeCompare(b.name, 'fr') : sign * (a[key]! - b[key]!)))
    const rows = [...present, ...kept.filter((s) => s[key] == null)]
    const points = q.view === 'points' ? kept.map(({ ticker, name, peg, vol252 }) => ({ ticker, name, peg, vol252 })) : null
    return {
      total: stocks.length, matchCount: kept.length, missingData: missing,
      universe: { ...UNIVERSE_STATUS, ...universe },
      stocks: points ? [] : rows.slice(q.offset, q.offset + q.limit),
      points,
    } satisfies ScreenerResult
  }
}

/** Corps des requêtes envoyées au Screener, dans l'ordre. */
export function screenerBodies(fetchMock: ReturnType<typeof mockApi>): ScreenerQuery[] {
  return fetchMock.mock.calls
    .filter((c) => (c[0] as string) === '/api/screener')
    .map((c) => JSON.parse(String((c[1] as RequestInit).body)) as ScreenerQuery)
}

// --- Structuration (spec product-builder) ---------------------------------------------------

/** Bornes et défauts du moteur, tels que `GET /api/products/config` les sert. */
export const PRODUCT_CONFIG: ProductConfig = {
  bounds: {
    maturityMonths: [12, 96], autocallBarrierPct: [50, 150], autocallStepDownPct: [0, 10], couponBarrierPct: [10, 150],
    protectionBarrierPct: [10, 100], couponRateAnnualPct: [0, 50], capitalProtectionFloorPct: [50, 100],
    capPct: [50, 200], bonusLevelPct: [100, 200], knockOutBarrierPct: [101, 200], rebatePct: [0, 30],
  },
  defaults: {
    autocall_phoenix: {
      maturityMonths: 36, observationFrequency: 'quarterly', autocallBarrierPct: 100, autocallStepDownPct: 0,
      autocallStepDownFrequency: 'observation', couponBarrierPct: 70, memoryCoupon: true, protectionBarrierPct: 60,
      barrierObservation: 'european',
    },
    athena: {
      maturityMonths: 36, observationFrequency: 'annual', autocallBarrierPct: 100, autocallStepDownPct: 0,
      autocallStepDownFrequency: 'observation', protectionBarrierPct: 60, barrierObservation: 'european',
    },
    barrier_reverse_convertible: {
      maturityMonths: 12, observationFrequency: 'quarterly', protectionBarrierPct: 60, barrierObservation: 'european',
    },
    capital_protected_note: { maturityMonths: 60, capitalProtectionFloorPct: 100 },
    shark_fin: {
      maturityMonths: 24, capitalProtectionFloorPct: 100, knockOutBarrierPct: 140, barrierObservation: 'european',
      rebatePct: 2,
    },
    discount_certificate: { maturityMonths: 12, capPct: 100 },
    bonus_certificate: {
      maturityMonths: 24, protectionBarrierPct: 70, barrierObservation: 'american', bonusLevelPct: 115, capPct: 130,
    },
  },
}

export function productUnderlying(ticker: string, overrides: Partial<ProductUnderlying> = {}): ProductUnderlying {
  return {
    ticker, name: `${ticker} SA`, market: 'europe', inUniverse: true, status: 'ok', currency: 'EUR',
    sector: 'Technology', initialLevel: 100, initialDate: '2026-12-10', peg: 1.2, vol252: 28.4, kind: 'stock',
    dividendYield: 1.5, dividendSource: 'yahoo',
    upsidePct: 12, ...overrides,
  }
}

/** Réponse de `POST /api/products/price` : Phoenix trimestriel de 3 ans au pair de 8,40 %, sauf surcharge. */
export function productPrice(tickers: string[], overrides: Partial<ProductPrice> = {}): ProductPrice {
  return {
    underlyings: tickers.map((t) => productUnderlying(t)),
    terms: {
      archetype: 'autocall_phoenix', basketMode: tickers.length > 1 ? 'worst_of' : 'single', maturityMonths: 36,
      observationFrequency: 'quarterly', autocallBarrierPct: 100, autocallStepDownPct: 0,
      autocallStepDownFrequency: 'observation', couponBarrierPct: 70, memoryCoupon: true, protectionBarrierPct: 60,
      barrierObservation: 'european', couponRateAnnualPct: null, capitalProtectionFloorPct: null, capPct: null,
      bonusLevelPct: null, knockOutBarrierPct: null, rebatePct: null,
    },
    schedule: Array.from({ length: 12 }, (_, i) => ({
      index: i + 1, month: 3 * (i + 1), maturity: i === 11, autocallBarrierPct: i === 11 ? null : 100,
      couponBarrierPct: 70,
    })),
    error: null, fairCouponPct: 8.4, fairParticipationPct: null, fairPricePct: null, noFairValue: false,
    valueAtCouponPct: null,
    rate: { currency: 'EUR', rate: 2.5, label: 'Taux de dépôt de la BCE', note: null },
    provenance: { sources: ['yahoo:history'], asOf: '2026-12-10T18:00:00Z', stale: false },
    ...overrides,
  }
}

/** Indicateurs simulés d'un Phoenix trimestriel de 3 ans : 72 % de rappel anticipé, durée de vie de 1,42 an. */
export function productStats(overrides: Partial<ProductStats> = {}): ProductStats {
  const recalls = [20, 12, 9, 7, 5, 4, 4, 3, 3, 3, 2, 28]
  return {
    fairCouponPct: 8.4, fairParticipationPct: null, noFairValue: false, referenceCouponPct: 8.4, valueAtCouponPct: null,
    earlyRecallProbability: 72, expectedLifeYears: 1.42, lossProbability: 9.5, meanLossPct: 41.2,
    protectionBreachProbability: 9.5, couponRatio: 88, repaymentP10: 92, repaymentP50: 106, repaymentP90: 112,
    observations: recalls.map((p, i) => ({
      index: i + 1, month: 3 * (i + 1), maturity: i === 11, autocallBarrierPct: i === 11 ? null : 100,
      couponBarrierPct: 70, recallProbability: p, couponProbability: 90 - i,
    })),
    ...overrides,
  }
}

/** Réponse de `POST /api/products/diagnosis` : worst-of des valeurs données, sauf surcharge. */
export function productDiagnosis(tickers: string[], overrides: Partial<ProductDiagnosis> = {}): ProductDiagnosis {
  const price = productPrice(tickers)
  return {
    underlyings: tickers.map((t, i) => productUnderlying(t, i === 2 ? { sector: 'Consumer Cyclical', upsidePct: null } : {})),
    terms: price.terms, error: null,
    profile: {
      label: 'balanced', score: 3, factors: [
        { id: 'volatility', value: 31.2, level: 1 },
        ...(tickers.length > 1 ? [{ id: 'correlation' as const, value: 0.48, level: 1 as const }] : []),
        { id: 'loss', value: 9.5, level: 0 },
      ],
    },
    basket: {
      count: tickers.length, meanVol252: 31.2, meanCorrelation: tickers.length > 1 ? 0.48 : null,
      correlationMethod: 'daily', correlationWindow: '1 an', meanDividendYield: 1.5, meanUpsidePct: 12.5, indexCount: 0,
      upsideCount: Math.min(tickers.length, 2), sectors: tickers.length > 2 ? ['Technology', 'Consumer Cyclical'] : ['Technology'],
    },
    riskWorstOf: tickers.length > 1 ? {
      protectionBarrierPct: 60, meanRisk: 10.2, worstBelowProtectionProbability: 21.7, lossProbability: 9.5,
      assets: tickers.map((t, i) => ({ ticker: t, belowProtectionProbability: 9 + i, worstProbability: [50, 30, 20][i] ?? 0 })),
    } : null,
    stats: productStats(), rate: price.rate, provenance: price.provenance,
    ...overrides,
  }
}

/** Réponse de `POST /api/products/monte-carlo` : quatre blocs pour 20 000 trajectoires, sauf surcharge. */
export function monteCarloResult(tickers: string[], paths = 20000, overrides: Partial<MonteCarloResult> = {}): MonteCarloResult {
  const price = productPrice(tickers)
  return {
    terms: price.terms, schedule: price.schedule, error: null, paths, seconds: 3.4, stats: productStats(),
    figures: {
      convergence: Array.from({ length: paths / 5000 }, (_, i) => ({ paths: 5000 * (i + 1), fairCouponPct: 8.3 + i * 0.03 })),
      histogram: [
        { low: 30, high: 35, probability: 4 }, { low: 60, high: 65, probability: 5.5 }, { low: 100, high: 105, probability: 30 },
        { low: 105, high: 110, probability: 60.5 },
      ],
      belowNominalProbability: 9.5,
      life: productStats().observations.map((r) => ({ index: r.index, month: r.month, probability: r.recallProbability! })),
      sample: [[95, 102], [90, 85, 99, 101], [80, 70, 65, 60, 58, 55, 52, 50, 49, 47, 45, 44]],
    },
    provenance: price.provenance,
    ...overrides,
  }
}

/** Backtest roulé (spec product-backtest) : deux rolls terminés (un rappel, une échéance avec perte), un en cours. */
export function backtestResult(tickers: string[], overrides: Partial<BacktestResponse> = {}): BacktestResponse {
  return {
    terms: productPrice(tickers).terms, error: null, referenceSource: 'fair', provenance: null,
    result: {
      referencePct: 9.4, measure: 'coupon', start: '2016-12-23', end: '2022-12-23', historyStart: null,
      product: { finalValue: 81.2, annualReturnPct: -3.41, maxDrawdownPct: -27.3 },
      basket: { finalValue: 112.5, annualReturnPct: 1.98, maxDrawdownPct: -38.6 },
      rollsDone: 2, called: 1, matured: 0, losses: 1, worstLaunch: '2019-12-23', worstTotalPct: 73.8,
      averageLifeYears: 2, crisisRolls: 1, crisisLosses: 1,
      crises: [
        { name: 'Covid-19', start: '2020-02-19', end: '2020-03-23', basketChangePct: -33.9, rolls: 1, losses: 1,
          worstTotalPct: 73.8, productThroughPct: -25.8, basketThroughPct: -6.3 },
        { name: 'Inflation et hausse des taux', start: '2022-01-03', end: '2022-10-12', basketChangePct: -18.2, rolls: 2,
          losses: 1, worstTotalPct: 73.8, productThroughPct: null, basketThroughPct: null },
      ],
      productCurve: [
        { date: '2016-12-23', value: 100 }, { date: '2017-12-26', value: 109.4 },
        { date: '2020-12-23', value: 109.4 }, { date: '2022-12-23', value: 81.2 },
      ],
      basketCurve: [
        { date: '2016-12-23', value: 100 }, { date: '2019-06-24', value: 120 }, { date: '2022-12-23', value: 112.5 },
      ],
      rolls: [
        { launch: '2016-12-23', outcome: 'called', observation: 1, end: '2017-12-26', lifeYears: 1, totalPct: 109.4,
          value: 109.4, basketLevelPct: null },
        { launch: '2017-12-26', outcome: 'loss', observation: null, end: '2022-12-23', lifeYears: 3, totalPct: 73.8,
          value: 81.2, basketLevelPct: null },
        { launch: '2022-12-23', outcome: 'running', observation: null, end: null, lifeYears: null, totalPct: null,
          value: null, basketLevelPct: 96.4 },
      ],
    },
    ...overrides,
  }
}
