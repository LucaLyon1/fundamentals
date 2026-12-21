import { PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { useState } from 'react'
import { APP_NAME } from '../config'
import { TAB_GROUPS, TABS, type TabRoute } from '../router'
import { Link } from './Link'

const STORAGE_KEY = 'sidebar'
const WIDE = '(min-width: 1100px)'

/** Choix enregistré, sinon repliée sous 1 100 px (lu une fois : la barre ne bouge pas seule au redimensionnement). */
function initialCollapsed(): boolean {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved) return saved === 'collapsed'
  } catch { /* stockage indisponible : défaut selon la largeur */ }
  return window.matchMedia ? !window.matchMedia(WIDE).matches : false
}

/**
 * Barre latérale de navigation principale (spec app-shell) : les onglets en trois groupes, l'onglet affiché
 * annoncé comme page courante (`current` nul sur la page d'une valeur), repliable en rail d'icônes.
 */
export function Sidebar({ current, indexLabel }: { current: TabRoute['name'] | null; indexLabel: string | null }) {
  const [collapsed, setCollapsed] = useState(initialCollapsed)
  const toggle = () => {
    const next = !collapsed
    setCollapsed(next)
    try {
      localStorage.setItem(STORAGE_KEY, next ? 'collapsed' : 'expanded')
    } catch { /* stockage indisponible : le choix vaut pour la session */ }
  }
  const Toggle = collapsed ? PanelLeftOpen : PanelLeftClose
  const toggleLabel = collapsed ? 'Déplier la barre' : 'Replier la barre'

  return (
    <aside className={`sidebar${collapsed ? ' is-collapsed' : ''}`}>
      <span className="sidebar-name">{collapsed ? <span aria-hidden="true">{APP_NAME.charAt(0)}</span> : APP_NAME}</span>
      <nav aria-label="Navigation principale">
        {TAB_GROUPS.map((g) => (
          <div key={g.id} className="sidebar-group">
            <p className="sidebar-group-title" id={`sidebar-${g.id}`}>
              {g.id === 'index' && indexLabel ? `${g.label} · ${indexLabel}` : g.label}
            </p>
            <ul aria-labelledby={`sidebar-${g.id}`}>
              {TABS.filter((t) => t.group === g.id).map((t) => (
                <li key={t.route}>
                  <Link to={t.path} className="sidebar-link" aria-current={t.route === current ? 'page' : undefined}>
                    <t.icon size={18} aria-hidden="true" />
                    <span className="sidebar-label">{t.label}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <button type="button" className="sidebar-link sidebar-toggle" onClick={toggle}>
        <Toggle size={18} aria-hidden="true" />
        <span className="sidebar-label">{toggleLabel}</span>
      </button>
    </aside>
  )
}
