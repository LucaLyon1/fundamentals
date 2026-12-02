import { useEffect, useState } from 'react'
import { fetchMacro, type Macro } from './api'
import { POLL_INTERVAL_MS } from './config'

interface State {
  data: Macro | null
  error: string | null
}

/**
 * Données macro (spec macro-dashboard), demandées seulement quand l'onglet Macro est affiché (`active`).
 * Redemandées toutes les POLL_INTERVAL_MS tant que `refreshing` vaut true ; l'interrogation s'arrête dès qu'on
 * quitte l'onglet, et la réponse d'une requête abandonnée est ignorée. Les données sont conservées pour le retour,
 * et une erreur ne les efface pas.
 */
export function useMacro(active: boolean) {
  const [state, setState] = useState<State>({ data: null, error: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    let live = true
    let timer: ReturnType<typeof setTimeout> | undefined

    const load = async () => {
      try {
        const data = await fetchMacro(controller.signal)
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
  }, [active, attempt])

  return { ...state, retry: () => setAttempt((a) => a + 1) }
}
