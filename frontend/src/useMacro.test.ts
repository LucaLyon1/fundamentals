import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Macro } from './api'
import { POLL_INTERVAL_MS } from './config'
import { useMacro } from './useMacro'

function payload(refreshing: boolean, tag = ''): Macro {
  return { lastRefreshedAt: null, refreshing, valuation: [], markets: [{ id: `equities${tag}`, label: '', series: [] }], economy: [] }
}

function jsonResponse(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as Response
}

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>()
const flush = () => act(() => vi.advanceTimersByTimeAsync(0))
const tagOf = (data: Macro | null) => data?.markets[0].id

beforeEach(() => {
  vi.useFakeTimers()
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('useMacro', () => {
  it('n’interroge pas hors de l’onglet', async () => {
    renderHook(() => useMacro(false))
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('réinterroge toutes les 2,5 s tant que refreshing vaut true, puis s’arrête', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload(true, '-1')))
      .mockResolvedValueOnce(jsonResponse(payload(false, '-2')))
    const { result } = renderHook(() => useMacro(true))
    await flush()
    expect(fetchMock.mock.calls[0][0]).toBe('/api/macro')
    expect(tagOf(result.current.data)).toBe('equities-1')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS - 1))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    await act(() => vi.advanceTimersByTimeAsync(1))
    expect(tagOf(result.current.data)).toBe('equities-2')
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('s’arrête quand on quitte l’onglet, et garde les données', async () => {
    fetchMock.mockResolvedValue(jsonResponse(payload(true)))
    const { result, rerender } = renderHook(({ active }) => useMacro(active), { initialProps: { active: true } })
    await flush()
    rerender({ active: false })
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(result.current.data).not.toBeNull()
  })

  it('ignore la réponse d’une requête abandonnée', async () => {
    let resolveFirst!: (r: Response) => void
    fetchMock
      .mockImplementationOnce(() => new Promise<Response>((r) => { resolveFirst = r }))
      .mockResolvedValueOnce(jsonResponse(payload(false, '-new')))
    const { result, rerender } = renderHook(({ active }) => useMacro(active), { initialProps: { active: true } })
    rerender({ active: false })
    rerender({ active: true })
    await flush()
    resolveFirst(jsonResponse(payload(false, '-old')))
    await flush()
    expect(tagOf(result.current.data)).toBe('equities-new')
  })

  it('une erreur garde les données, et retry relance la requête', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(payload(false, '-1')))
      .mockResolvedValueOnce({ ok: false, status: 500, json: async () => ({}) } as Response)
      .mockResolvedValueOnce(jsonResponse(payload(false, '-3')))
    const { result } = renderHook(() => useMacro(true))
    await flush()
    act(() => result.current.retry())
    await flush()
    expect(result.current.error).not.toBeNull()
    expect(tagOf(result.current.data)).toBe('equities-1')
    act(() => result.current.retry())
    await flush()
    expect(result.current.error).toBeNull()
    expect(tagOf(result.current.data)).toBe('equities-3')
  })
})
