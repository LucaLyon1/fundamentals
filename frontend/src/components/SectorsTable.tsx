import { useState, type ReactNode } from 'react'
import type { SectorStats } from '../api'
import { peTone, upsideTone, type Tone } from '../colorScale'
import type { SortDirection } from '../columns'
import { ABSENT, formatNumber, formatPercent } from '../format'
import { SECTOR_HELP, type SectorColumnId } from '../help'
import { CONSENSUS_LABELS, SCORE_DECIMALS } from './ConsensusCell'
import { DayChange } from './DayChange'
import { HeaderCell } from './HeaderCell'
import { Link } from './Link'

interface SectorColumn {
  id: SectorColumnId
  header: string
  align: 'left' | 'right'
  /** Valeur de tri ; `null` = absente, toujours en fin de tableau. */
  value: (s: SectorStats) => number | string | null
  render: (s: SectorStats) => ReactNode | null
  tone?: (s: SectorStats) => Tone | null
}

const SECTOR_COLUMNS: SectorColumn[] = [
  { id: 'name', header: 'Secteur', align: 'left', value: (s) => s.name, render: (s) => s.name },
  { id: 'count', header: 'Valeurs', align: 'right', value: (s) => s.count, render: (s) => String(s.count) },
  { id: 'weight', header: 'Poids', align: 'right', value: (s) => s.weight, render: (s) => formatPercent(s.weight) },
  {
    id: 'dayChangePct', header: 'Var. j', align: 'right', value: (s) => s.dayChangePct.value,
    render: (s) => (s.dayChangePct.value == null ? null : <DayChange pct={s.dayChangePct.value} />),
  },
  {
    id: 'pe', header: 'PER', align: 'right', value: (s) => s.summary.pe.value,
    render: (s) => formatNumber(s.summary.pe.value, 1), tone: (s) => peTone(s.summary.pe.value),
  },
  {
    id: 'dividendYield', header: 'DIV%', align: 'right', value: (s) => s.summary.dividendYield.value,
    render: (s) => formatPercent(s.summary.dividendYield.value),
  },
  {
    id: 'consensus', header: 'Consensus', align: 'left', value: (s) => s.summary.recommendationScore.value,
    render: (s) => {
      const label = s.summary.recommendationLabel
      const score = formatNumber(s.summary.recommendationScore.value, SCORE_DECIMALS)
      if (!label || score == null) return null
      return (
        <span className="consensus">
          <span className={`consensus-label cons-pill cons-${label}`}>{CONSENSUS_LABELS[label]}</span>
          <span className="num">{score}</span>
        </span>
      )
    },
  },
  {
    id: 'vol30', header: 'Vol. 30 j', align: 'right', value: (s) => s.summary.vol30.value,
    render: (s) => formatPercent(s.summary.vol30.value),
  },
  {
    id: 'upsidePct', header: 'Potentiel', align: 'right', value: (s) => s.summary.upsidePct.value,
    render: (s) => {
      const pct = formatPercent(s.summary.upsidePct.value, 1, true)
      return pct == null ? null : <span className="potential">{pct}</span>
    },
    tone: (s) => upsideTone(s.summary.upsidePct.value),
  },
]

interface SortState {
  column: SectorColumnId
  direction: SortDirection
}

const DEFAULT_SORT: SortState = { column: 'weight', direction: 'desc' }

const collator = new Intl.Collator('fr', { sensitivity: 'base' })

/** Tri local (11 lignes au plus), avec la règle du serveur : les valeurs absentes restent en fin de tableau. */
function sortSectors(sectors: SectorStats[], { column, direction }: SortState): SectorStats[] {
  const col = SECTOR_COLUMNS.find((c) => c.id === column)!
  const sign = direction === 'asc' ? 1 : -1
  const present = sectors.filter((s) => col.value(s) != null)
  present.sort((a, b) => {
    const va = col.value(a)!, vb = col.value(b)!
    return sign * (typeof va === 'string' ? collator.compare(va, vb as string) : (va as number) - (vb as number))
  })
  return [...present, ...sectors.filter((s) => col.value(s) == null)]
}

interface Props {
  sectors: SectorStats[]
  /** Un filtre est actif : l'état vide propose de les effacer. */
  filtered: boolean
  onClearFilters: () => void
  /** Ouvre le Dashboard filtré sur ce seul secteur. */
  onOpenSector: (name: string) => void
}

/** Onglet Secteurs : une ligne par secteur de l'indice (spec sector-overview). */
export function SectorsTable({ sectors, filtered, onClearFilters, onOpenSector }: Props) {
  const [sort, setSort] = useState<SortState>(DEFAULT_SORT)
  // Même colonne : on inverse le sens ; autre colonne : tri croissant, comme le Dashboard.
  const toggleSort = (column: SectorColumnId) =>
    setSort((s) => (s.column === column ? { column, direction: s.direction === 'asc' ? 'desc' : 'asc' } : { column, direction: 'asc' }))

  return (
    <div className="table-wrap standalone">
      <table className="stocks sectors-table">
        <thead>
          <tr>
            {SECTOR_COLUMNS.map((c) => (
              <HeaderCell
                key={c.id}
                help={SECTOR_HELP[c.id]}
                align={c.align}
                label={c.header}
                sorted={sort.column === c.id ? sort.direction : null}
                onSort={() => toggleSort(c.id)}
              />
            ))}
          </tr>
        </thead>
        <tbody>
          {sectors.length === 0 && (
            <tr className="empty-row">
              <td colSpan={SECTOR_COLUMNS.length}>
                <div className="empty-state">
                  {filtered ? (
                    <>
                      <span>Aucune valeur ne correspond à ces filtres</span>
                      <button type="button" className="filter-clear" onClick={onClearFilters}>Effacer les filtres</button>
                    </>
                  ) : (
                    <span role="status">Secteurs en cours de chargement</span>
                  )}
                </div>
              </td>
            </tr>
          )}
          {sortSectors(sectors, sort).map((s) => (
            <tr key={s.name}>
              {SECTOR_COLUMNS.map((c) => {
                const content = c.render(s)
                const tone = content != null ? c.tone?.(s) : null
                const className = [c.align === 'right' ? 'num' : '', tone ? `tone-${tone}` : ''].filter(Boolean).join(' ')
                return (
                  <td key={c.id} className={className || undefined}>
                    {c.id === 'name' ? (
                      <Link to="/" className="sector-link" onClick={() => onOpenSector(s.name)}>{s.name}</Link>
                    ) : content ?? <span className="absent">{ABSENT}</span>}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
