import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NO_FILTERS, type Filters, type IndexSectors } from './api'
import { POLL_INTERVAL_MS } from './config'
import { useIndexSectors } from './useIndexSectors'

function payload(refreshing: boolean, tag = ''): IndexSectors {
  return { market: 'us', index: 'sp100', refreshing, sectors: [{ name: `Energy${tag}` } as never] }
}

function jsonResponse(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as Response
}

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>()
const params = (call: number) => new URL(fetchMock.mock.calls[call][0], 'http://test').searchParams
const flush = () => act(() => vi.advanceTimersByTimeAsync(0))
const buy: Filters = { ...NO_FILTERS, consensus: ['buy'] }

beforeEach(() => {
  vi.useFakeTimers()
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('useIndexSectors', () => {
  it('réinterroge tant que refreshing vaut true, puis s’arrête', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload(true, '-1')))
      .mockResolvedValueOnce(jsonResponse(payload(false, '-2')))
    const { result } = renderHook(() => useIndexSectors('us', 'sp100', NO_FILTERS))
    await flush()
    expect(result.current.data?.sectors[0].name).toBe('Energy-1')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    expect(result.current.data?.sectors[0].name).toBe('Energy-2')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(fetchMock.mock.calls[0][0]).toMatch(/^\/api\/markets\/us\/indices\/sp100\/sectors\?/)
  })

  it('s’arrête au démontage, quand on quitte l’onglet', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(true)))
    const { unmount } = renderHook(() => useIndexSectors('us', 'sp100', NO_FILTERS))
    await flush()
    unmount()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('ignore la réponse d’un filtre abandonné', async () => {
    let resolveFirst!: (r: Response) => void
    fetchMock
      .mockImplementationOnce(() => new Promise<Response>((r) => { resolveFirst = r }))
      .mockResolvedValueOnce(jsonResponse(payload(false, '-buy')))
    const { result, rerender } = renderHook(({ filters }) => useIndexSectors('us', 'sp100', filters), {
      initialProps: { filters: NO_FILTERS },
    })
    rerender({ filters: buy })
    await flush()
    resolveFirst(jsonResponse(payload(false, '-all')))
    await flush()
    expect(result.current.data?.sectors[0].name).toBe('Energy-buy')
  })

  it('chaque requête porte les filtres en cours', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(true)))
    renderHook(() => useIndexSectors('us', 'sp100', buy))
    await flush()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 2))
    expect(fetchMock.mock.calls.length).toBeGreaterThan(2)
    fetchMock.mock.calls.forEach((_, i) => expect(params(i).getAll('consensus')).toEqual(['buy']))
  })
})
