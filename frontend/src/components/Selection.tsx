import { useCallback, useState } from 'react'
import { MAX_UNDERLYINGS, type UnderlyingPick } from '../product'

/** Valeurs cochées pour structurer (spec screener-table, « Sélection des valeurs à structurer »), dans l'ordre coché. */
export interface Selection {
  picks: UnderlyingPick[]
  toggle: (pick: UnderlyingPick) => void
  clear: () => void
}

export function useSelection(): Selection {
  const [picks, setPicks] = useState<UnderlyingPick[]>([])
  const toggle = useCallback((pick: UnderlyingPick) => setPicks((current) =>
    current.some((p) => p.ticker === pick.ticker) ? current.filter((p) => p.ticker !== pick.ticker)
      : current.length >= MAX_UNDERLYINGS ? current : [...current, pick]), [])
  const clear = useCallback(() => setPicks([]), [])
  return { picks, toggle, clear }
}

export const isPicked = (selection: Selection, ticker: string) => selection.picks.some((p) => p.ticker === ticker)

/** Case à cocher d'une ligne ; inactive quand dix valeurs sont déjà cochées. */
export function PickCell({ selection, pick }: { selection: Selection; pick: UnderlyingPick }) {
  const checked = isPicked(selection, pick.ticker)
  const full = !checked && selection.picks.length >= MAX_UNDERLYINGS
  return (
    <td className="pick">
      {/* L'infobulle est sur le libellé : un champ inactif ne réagit pas au survol. */}
      <label title={full ? 'Dix sous-jacents au plus' : undefined}>
        <input type="checkbox" checked={checked} disabled={full} aria-label={`Sélectionner ${pick.name}`}
          onChange={() => selection.toggle(pick)} />
      </label>
    </td>
  )
}

export function PickHeader({ families }: { families?: boolean }) {
  return families
    ? <th className="pick" aria-hidden="true" />
    : <th className="pick" scope="col"><span className="visually-hidden">Sélection</span></th>
}

/** Barre de sélection (spec screener-table, « Barre de sélection ») : nombre de valeurs, « Structurer », « Effacer ». */
export function SelectionBar({ selection, onStructure }: { selection: Selection; onStructure: (picks: UnderlyingPick[]) => void }) {
  const n = selection.picks.length
  if (n === 0) return null
  return (
    <div className="selection-bar" role="region" aria-label="Sélection à structurer">
      <span>
        <strong className="num">{n}</strong> valeur{n > 1 ? 's' : ''} sélectionnée{n > 1 ? 's' : ''}
        <span className="micro"> · {selection.picks.map((p) => p.ticker).join(' · ')}</span>
      </span>
      <button type="button" className="filter-trigger is-on" onClick={() => onStructure(selection.picks)}>Structurer</button>
      <button type="button" className="filter-clear" onClick={selection.clear}>Effacer la sélection</button>
    </div>
  )
}
