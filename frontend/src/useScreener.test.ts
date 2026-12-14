import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Criterion, ScreenerQuery, ScreenerResult, ScreenerSort } from './api'
import { POLL_INTERVAL_MS } from './config'
import { UNIVERSE_STATUS, screenerStock } from './test-utils'
import { criteriaKey, DEBOUNCE_MS, useDebounced, useScreener } from './useScreener'

function payload(refreshing: boolean, tag = ''): ScreenerResult {
  return {
    total: 542, matchCount: 542, missingData: 0, universe: { ...UNIVERSE_STATUS, refreshing },
    stocks: [screenerStock({ ticker: `T${tag}` })],
  }
}

function jsonResponse(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as Response
}

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>()
const body = (call: number) => JSON.parse(String(fetchMock.mock.calls[call][1]!.body)) as ScreenerQuery

const NONE = criteriaKey('all', [])
const PE: Criterion[] = [{ kind: 'range', metric: 'pe', max: 15 }]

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

describe('useScreener', () => {
  it('envoie les critères, le tri et la page en POST', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(false)))
    renderHook(() => useScreener(criteriaKey('any', PE), 'pe', 'asc', true))
    await flush()
    expect(fetchMock.mock.calls[0][0]).toBe('/api/screener')
    expect(fetchMock.mock.calls[0][1]!.method).toBe('POST')
    expect(body(0)).toEqual({ match: 'any', criteria: PE, sort: 'pe', order: 'asc', offset: 0, limit: 20, view: 'rows' })
  })

  it('revient à 20 lignes quand les critères changent', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(false)))
    const { result, rerender } = renderHook(({ key }) => useScreener(key, 'marketCapEur', 'desc', true), {
      initialProps: { key: NONE },
    })
    await flush()
    act(() => result.current.loadMore())
    await flush()
    expect(body(1).limit).toBe(40)

    rerender({ key: criteriaKey('all', PE) })
    await flush()
    expect(body(2)).toMatchObject({ criteria: PE, limit: 20 })
    expect(fetchMock).toHaveBeenCalledTimes(3) // pas de requête intermédiaire à 40 lignes
  })

  it('garde le nombre de lignes quand seul le tri change', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(false)))
    const { result, rerender } = renderHook(({ sort }) => useScreener(NONE, sort, 'desc', true), {
      initialProps: { sort: 'marketCapEur' as ScreenerSort },
    })
    await flush()
    act(() => result.current.loadMore())
    await flush()
    rerender({ sort: 'pe' })
    await flush()
    expect(body(2)).toMatchObject({ sort: 'pe', limit: 40 })
  })

  it('réinterroge pendant un rafraîchissement de l’univers, puis s’arrête', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload(true, '1')))
      .mockResolvedValueOnce(jsonResponse(payload(true, '2')))
      .mockResolvedValueOnce(jsonResponse(payload(false, '3')))
    const { result } = renderHook(() => useScreener(NONE, 'marketCapEur', 'desc', true))
    await flush()
    expect(result.current.data?.stocks[0].ticker).toBe('T1')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    expect(result.current.data?.stocks[0].ticker).toBe('T2')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    expect(result.current.data?.universe.refreshing).toBe(false)
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(3)
  })

  it('ignore une réponse obsolète', async () => {
    let resolveFirst!: (r: Response) => void
    fetchMock
      .mockImplementationOnce(() => new Promise<Response>((r) => { resolveFirst = r }))
      .mockResolvedValueOnce(jsonResponse(payload(false, 'new')))
    const { result, rerender } = renderHook(({ key }) => useScreener(key, 'marketCapEur', 'desc', true), {
      initialProps: { key: NONE },
    })
    rerender({ key: criteriaKey('all', PE) })
    await flush()
    expect(result.current.data?.stocks[0].ticker).toBe('Tnew')
    resolveFirst(jsonResponse(payload(false, 'old')))
    await flush()
    expect(result.current.data?.stocks[0].ticker).toBe('Tnew')
  })

  it('s’arrête quand on quitte l’onglet, et garde ses données', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(true)))
    const { result, rerender } = renderHook(({ active }) => useScreener(NONE, 'marketCapEur', 'desc', active), {
      initialProps: { active: true },
    })
    await flush()
    rerender({ active: false })
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(result.current.data).not.toBeNull()
  })

  it('n’interroge pas tant que l’onglet n’est pas ouvert', async () => {
    renderHook(() => useScreener(NONE, 'marketCapEur', 'desc', false))
    await flush()
    expect(fetchMock).not.toHaveBeenCalled()
  })
})

describe('useDebounced', () => {
  it('ne transmet la valeur que 300 ms après le dernier changement', async () => {
    const { result, rerender } = renderHook(({ v }) => useDebounced(v, DEBOUNCE_MS), { initialProps: { v: 'a' } })
    rerender({ v: 'ab' })
    await act(() => vi.advanceTimersByTimeAsync(200))
    rerender({ v: 'abc' })
    await act(() => vi.advanceTimersByTimeAsync(200))
    expect(result.current).toBe('a')
    await act(() => vi.advanceTimersByTimeAsync(100))
    expect(result.current).toBe('abc')
  })
})
