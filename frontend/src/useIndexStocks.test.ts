import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NO_FILTERS, type Filters, type IndexStocks, type SortKey, type SortOrder } from './api'
import { POLL_INTERVAL_MS } from './config'
import { EMPTY_SUMMARY } from './test-utils'
import { useIndexStocks as useHook } from './useIndexStocks'

function payload(market: string, index: string, refreshing: boolean, tag = ''): IndexStocks {
  return {
    market, index, lastRefreshedAt: null, refreshing, total: 101, okCount: 0, lastCloseDate: null,
    summary: EMPTY_SUMMARY, sectors: [], matchCount: 101, stocks: [{ ticker: `${index}${tag}` } as never],
  }
}

/** Tri par défaut de l'écran et aucun filtre, sauf mention contraire. */
const useIndexStocks = (
  market: string, index: string, sort: SortKey = 'marketCap', order: SortOrder = 'desc', filters: Filters = NO_FILTERS,
) => useHook(market, index, sort, order, filters)

const energy: Filters = { ...NO_FILTERS, sectors: ['Energy'] }

const params = (call: number) => new URL(fetchMock.mock.calls[call][0], 'http://test').searchParams

function jsonResponse(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as Response
}

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>()

beforeEach(() => {
  vi.useFakeTimers()
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const flush = () => act(() => vi.advanceTimersByTimeAsync(0))

describe('useIndexStocks', () => {
  it('réinterroge tant que refreshing vaut true, puis s’arrête', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', true, '-1')))
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', true, '-2')))
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', false, '-3')))
    const { result } = renderHook(() => useIndexStocks('us', 'sp100'))
    await flush()
    expect(result.current.data?.stocks[0].ticker).toBe('sp100-1')

    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    expect(result.current.data?.stocks[0].ticker).toBe('sp100-2')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    expect(result.current.data?.refreshing).toBe(false)

    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(3) // fin de l'interrogation
  })

  it('ignore la réponse d’un indice abandonné', async () => {
    let resolveFirst!: (r: Response) => void
    fetchMock
      .mockImplementationOnce(() => new Promise<Response>((r) => { resolveFirst = r }))
      .mockResolvedValueOnce(jsonResponse(payload('us', 'nasdaq100', false)))
    const { result, rerender } = renderHook(({ index }) => useIndexStocks('us', index), {
      initialProps: { index: 'sp100' },
    })
    rerender({ index: 'nasdaq100' })
    await flush()
    expect(result.current.data?.index).toBe('nasdaq100')

    resolveFirst(jsonResponse(payload('us', 'sp100', false)))
    await flush()
    expect(result.current.data?.index).toBe('nasdaq100')
    expect((fetchMock.mock.calls[0][1]?.signal as AbortSignal).aborted).toBe(true)
  })

  it('conserve les données en cas d’erreur et permet de réessayer', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', true)))
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', false, '-ok')))
    const { result } = renderHook(() => useIndexStocks('us', 'sp100'))
    await flush()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    expect(result.current.error).toBe("L'API ne répond pas.")
    expect(result.current.data?.index).toBe('sp100')

    act(() => result.current.retry())
    await flush()
    expect(result.current.error).toBeNull()
    expect(result.current.data?.stocks[0].ticker).toBe('sp100-ok')
  })

  it('vide le tableau au changement d’indice', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', false)))
      .mockImplementationOnce(() => new Promise<Response>(() => {}))
    const { result, rerender } = renderHook(({ index }) => useIndexStocks('us', index), {
      initialProps: { index: 'sp100' },
    })
    await flush()
    rerender({ index: 'nasdaq100' })
    await flush()
    expect(result.current.data).toBeNull()
  })

  it('n’interroge que l’indice affiché', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload('us', 'sp100', true)))
    renderHook(() => useIndexStocks('us', 'sp100'))
    await flush()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3))
    const urls = fetchMock.mock.calls.map((c) => c[0])
    expect(urls.length).toBeGreaterThan(1)
    expect(urls.every((u) => u.startsWith('/api/markets/us/indices/sp100/stocks?'))).toBe(true)
  })

  it('première requête : 20 premières valeurs dans le tri courant', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload('us', 'sp100', false)))
    renderHook(() => useIndexStocks('us', 'sp100'))
    await flush()
    expect(Object.fromEntries(params(0))).toEqual({ offset: '0', limit: '20', sort: 'marketCap', order: 'desc' })
  })

  it('« Afficher 20 de plus » : 40 valeurs depuis le début', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload('us', 'sp100', false)))
    const { result } = renderHook(() => useIndexStocks('us', 'sp100'))
    await flush()
    act(() => result.current.loadMore())
    await flush()
    expect(params(1).get('offset')).toBe('0')
    expect(params(1).get('limit')).toBe('40')
  })

  it('interrogation limitée aux lignes chargées', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload('us', 'nasdaq100', true)))
    const { result } = renderHook(() => useIndexStocks('us', 'nasdaq100'))
    await flush()
    act(() => result.current.loadMore())
    await flush()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    const last = fetchMock.mock.calls.length - 1
    expect(last).toBeGreaterThan(1)
    expect(params(last).get('limit')).toBe('40')
  })

  it('changement de tri : nouvelle requête, réponse de l’ancien tri ignorée, données conservées', async () => {
    let resolveSecond!: (r: Response) => void
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', false, '-cap')))
      .mockImplementationOnce(() => new Promise<Response>((r) => { resolveSecond = r }))
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', false, '-pe')))
    const { result, rerender } = renderHook(({ sort }) => useIndexStocks('us', 'sp100', sort, 'asc'), {
      initialProps: { sort: 'marketCap' as SortKey },
    })
    await flush()
    rerender({ sort: 'peg' })
    await flush()
    expect(result.current.data?.stocks[0].ticker).toBe('sp100-cap') // pas de tableau vide pendant le tri
    rerender({ sort: 'pe' })
    await flush()
    expect(params(2).get('sort')).toBe('pe')
    resolveSecond(jsonResponse(payload('us', 'sp100', false, '-peg')))
    await flush()
    expect(result.current.data?.stocks[0].ticker).toBe('sp100-pe')
  })

  it('changement d’indice : retour à 20 lignes', async () => {
    fetchMock.mockImplementation(async (url) =>
      jsonResponse(payload('us', url.includes('nasdaq100') ? 'nasdaq100' : 'sp100', false)))
    const { result, rerender } = renderHook(({ index }) => useIndexStocks('us', index), {
      initialProps: { index: 'sp100' },
    })
    await flush()
    act(() => result.current.loadMore())
    act(() => result.current.loadMore())
    await flush()
    rerender({ index: 'nasdaq100' })
    await flush()
    const nasdaq = fetchMock.mock.calls.map((c) => c[0]).filter((u) => u.includes('nasdaq100'))
    expect(nasdaq.length).toBeGreaterThan(0)
    expect(nasdaq.every((u) => u.includes('limit=20'))).toBe(true)
  })

  it('modification d’un filtre : retour à 20 lignes, données conservées', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload('us', 'sp100', false)))
    const { result, rerender } = renderHook(({ filters }) => useIndexStocks('us', 'sp100', 'marketCap', 'desc', filters), {
      initialProps: { filters: NO_FILTERS },
    })
    await flush()
    act(() => result.current.loadMore())
    act(() => result.current.loadMore())
    await flush()
    expect(params(fetchMock.mock.calls.length - 1).get('limit')).toBe('60')
    rerender({ filters: energy })
    expect(result.current.data).not.toBeNull() // pas de tableau vide pendant le filtrage
    await flush()
    const last = params(fetchMock.mock.calls.length - 1)
    expect(last.get('limit')).toBe('20')
    expect(last.getAll('sector')).toEqual(['Energy'])
  })

  it('chargement en cours : chaque requête périodique porte les filtres', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload('us', 'sp100', true)))
    renderHook(() => useIndexStocks('us', 'sp100', 'marketCap', 'desc', energy))
    await flush()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 2))
    expect(fetchMock.mock.calls.length).toBeGreaterThan(2)
    fetchMock.mock.calls.forEach((_, i) => expect(params(i).getAll('sector')).toEqual(['Energy']))
  })

  it('ignore la réponse d’un filtre abandonné', async () => {
    let resolveFirst!: (r: Response) => void
    fetchMock
      .mockImplementationOnce(() => new Promise<Response>((r) => { resolveFirst = r }))
      .mockResolvedValueOnce(jsonResponse(payload('us', 'sp100', false, '-energy')))
    const { result, rerender } = renderHook(({ filters }) => useIndexStocks('us', 'sp100', 'marketCap', 'desc', filters), {
      initialProps: { filters: NO_FILTERS },
    })
    rerender({ filters: energy })
    await flush()
    resolveFirst(jsonResponse(payload('us', 'sp100', false, '-all')))
    await flush()
    expect(result.current.data?.stocks[0].ticker).toBe('sp100-energy')
  })

  it('des filtres égaux dans un nouvel objet n’envoient pas de nouvelle requête', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload('us', 'sp100', false)))
    const { rerender } = renderHook(({ filters }) => useIndexStocks('us', 'sp100', 'marketCap', 'desc', filters), {
      initialProps: { filters: { ...NO_FILTERS, sectors: ['Energy', 'Utilities'] } as Filters },
    })
    await flush()
    rerender({ filters: { ...NO_FILTERS, sectors: ['Utilities', 'Energy'] } })
    rerender({ filters: { ...NO_FILTERS, sectors: ['Energy', 'Utilities'] } })
    await flush()
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})
