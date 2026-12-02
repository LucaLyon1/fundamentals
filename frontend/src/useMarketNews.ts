import { useEffect, useState } from 'react'
import { fetchMarketNews, type MarketNewsResponse, type NewsCategory } from './api'
import { POLL_INTERVAL_MS } from './config'

interface State {
  data: MarketNewsResponse | null
  error: string | null
}

/**
 * Market-wide news hook (spec market-news): fetches only while `/news` is active,
 * polls every POLL_INTERVAL_MS while `refreshing === true`, and preserves existing data on error.
 */
export function useMarketNews(
  active: boolean,
  categories: NewsCategory[],
  minImportance: number,
  limit = 50,
) {
  const [state, setState] = useState<State>({ data: null, error: null })
  const [attempt, setAttempt] = useState(0)
  const categoryKey = categories.join(',')

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    let live = true
    let timer: ReturnType<typeof setTimeout> | undefined

    const load = async () => {
      try {
        const data = await fetchMarketNews(
          { categories: categoryKey ? (categoryKey.split(',') as NewsCategory[]) : [], minImportance, limit },
          controller.signal,
        )
        if (!live) return
        setState({ data, error: null })
        if (data.refreshing) timer = setTimeout(load, POLL_INTERVAL_MS)
      } catch (e) {
        if (!live || (e as Error).name === 'AbortError') return
        setState((s) => ({ data: s.data, error: (e as Error).message }))
      }
    }
    load()

    return () => {
      live = false
      controller.abort()
      clearTimeout(timer)
    }
  }, [active, categoryKey, minImportance, limit, attempt])

  return { ...state, retry: () => setAttempt((a) => a + 1) }
}
