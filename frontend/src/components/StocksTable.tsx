import type { Stock } from '../api'
import { COLUMNS, type ColumnId, type CurrencyContext, type Family, type SortState } from '../columns'
import { ABSENT } from '../format'
import { HELP } from '../help'
import { HeaderCell } from './HeaderCell'
import { PickCell, PickHeader, type Selection } from './Selection'

interface Props {
  stocks: Stock[] // déjà triées
  refreshing: boolean
  currency: CurrencyContext
  sort: SortState
  onSort: (column: ColumnId) => void
  /** Aucune valeur ne passe les filtres : une ligne d'état vide remplace les lignes (spec index-filters). */
  noMatch?: boolean
  onClearFilters?: () => void
  /** Cases à cocher pour structurer (spec screener-table) ; absente, pas de colonne de sélection. */
  selection?: Selection
}

interface FamilyCell {
  family: Family
  span: number
  label: boolean // false : suite d'une famille découpée (pas de libellé)
}

/**
 * Surtitres. La première cellule est figée avec la colonne Société : on la limite à cette colonne,
 * et le reste de la famille Identité devient une cellule de continuation non figée.
 */
function families(): FamilyCell[] {
  const out: FamilyCell[] = []
  for (const c of COLUMNS) {
    const last = out[out.length - 1]
    if (last?.family === c.family && out.length > 1) last.span += 1
    else if (last?.family === c.family) out.push({ family: c.family, span: 1, label: false })
    else out.push({ family: c.family, span: 1, label: true })
  }
  return out
}

const FAMILIES = families()

export function StocksTable({ stocks, refreshing, currency, sort, onSort, noMatch, onClearFilters, selection }: Props) {
  return (
    <div className="table-wrap">
      <table className={`stocks${selection ? ' selectable' : ''}`}>
        <thead>
          <tr className="families">
            {selection && <PickHeader families />}
            {FAMILIES.map(({ family, span, label }, i) => (
              <th
                key={`${family}-${i}`}
                colSpan={span}
                scope={label ? 'colgroup' : undefined}
                className={i === 0 ? 'sticky' : undefined}
                aria-hidden={label ? undefined : true}
              >
                <span>{label ? family : ' '}</span>
              </th>
            ))}
          </tr>
          <tr>
            {selection && <PickHeader />}
            {COLUMNS.map((c, i) => (
              <HeaderCell
                key={c.id}
                className={`col-${c.id}`}
                help={HELP[c.id]}
                align={c.align}
                label={c.header}
                unit={c.unit?.(currency)}
                sorted={sort.column === c.id ? sort.direction : null}
                onSort={() => onSort(c.id)}
                sticky={i === 0}
              />
            ))}
          </tr>
        </thead>
        <tbody>
          {noMatch && (
            <tr className="empty-row">
              <td colSpan={COLUMNS.length + (selection ? 1 : 0)}>
                <div className="empty-state">
                  <span>Aucune valeur ne correspond à ces filtres</span>
                  {onClearFilters && (
                    <button type="button" className="filter-clear" onClick={onClearFilters}>Effacer les filtres</button>
                  )}
                </div>
              </td>
            </tr>
          )}
          {stocks.map((s) => (
            <tr key={s.ticker}>
              {selection && <PickCell selection={selection} pick={{ ticker: s.ticker, name: s.name, exchange: null }} />}
              {COLUMNS.map((c, i) => {
                const content = c.render(s, currency)
                const pending = content == null && refreshing && s.dataStatus === 'unavailable'
                const tone = content != null ? c.tone?.(s) : null
                const className = [`col-${c.id}`, c.align === 'right' ? 'num' : '', i === 0 ? 'sticky' : '', tone ? `tone-${tone}` : '']
                  .filter(Boolean).join(' ')
                return (
                  <td key={c.id} className={className || undefined}>
                    {content != null
                      ? content
                      : pending
                        ? <span className="skeleton" aria-label="Chargement" />
                        : <span className="absent">{ABSENT}</span>}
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
