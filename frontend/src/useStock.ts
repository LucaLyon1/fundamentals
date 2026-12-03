import { useEffect, useState } from 'react'
import { ApiError, fetchStock, type StockPageData } from './api'
import { POLL_INTERVAL_MS } from './config'

interface State {
  data: StockPageData | null
  error: string | null
  notFound: boolean
}

/**
 * Charge la page d'une valeur, puis la redemande toutes les POLL_INTERVAL_MS tant que son marché, ses
 * actualités ou ses révisions sont en cours de récupération. Au changement de valeur ou au départ de la page, la requête en
 * cours est annulée et l'interrogation s'arrête. Un 404 signale une valeur introuvable.
 */
export function useStock(ticker: string) {
  const [state, setState] = useState<State>({ data: null, error: null, notFound: false })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined

    setState((s) => ({
      data: s.data?.stock.ticker === ticker ? s.data : null,
      error: null,
      notFound: false,
    }))

    const load = async () => {
      try {
        const data = await fetchStock(ticker, controller.signal)
        if (!active) return
        setState({ data, error: null, notFound: false })
        if (data.refreshing || data.news.refreshing || data.revisions.refreshing) timer = setTimeout(load, POLL_INTERVAL_MS)
      } catch (e) {
        if (!active || (e as Error).name === 'AbortError') return
        if (e instanceof ApiError && e.status === 404) setState({ data: null, error: null, notFound: true })
        else setState((s) => ({ ...s, error: (e as Error).message }))
      }
    }
    load()

    return () => {
      active = false
      controller.abort()
      clearTimeout(timer)
    }
  }, [ticker, attempt])

  return { ...state, retry: () => setAttempt((a) => a + 1) }
}
