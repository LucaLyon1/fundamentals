import { afterEach, describe, expect, it, vi } from 'vitest'
import { fetchIndexStocks, NO_FILTERS, type IndexInfo, type IndexStocks, type IndexSummary, type Market, type Mean, type Sector, type Stock } from './api'
import ftse100 from './__fixtures__/ftse100.json'
import markets from './__fixtures__/markets.json'

// Listes exhaustives des clés des types : `tsc` échoue si une clé manque ou est en trop.
const STOCK_KEYS = [
  'ticker', 'name', 'sector', 'currency', 'financialCurrency', 'indices',
  'pe', 'eps', 'peg', 'evToEbitda', 'priceToCf', 'marketCap', 'dividendYield', 'exDividendDate',
  'recommendationScore', 'recommendationLabel', 'analystCount', 'recommendationBreakdown', 'recommendationScoreChangePct',
  'targetPrice', 'lastClose', 'lastCloseDate', 'dayChange', 'dayChangePct', 'upside', 'upsidePct',
  'vol10', 'vol20', 'vol30', 'vol50', 'nextEarningsDate', 'dataStatus', 'asOf',
] as const satisfies readonly (keyof Stock)[]
const RESPONSE_KEYS = [
  'market', 'index', 'lastRefreshedAt', 'refreshing', 'total', 'okCount', 'lastCloseDate', 'summary',
  'sectors', 'matchCount', 'stocks',
] as const satisfies readonly (keyof IndexStocks)[]
const SECTOR_KEYS = ['name', 'count'] as const satisfies readonly (keyof Sector)[]
const SUMMARY_KEYS = [
  'pe', 'dividendYield', 'recommendationScore', 'recommendationLabel', 'buyCount', 'vol30', 'upsidePct',
] as const satisfies readonly (keyof IndexSummary)[]
const MEAN_KEYS = ['value', 'count'] as const satisfies readonly (keyof Mean)[]
const MARKET_KEYS = ['id', 'label', 'indices'] as const satisfies readonly (keyof Market)[]
const INDEX_KEYS = ['id', 'label', 'count', 'currency'] as const satisfies readonly (keyof IndexInfo)[]

type Exhaustive<T, K> = Exclude<keyof T, K> extends never ? true : false
const exhaustive: [
  Exhaustive<Stock, (typeof STOCK_KEYS)[number]>,
  Exhaustive<IndexStocks, (typeof RESPONSE_KEYS)[number]>,
  Exhaustive<IndexSummary, (typeof SUMMARY_KEYS)[number]>,
  Exhaustive<Mean, (typeof MEAN_KEYS)[number]>,
  Exhaustive<Market, (typeof MARKET_KEYS)[number]>,
  Exhaustive<IndexInfo, (typeof INDEX_KEYS)[number]>,
  Exhaustive<Sector, (typeof SECTOR_KEYS)[number]>,
] = [true, true, true, true, true, true, true]

const sorted = (keys: readonly string[]) => [...keys].sort()

describe('contrat de l’API', () => {
  it('les types couvrent toutes leurs clés', () => {
    expect(exhaustive).toEqual([true, true, true, true, true, true, true])
  })

  it('une réponse réelle d’indice a exactement les clés des types', () => {
    expect(sorted(Object.keys(ftse100))).toEqual(sorted(RESPONSE_KEYS))
    expect(sorted(Object.keys(ftse100.summary))).toEqual(sorted(SUMMARY_KEYS))
    expect(sorted(Object.keys(ftse100.summary.pe))).toEqual(sorted(MEAN_KEYS))
    expect(ftse100.sectors.length).toBeGreaterThan(0)
    for (const sector of ftse100.sectors) expect(sorted(Object.keys(sector))).toEqual(sorted(SECTOR_KEYS))
    for (const stock of ftse100.stocks) {
      expect(sorted(Object.keys(stock))).toEqual(sorted(STOCK_KEYS))
    }
  })

  it('une réponse réelle des marchés a exactement les clés des types', () => {
    for (const market of markets) {
      expect(sorted(Object.keys(market))).toEqual(sorted(MARKET_KEYS))
      for (const index of market.indices) expect(sorted(Object.keys(index))).toEqual(sorted(INDEX_KEYS))
    }
  })
})

describe('fetchIndexStocks', () => {
  afterEach(() => vi.unstubAllGlobals())

  const urlOf = async (filters = NO_FILTERS) => {
    const fetchMock = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) }) as Response)
    vi.stubGlobal('fetch', fetchMock)
    await fetchIndexStocks('us', 'sp100', { limit: 20, sort: 'marketCap', order: 'desc', filters })
    return new URL((fetchMock.mock.calls[0] as unknown as [string])[0], 'http://test').searchParams
  }

  it('omet les filtres vides', async () => {
    const params = await urlOf({ ...NO_FILTERS, q: '   ' })
    expect([...params.keys()].sort()).toEqual(['limit', 'offset', 'order', 'sort'])
  })

  it('répète les secteurs et les consensus, et envoie la recherche sans espaces', async () => {
    const params = await urlOf({
      q: ' apple ', sectors: ['Energy', 'Real Estate'], consensus: ['strong_buy', 'buy'], positiveUpside: true,
    })
    expect(params.get('q')).toBe('apple')
    expect(params.getAll('sector')).toEqual(['Energy', 'Real Estate'])
    expect(params.getAll('consensus')).toEqual(['strong_buy', 'buy'])
    expect(params.get('positiveUpside')).toBe('true')
  })
})
