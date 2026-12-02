import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NO_FILTERS, type CalendarDays, type Filters, type IndexCalendar } from './api'
import { POLL_INTERVAL_MS } from './config'
import { useIndexCalendar } from './useIndexCalendar'

function payload(refreshing: boolean, tag = ''): IndexCalendar {
  return {
    market: 'us', index: 'sp100', refreshing, from: '2026-11-30', to: '2026-12-29',
    events: [{ date: '2026-12-03', type: 'earnings', stock: { ticker: `AAPL${tag}` } as never }],
  }
}

function jsonResponse(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as Response
}

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>()
const params = (call: number) => new URL(fetchMock.mock.calls[call][0], 'http://test').searchParams
const flush = () => act(() => vi.advanceTimersByTimeAsync(0))
const energy: Filters = { ...NO_FILTERS, sectors: ['Energy'] }
const ticker = (r: { current: ReturnType<typeof useIndexCalendar> }) => r.current.data?.events[0].stock.ticker

beforeEach(() => {
  vi.useFakeTimers()
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('useIndexCalendar', () => {
  it('premier chargement : réinterroge tant que refreshing vaut true, puis s’arrête', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload(true, '-1')))
      .mockResolvedValueOnce(jsonResponse(payload(false, '-2')))
    const { result } = renderHook(() => useIndexCalendar('us', 'sp100', NO_FILTERS, 30))
    await flush()
    expect(ticker(result)).toBe('AAPL-1')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    expect(ticker(result)).toBe('AAPL-2')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(fetchMock.mock.calls[0][0]).toMatch(/^\/api\/markets\/us\/indices\/sp100\/calendar\?/)
  })

  it('s’arrête au démontage, quand on quitte l’onglet', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(true)))
    const { unmount } = renderHook(() => useIndexCalendar('us', 'sp100', NO_FILTERS, 30))
    await flush()
    unmount()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('ignore la réponse d’un horizon abandonné', async () => {
    let resolveFirst!: (r: Response) => void
    fetchMock
      .mockImplementationOnce(() => new Promise<Response>((r) => { resolveFirst = r }))
      .mockResolvedValueOnce(jsonResponse(payload(false, '-7j')))
    const { result, rerender } = renderHook(({ days }) => useIndexCalendar('us', 'sp100', NO_FILTERS, days), {
      initialProps: { days: 30 as CalendarDays },
    })
    rerender({ days: 7 })
    await flush()
    resolveFirst(jsonResponse(payload(false, '-30j')))
    await flush()
    expect(ticker(result)).toBe('AAPL-7j')
    expect(params(1).get('days')).toBe('7')
  })

  it('chaque requête porte l’horizon et les filtres', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(true)))
    renderHook(() => useIndexCalendar('us', 'sp100', energy, 90))
    await flush()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 2))
    expect(fetchMock.mock.calls.length).toBeGreaterThan(2)
    fetchMock.mock.calls.forEach((_, i) => {
      expect(params(i).get('days')).toBe('90')
      expect(params(i).getAll('sector')).toEqual(['Energy'])
    })
  })
})
