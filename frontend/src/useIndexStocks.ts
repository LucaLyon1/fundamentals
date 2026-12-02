import { useEffect, useState } from 'react'
import { fetchIndexStocks, type Filters, type IndexStocks, type SortKey, type SortOrder } from './api'
import { PAGE_SIZE, POLL_INTERVAL_MS } from './config'

interface State {
  data: IndexStocks | null
  error: string | null
}

/** Sérialisation stable des filtres : deux objets égaux donnent la même clé (listes triées, recherche sans espaces). */
export function filtersKey(f: Filters): string {
  return JSON.stringify({
    q: f.q.trim(), sectors: [...f.sectors].sort(), consensus: [...f.consensus].sort(), positiveUpside: f.positiveUpside,
  } satisfies Filters)
}

/**
 * Charge les `pages × PAGE_SIZE` premières valeurs d'un indice retenues par les filtres, dans le tri demandé, puis les redemande
 * toutes les POLL_INTERVAL_MS tant que `refreshing` vaut true. Chaque requête repart de l'offset 0 : une
 * seule réponse met à jour lignes, synthèse et progression, même si l'ordre change pendant un chargement.
 * Au changement d'indice ou de filtre, on revient à une page ; toute requête en cours est annulée et toute réponse
 * obsolète (autre indice, autre filtre, autre tri, autre nombre de pages) est ignorée. Une erreur conserve les données.
 */
export function useIndexStocks(market: string | null, index: string | null, sort: SortKey, order: SortOrder, filters: Filters) {
  const [state, setState] = useState<State>({ data: null, error: null })
  const [attempt, setAttempt] = useState(0)
  const [pages, setPages] = useState(1)

  // Nouvel indice ou nouveaux filtres : retour à une page, ajusté pendant le rendu pour ne pas envoyer de
  // requête intermédiaire. `index` = null (page d'une valeur) suspend le chargement sans rien oublier : au
  // retour sur le même indice, on garde le nombre de pages et les données.
  const fKey = filtersKey(filters)
  const key = market && index ? `${market}/${index}|${fKey}` : null
  const [pagesKey, setPagesKey] = useState(key)
  if (key !== null && key !== pagesKey) {
    setPagesKey(key)
    setPages(1)
  }

  useEffect(() => {
    if (!market || !index) return
    const controller = new AbortController()
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined

    // Nouvel indice : on vide le tableau. Même indice (filtre, tri, page, nouvelle tentative) : on garde les données.
    setState((s) => ({
      data: s.data && s.data.market === market && s.data.index === index ? s.data : null,
      error: null,
    }))

    const load = async () => {
      try {
        const query = { limit: pages * PAGE_SIZE, sort, order, filters: JSON.parse(fKey) as Filters }
        const data = await fetchIndexStocks(market, index, query, controller.signal)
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
    // Les filtres passent par leur clé : un nouvel objet de mêmes valeurs ne relance pas de requête.
  }, [market, index, fKey, sort, order, pages, attempt])

  return {
    ...state,
    retry: () => setAttempt((a) => a + 1),
    loadMore: () => setPages((p) => p + 1),
  }
}
