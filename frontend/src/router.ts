import {
  CalendarDays, ChartPie, Gauge, Layers, LayoutDashboard, ListFilter, Newspaper, type LucideIcon,
} from 'lucide-react'
import { useSyncExternalStore } from 'react'

/**
 * Écrans : les onglets d'un indice, Dashboard (`/`), Secteurs (`/secteurs`) et Calendrier corporate
 * (`/calendrier`), l'onglet Screener (`/screener`), sur tous les marchés, les onglets Macro (`/macro`) et News
 * (`/news`), l'onglet Structuration (`/structuration` et ses sous-onglets) et la page d'une valeur (`/valeur/{ticker}`).
 * Tout autre chemin mène au Dashboard, `/terminal` compris : le Terminal est en pause (spec ai-terminal).
 */
export type Route =
  | { name: 'table' } | { name: 'screener' } | { name: 'sectors' } | { name: 'calendar' } | { name: 'macro' }
  | { name: 'news' } | { name: 'structuring'; sub: StructuringTab } | { name: 'stock'; ticker: string }
export type TabRoute = Exclude<Route, { name: 'stock' }>
export type IndexTabRoute = Exclude<
  TabRoute, { name: 'screener' } | { name: 'macro' } | { name: 'news' } | { name: 'structuring' }>

/** Sous-onglets de Structuration (specs product-builder, product-diagnosis, product-monte-carlo, product-backtest), dans l'ordre. */
export const STRUCTURING_TABS = [
  { id: 'product', path: '/structuration', label: 'Produit' },
  { id: 'optimisation', path: '/structuration/optimisation', label: 'Optimisation' },
  { id: 'diagnosis', path: '/structuration/diagnostic', label: 'Diagnostic' },
  { id: 'monte-carlo', path: '/structuration/monte-carlo', label: 'Monte Carlo' },
  { id: 'backtest', path: '/structuration/backtest', label: 'Backtest' },
  { id: 'comparison', path: '/structuration/comparaison', label: 'Comparaison' },
] as const
export type StructuringTab = (typeof STRUCTURING_TABS)[number]['id']

/** Groupes de la barre latérale (spec app-shell), dans l'ordre ; le titre du groupe de l'indice nomme l'indice. */
export const TAB_GROUPS = [
  { id: 'index', label: 'Indice' },
  { id: 'markets', label: 'Tous marchés' },
  { id: 'products', label: 'Produits' },
] as const
export type TabGroup = (typeof TAB_GROUPS)[number]['id']

/** Onglets, dans l'ordre de la barre latérale (specs index-tabs, app-shell), avec la phrase de leur en-tête d'écran. */
export const TABS: {
  route: TabRoute['name']; path: string; label: string; group: TabGroup; icon: LucideIcon; description: string
}[] = [
  { route: 'table', path: '/', label: 'Dashboard', group: 'index', icon: LayoutDashboard,
    description: 'Les valeurs de l’indice : leurs fondamentaux, l’avis des analystes et leur risque.' },
  { route: 'sectors', path: '/secteurs', label: 'Secteurs', group: 'index', icon: ChartPie,
    description: 'L’indice secteur par secteur.' },
  { route: 'calendar', path: '/calendrier', label: 'Calendrier corporate', group: 'index', icon: CalendarDays,
    description: 'Les publications de résultats et les détachements de dividende à venir.' },
  { route: 'screener', path: '/screener', label: 'Screener', group: 'markets', icon: ListFilter,
    description: 'Cherchez des sous-jacents parmi les valeurs des trois marchés.' },
  { route: 'macro', path: '/macro', label: 'Macro', group: 'markets', icon: Gauge,
    description: 'Valorisation, cycle et stress du marché.' },
  { route: 'news', path: '/news', label: 'News', group: 'markets', icon: Newspaper,
    description: 'L’actualité financière, classée par importance.' },
  { route: 'structuring', path: '/structuration', label: 'Structuration', group: 'products', icon: Layers,
    description: 'Composez un produit, diagnostiquez-le, simulez-le, puis générez le rapport client.' },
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
const STRUCTURING_PATH = /^\/structuration(?:\/([^/]*))?\/?$/

export function parseRoute(pathname: string): Route {
  if (SECTORS_PATH.test(pathname)) return { name: 'sectors' }
  if (CALENDAR_PATH.test(pathname)) return { name: 'calendar' }
  if (SCREENER_PATH.test(pathname)) return { name: 'screener' }
  if (MACRO_PATH.test(pathname)) return { name: 'macro' }
  if (NEWS_PATH.test(pathname)) return { name: 'news' }
  const structuring = STRUCTURING_PATH.exec(pathname)
  if (structuring) {
    // Sous-onglet inconnu : Produit.
    const sub = STRUCTURING_TABS.find((t) => t.path === `/structuration/${structuring[1]}`)?.id ?? 'product'
    return { name: 'structuring', sub }
  }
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
