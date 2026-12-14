import { useEffect, useState } from 'react'
import { fetchScreener, type Criterion, type Match, type ScreenerResult, type ScreenerSort, type SortOrder } from './api'
import { PAGE_SIZE, POLL_INTERVAL_MS } from './config'

/** Délai entre la dernière frappe et l'envoi des critères (spec stock-screener, « Saisie des bornes »). */
export const DEBOUNCE_MS = 300

/** Vue des résultats : tableau, ou carte PEG × volatilité (spec stock-screener). */
export type ScreenerView = 'table' | 'map'

interface State {
  data: ScreenerResult | null
  error: string | null
}

/** Clé stable des critères envoyés : deux saisies équivalentes donnent la même clé, donc une seule requête. */
export function criteriaKey(match: Match, criteria: Criterion[]): string {
  return JSON.stringify({ match, criteria })
}

/** La valeur, mise à jour `delay` ms après son dernier changement. */
export function useDebounced<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}

/**
 * Résultats du Screener (même mécanique que `useIndexStocks`) : les `pages × PAGE_SIZE` premières valeurs
 * retenues, depuis l'offset 0, redemandées toutes les POLL_INTERVAL_MS tant que l'univers se rafraîchit.
 * De nouveaux critères ramènent à une page ; une réponse obsolète est ignorée. `active` = false (autre onglet,
 * page d'une valeur) suspend les requêtes sans rien oublier : critères, pages et données restent pour le retour.
 */
export function useScreener(key: string, sort: ScreenerSort, order: SortOrder, active: boolean, view: ScreenerView = 'table') {
  const [state, setState] = useState<State>({ data: null, error: null })
  const [attempt, setAttempt] = useState(0)
  const [pages, setPages] = useState(1)

  // Nouveaux critères : retour à une page, ajusté pendant le rendu pour ne pas envoyer de requête intermédiaire.
  const [pagesKey, setPagesKey] = useState(key)
  if (key !== pagesKey) {
    setPagesKey(key)
    setPages(1)
  }

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    let alive = true
    let timer: ReturnType<typeof setTimeout> | undefined
    setState((s) => ({ data: s.data, error: null }))

    const load = async () => {
      try {
        const { match, criteria } = JSON.parse(key) as { match: Match; criteria: Criterion[] }
        const data = await fetchScreener(
          { match, criteria, sort, order, offset: 0, limit: pages * PAGE_SIZE, view: view === 'map' ? 'points' : 'rows' },
          controller.signal)
        if (!alive) return
        setState({ data, error: null })
        if (data.universe.refreshing) timer = setTimeout(load, POLL_INTERVAL_MS)
      } catch (e) {
        if (!alive || (e as Error).name === 'AbortError') return
        setState((s) => ({ data: s.data, error: (e as Error).message }))
      }
    }
    load()

    return () => {
      alive = false
      controller.abort()
      clearTimeout(timer)
    }
  }, [active, key, sort, order, pages, attempt, view])

  return {
    ...state,
    retry: () => setAttempt((a) => a + 1),
    loadMore: () => setPages((p) => p + 1),
  }
}
