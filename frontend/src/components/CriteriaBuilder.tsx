import { useRef, useState } from 'react'
import type { Market, Match } from '../api'
import { MAX_CRITERIA, newDraft, type CriterionDraft } from '../criteria'
import { CriterionRow } from './CriterionRow'

interface Props {
  drafts: CriterionDraft[]
  match: Match
  /** Erreur de saisie par identifiant de ligne. */
  errors: Record<string, string>
  markets: Market[] | null
  onDraftsChange: (drafts: CriterionDraft[]) => void
  onMatchChange: (match: Match) => void
  onReset: () => void
}

const MATCHES: { value: Match; label: string }[] = [
  { value: 'all', label: 'Toutes les conditions' },
  { value: 'any', label: 'Au moins une' },
]

/** Constructeur de critères (spec stock-screener) : une ligne par critère, puis ajout, combinaison et remise à zéro. */
export function CriteriaBuilder({ drafts, match, errors, markets, onDraftsChange, onMatchChange, onReset }: Props) {
  const addRef = useRef<HTMLButtonElement>(null)
  // Ligne ajoutée au clic : son choix d'indicateur prend le focus (navigation au clavier).
  const [focusId, setFocusId] = useState<string | null>(null)

  const add = () => {
    const draft = newDraft()
    setFocusId(draft.id)
    onDraftsChange([...drafts, draft])
  }
  const remove = (id: string) => {
    onDraftsChange(drafts.filter((d) => d.id !== id))
    addRef.current?.focus()
  }

  return (
    <section className="panel criteria" aria-label="Critères">
      {drafts.length === 0 && <p className="criteria-empty">Aucun critère : toutes les valeurs de l’univers sont retenues.</p>}
      {drafts.map((d) => (
        <CriterionRow
          key={d.id}
          draft={d}
          error={errors[d.id]}
          markets={markets}
          autoFocus={d.id === focusId}
          onChange={(next) => onDraftsChange(drafts.map((x) => (x.id === d.id ? next : x)))}
          onRemove={() => remove(d.id)}
        />
      ))}
      <div className="criteria-actions">
        <button ref={addRef} type="button" className="filter-trigger" onClick={add} disabled={drafts.length >= MAX_CRITERIA}>
          + Ajouter un critère
        </button>
        <div className="horizon" role="group" aria-label="Combinaison des critères">
          {MATCHES.map((m) => (
            <button key={m.value} type="button" className={`filter-trigger${m.value === match ? ' is-on' : ''}`}
              aria-pressed={m.value === match} onClick={() => onMatchChange(m.value)}>
              {m.label}
            </button>
          ))}
        </div>
        {drafts.length > 0 && (
          <button type="button" className="filter-clear criteria-reset" onClick={onReset}>Réinitialiser</button>
        )}
      </div>
    </section>
  )
}
