import { TABS, type TabRoute } from '../router'

/** En-tête d'écran (spec app-shell) : le nom de l'onglet, celui de l'indice pour un onglet d'indice, et sa phrase. */
export function ScreenHeader({ route, index = null }: { route: TabRoute['name']; index?: string | null }) {
  const tab = TABS.find((t) => t.route === route)!
  return (
    <header className="screen-header">
      <h1 className="screen-title">{index ? `${tab.label} · ${index}` : tab.label}</h1>
      <p className="screen-description">{tab.description}</p>
    </header>
  )
}
