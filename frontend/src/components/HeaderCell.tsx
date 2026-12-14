import type { SortDirection } from '../columns'
import type { Help } from '../help'
import { useTooltip } from '../useTooltip'

interface Props {
  /** Infobulle : pourquoi l'indicateur compte, et nos choix. */
  help: Help
  align: 'left' | 'right'
  label: string
  unit?: string
  /** Absents : colonne non triable (calendrier) ; l'en-tête reste focalisable pour son infobulle. */
  sorted?: SortDirection | null
  onSort?: () => void
  sticky?: boolean
  className?: string
}

/**
 * En-tête de colonne : le libellé est un bouton qui trie au clic. L'infobulle s'ouvre au survol de
 * l'en-tête et au focus du bouton (sans trier), se ferme avec Échap. Positionnée en `fixed` et bornée
 * à la fenêtre pour ne pas être coupée par le défilement horizontal du tableau.
 */
export function HeaderCell({ help, align, label, unit, sorted, onSort, sticky, className }: Props) {
  const tip = useTooltip<HTMLTableCellElement>()
  const content = <>{label}{unit && <>{' '}<span className="unit">{unit}</span></>}</>

  return (
    <th
      ref={tip.anchorRef}
      scope="col"
      className={`${align === 'right' ? 'num' : ''}${sticky ? ' sticky' : ''}${sorted ? ' sorted' : ''}${className ? ` ${className}` : ''}`}
      aria-sort={onSort ? (sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : 'none') : undefined}
      onMouseEnter={tip.open}
      onMouseLeave={tip.close}
    >
      {onSort ? (
        <button
          type="button"
          className="sort-button"
          aria-describedby={tip.id}
          onClick={onSort}
          onFocus={tip.open}
          onBlur={tip.close}
          onKeyDown={tip.onKeyDown}
        >
          {content}
          {sorted && <span aria-hidden="true">{sorted === 'asc' ? ' ↑' : ' ↓'}</span>}
        </button>
      ) : (
        <span
          className="sort-button static"
          tabIndex={0}
          aria-describedby={tip.id}
          onFocus={tip.open}
          onBlur={tip.close}
          onKeyDown={tip.onKeyDown}
        >
          {content}
        </span>
      )}
      <span role="tooltip" id={tip.id} className="tooltip" hidden={!tip.style} style={tip.style ?? undefined}>
        <strong>Pourquoi c’est important</strong>
        <span>{help.why}</span>
        <strong>Nos choix</strong>
        <span>{help.choices}</span>
      </span>
    </th>
  )
}
