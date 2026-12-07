import { useState } from 'react'
import type { Archetype } from '../../terminalTypes'
import { FilterMenu } from '../FilterMenu'
import { MAX_STRUCTURED, MECHANISMS, structuringPrompt, useTerminalActions } from './structuring'

function hint(count: number): string {
  if (count === 0) return `Cochez de 1 à ${MAX_STRUCTURED} valeurs du tableau`
  if (count === 1) return '1 valeur cochée · produit sur la valeur seule'
  return `${count} valeurs cochées · worst-of, équipondéré pour la note`
}

/** Menu « Structurer » d'un tableau de valeurs : un mécanisme choisi envoie la demande sur les valeurs cochées. */
export function StructureMenu({ tickers, onSent }: { tickers: string[]; onSent: () => void }) {
  const actions = useTerminalActions()
  const [open, setOpen] = useState(false)
  if (actions === null) return null
  const count = tickers.length
  const choose = (archetype: Archetype) => {
    actions.submit(structuringPrompt(archetype, tickers))
    setOpen(false)
    onSent()
  }
  return (
    <FilterMenu label="Structurer les valeurs cochées" summary={count > 0 ? `Structurer (${count})` : 'Structurer'}
      active={count > 0} open={open} onOpenChange={setOpen}>
      <div className="term-structure-panel">
        <p className="micro term-structure-hint">{actions.running && count > 0 ? 'Tour en cours…' : hint(count)}</p>
        <ul className="term-structure-list">
          {MECHANISMS.map((m) => (
            <li key={m.id}>
              <button type="button" className="term-structure-option" disabled={count === 0 || actions.running}
                onClick={() => choose(m.id)}>{m.label}</button>
            </li>
          ))}
        </ul>
      </div>
    </FilterMenu>
  )
}
