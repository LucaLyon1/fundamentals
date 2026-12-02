import { useEffect, useState } from 'react'
import { hasActiveFilter, NO_FILTERS, type Filters, type RecommendationLabel, type Sector } from '../api'
import { CONSENSUS_LABELS } from './ConsensusCell'
import { menuSummary } from '../format'
import { FilterMenu } from './FilterMenu'

/** Délai entre la dernière frappe et l'envoi de la recherche. */
export const SEARCH_DEBOUNCE_MS = 300

const LABELS = Object.keys(CONSENSUS_LABELS) as RecommendationLabel[]

type MenuId = 'sector' | 'consensus' | 'upside'

interface Props {
  filters: Filters
  /** Mise à jour fonctionnelle : la recherche différée ne doit pas écraser un clic survenu entre-temps. */
  onChange: (update: (f: Filters) => Filters) => void
  sectors: Sector[]
  matchCount: number
  total: number
}

const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item])

/** Barre de recherche et de filtres : champ de recherche et menus déroulants (spec index-filters). */
export function FilterBar({ filters, onChange, sectors, matchCount, total }: Props) {
  // Saisie brute, remontée après SEARCH_DEBOUNCE_MS sans frappe ; resynchronisée si `filters.q` change ailleurs.
  const [text, setText] = useState(filters.q)
  const [syncedQ, setSyncedQ] = useState(filters.q)
  if (filters.q !== syncedQ) {
    setSyncedQ(filters.q)
    setText(filters.q)
  }

  useEffect(() => {
    if (text === filters.q) return
    const timer = setTimeout(() => onChange((f) => ({ ...f, q: text })), SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(timer)
  }, [text, filters.q, onChange])

  // Un seul menu ouvert à la fois.
  const [openMenu, setOpenMenu] = useState<MenuId | null>(null)
  const menuProps = (id: MenuId) => ({
    open: openMenu === id,
    onOpenChange: (open: boolean) => setOpenMenu((current) => (open ? id : current === id ? null : current)),
  })

  const clearSearch = () => {
    setText('')
    onChange((f) => ({ ...f, q: '' }))
  }
  const clearAll = () => {
    setText('')
    onChange(() => NO_FILTERS)
  }

  // Un secteur coché absent de l'indice reste proposé, avec un décompte de 0.
  const known = new Set(sectors.map((s) => s.name))
  const sectorOptions = [
    ...sectors,
    ...filters.sectors.filter((name) => !known.has(name)).sort().map((name) => ({ name, count: 0 })),
  ]
  const active = hasActiveFilter(filters) || text.trim() !== ''

  return (
    <section className="filters" aria-label="Recherche et filtres">
      <input
        type="search"
        className="filter-search"
        aria-label="Rechercher une société ou un ticker"
        placeholder="Rechercher une société ou un ticker"
        value={text}
        maxLength={100}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            e.preventDefault()
            clearSearch()
          }
        }}
      />

      <FilterMenu
        label="Secteur"
        summary={menuSummary('Secteur', filters.sectors)}
        active={filters.sectors.length > 0}
        {...menuProps('sector')}
      >
        <div className="filter-options">
          {sectorOptions.map(({ name, count }) => (
            <label key={name} className="filter-option">
              <input
                type="checkbox"
                checked={filters.sectors.includes(name)}
                onChange={() => onChange((f) => ({ ...f, sectors: toggle(f.sectors, name) }))}
              />
              <span className="filter-option-label">{name}</span>{' '}
              <span className="filter-count num">{count}</span>
            </label>
          ))}
          {sectorOptions.length === 0 && <p className="filter-empty micro">Secteurs en cours de chargement</p>}
        </div>
      </FilterMenu>

      <FilterMenu
        label="Consensus"
        summary={menuSummary('Consensus', filters.consensus.map((c) => CONSENSUS_LABELS[c]))}
        active={filters.consensus.length > 0}
        {...menuProps('consensus')}
      >
        <div className="filter-options">
          {LABELS.map((label) => (
            <label key={label} className="filter-option">
              <input
                type="checkbox"
                checked={filters.consensus.includes(label)}
                onChange={() => onChange((f) => ({ ...f, consensus: toggle(f.consensus, label) }))}
              />
              <span className={`cons-pill cons-${label}`}>{CONSENSUS_LABELS[label]}</span>
            </label>
          ))}
        </div>
      </FilterMenu>

      <FilterMenu
        label="Potentiel"
        summary={menuSummary('Potentiel', filters.positiveUpside ? ['positif'] : [])}
        active={filters.positiveUpside}
        {...menuProps('upside')}
      >
        <div className="filter-options">
          {([['Tous', false], ['Positif', true]] as const).map(([choice, value]) => (
            <label key={choice} className="filter-option">
              <input
                type="radio"
                name="filter-upside"
                checked={filters.positiveUpside === value}
                onChange={() => onChange((f) => ({ ...f, positiveUpside: value }))}
              />
              <span className="filter-option-label">{choice}</span>
            </label>
          ))}
          <p className="filter-hint micro">Positif : objectif moyen des analystes au-dessus de la clôture.</p>
        </div>
      </FilterMenu>

      <div className="filter-status">
        <span className="micro num" aria-live="polite">
          {matchCount} valeur{matchCount > 1 ? 's' : ''} sur {total}
        </span>
        {active && <button type="button" className="filter-clear" onClick={clearAll}>Effacer les filtres</button>}
      </div>
    </section>
  )
}
