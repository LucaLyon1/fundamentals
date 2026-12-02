import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { MarketNewsResponse } from './api'
import { POLL_INTERVAL_MS } from './config'
import { useMarketNews } from './useMarketNews'

function payload(refreshing: boolean, title = 'Story'): MarketNewsResponse {
  return {
    lastRefreshedAt: refreshing ? null : '2026-12-02T10:15:00Z',
    refreshing,
    totalCount: 1,
    matchCount: 1,
    items: [
      {
        id: '1',
        title,
        summary: null,
        publisher: 'Reuters',
        publishedAt: '2026-12-02T10:00:00Z',
        url: 'https://reuters.com/1',
        category: 'macro',
        importance: 5,
        scoringMethod: 'deterministic',
        whyItMatters: 'Macro signal',
        relatedTickers: [],
        sentiment: 'neutral',
        tickers: [],
      },
    ],
  }
}

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('useMarketNews', () => {
  it('polls every POLL_INTERVAL_MS while refreshing and stops when done', async () => {
    vi.useFakeTimers()
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: async () => payload(true, 'First') })
      .mockResolvedValueOnce({ ok: true, json: async () => payload(false, 'Updated') })
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useMarketNews(true, ['macro'], 3))
    await act(async () => { await Promise.resolve() })
    expect(result.current.data?.items[0].title).toBe('First')
    expect(fetchMock).toHaveBeenCalledTimes(1)

    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS) })
    expect(result.current.data?.items[0].title).toBe('Updated')
    expect(fetchMock).toHaveBeenCalledTimes(2)

    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 2) })
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('does not fetch when inactive', () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    renderHook(() => useMarketNews(false, [], 3))
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
