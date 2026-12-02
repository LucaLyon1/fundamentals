import { useSyncExternalStore } from 'react'

/**
 * Écrans : les onglets d'un indice, Dashboard (`/`), Secteurs (`/secteurs`) et Calendrier corporate
 * (`/calendrier`), l'onglet Screener (`/screener`), sur tous les marchés, les onglets Macro (`/macro`), News (`/news`)
 * et Terminal (`/terminal`), et la page d'une valeur (`/valeur/{ticker}`). Tout autre chemin mène au Dashboard.
 */
export type Route =
  | { name: 'table' } | { name: 'screener' } | { name: 'sectors' } | { name: 'calendar' } | { name: 'macro' }
  | { name: 'news' } | { name: 'terminal' } | { name: 'stock'; ticker: string }
export type TabRoute = Exclude<Route, { name: 'stock' }>
export type IndexTabRoute = Exclude<TabRoute, { name: 'screener' } | { name: 'macro' } | { name: 'news' } | { name: 'terminal' }>

/** Onglets, dans l'ordre de la navigation (spec index-tabs). */
export const TABS: { route: TabRoute['name']; path: string; label: string }[] = [
  { route: 'table', path: '/', label: 'Dashboard' },
  { route: 'screener', path: '/screener', label: 'Screener' },
  { route: 'sectors', path: '/secteurs', label: 'Secteurs' },
  { route: 'calendar', path: '/calendrier', label: 'Calendrier corporate' },
  { route: 'macro', path: '/macro', label: 'Macro' },
  { route: 'news', path: '/news', label: 'News' },
  { route: 'terminal', path: '/terminal', label: 'Terminal' },
]

/** Un des onglets : cible du lien de retour de la page d'une valeur. */
export function isTab(route: Route): route is TabRoute {
  return route.name !== 'stock'
}

/** Un onglet de l'indice choisi : synthèse, barre de filtres et liste de l'indice. */
export function isIndexTab(route: Route): route is IndexTabRoute {
  return route.name === 'table' || route.name === 'sectors' || route.name === 'calendar'
}

const STOCK_PATH = /^\/valeur\/([^/]+)\/?$/
const SECTORS_PATH = /^\/secteurs\/?$/
const CALENDAR_PATH = /^\/calendrier\/?$/
const SCREENER_PATH = /^\/screener\/?$/
const MACRO_PATH = /^\/macro\/?$/
const NEWS_PATH = /^\/news\/?$/
const TERMINAL_PATH = /^\/terminal\/?$/

export function parseRoute(pathname: string): Route {
  if (SECTORS_PATH.test(pathname)) return { name: 'sectors' }
  if (CALENDAR_PATH.test(pathname)) return { name: 'calendar' }
  if (SCREENER_PATH.test(pathname)) return { name: 'screener' }
  if (MACRO_PATH.test(pathname)) return { name: 'macro' }
  if (NEWS_PATH.test(pathname)) return { name: 'news' }
  if (TERMINAL_PATH.test(pathname)) return { name: 'terminal' }
  const match = STOCK_PATH.exec(pathname)
  if (!match) return { name: 'table' }
  try {
    return { name: 'stock', ticker: decodeURIComponent(match[1]) }
  } catch {
    return { name: 'table' }
  }
}

export function stockPath(ticker: string): string {
  return `/valeur/${encodeURIComponent(ticker)}`
}

const listeners = new Set<() => void>()

function subscribe(listener: () => void) {
  listeners.add(listener)
  window.addEventListener('popstate', listener)
  return () => {
    listeners.delete(listener)
    window.removeEventListener('popstate', listener)
  }
}

/** Navigation interne : nouvelle entrée d'historique, sans rechargement. */
export function navigate(path: string) {
  if (path === window.location.pathname) return
  window.history.pushState(null, '', path)
  listeners.forEach((l) => l())
}

export function useRoute(): Route {
  const pathname = useSyncExternalStore(subscribe, () => window.location.pathname)
  return parseRoute(pathname)
}
