import { useEffect, useState } from 'react'
import { fetchIndexCalendar, type CalendarDays, type Filters, type IndexCalendar } from './api'
import { POLL_INTERVAL_MS } from './config'
import { filtersKey } from './useIndexStocks'

interface State {
  data: IndexCalendar | null
  error: string | null
}

/**
 * Événements corporate à venir de l'indice, sur l'horizon et avec les filtres en cours (spec corporate-calendar). Redemandés toutes les
 * POLL_INTERVAL_MS tant que `refreshing` vaut true ; l'interrogation s'arrête au démontage (on quitte l'onglet).
 * Toute requête obsolète (autre indice, autres filtres, autre horizon) est annulée et sa réponse ignorée. Une erreur conserve
 * les données ; un changement d'indice les vide.
 */
export function useIndexCalendar(market: string | null, index: string | null, filters: Filters, days: CalendarDays) {
  const [state, setState] = useState<State>({ data: null, error: null })
  const [attempt, setAttempt] = useState(0)
  const fKey = filtersKey(filters)

  useEffect(() => {
    if (!market || !index) return
    const controller = new AbortController()
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined

    setState((s) => ({
      data: s.data && s.data.market === market && s.data.index === index ? s.data : null,
      error: null,
    }))

    const load = async () => {
      try {
        const data = await fetchIndexCalendar(market, index, JSON.parse(fKey) as Filters, days, controller.signal)
        if (!active) return
        setState({ data, error: null })
        if (data.refreshing) timer = setTimeout(load, POLL_INTERVAL_MS)
      } catch (e) {
        if (!active || (e as Error).name === 'AbortError') return
        setState((s) => ({ data: s.data, error: (e as Error).message }))
      }
    }
    load()

    return () => {
      active = false
      controller.abort()
      clearTimeout(timer)
    }
  }, [market, index, fKey, days, attempt])

  return { ...state, retry: () => setAttempt((a) => a + 1) }
}
