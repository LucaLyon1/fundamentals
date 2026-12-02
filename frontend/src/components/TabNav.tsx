import { TABS, type TabRoute } from '../router'
import { Link } from './Link'

/** Onglets de l'écran d'un indice : des liens de navigation, l'onglet courant annoncé comme page courante. */
export function TabNav({ current }: { current: TabRoute['name'] }) {
  return (
    <nav className="tabs" aria-label="Vues de l’indice">
      {TABS.map((t) => (
        <Link key={t.route} to={t.path} className="tab" aria-current={t.route === current ? 'page' : undefined}>
          {t.label}
        </Link>
      ))}
    </nav>
  )
}
