import { useState } from 'react'
import type { ListField, Market, MetricId } from '../api'
import { readBound, retarget, type CriterionDraft, type RangeDraft } from '../criteria'
import { formatCap, menuSummary } from '../format'
import {
  CHOICE_GROUPS, CONSENSUS_ORDER, LIST_FIELD_BY_ID, METRIC_BY_ID, SECTORS, isListField,
} from '../screenerCatalog'
import { CONSENSUS_LABELS } from './ConsensusCell'
import { FilterMenu } from './FilterMenu'

interface Props {
  draft: CriterionDraft
  /** Erreur de saisie de la ligne : le critère n'est pas envoyé. */
  error?: string
  markets: Market[] | null
  /** Ligne tout juste ajoutée : le choix de l'indicateur prend le focus. */
  autoFocus?: boolean
  onChange: (draft: CriterionDraft) => void
  onRemove: () => void
}

const UNIT_TEXT = { '%': '%', 'Md€': 'Md€', ratio: '', count: '' } as const

function criterionLabel(draft: CriterionDraft): string {
  return draft.kind === 'range' ? METRIC_BY_ID[draft.metric].label : LIST_FIELD_BY_ID[draft.field].label
}

/** Choix proposés par un critère de liste : identifiant envoyé à l'API, libellé affiché. */
function listOptions(field: ListField, markets: Market[] | null): { value: string; label: string }[] {
  switch (field) {
    case 'market': return (markets ?? []).map((m) => ({ value: m.id, label: m.label }))
    case 'index': return (markets ?? []).flatMap((m) => m.indices.map((i) => ({ value: i.id, label: i.label })))
    case 'sector': return SECTORS.map((s) => ({ value: s, label: s }))
    case 'consensus': return CONSENSUS_ORDER.map((c) => ({ value: c, label: CONSENSUS_LABELS[c] }))
  }
}

/** Capitalisation comprise, au format des cellules (« = 1,2 T€ »), sous le champ. */
function capReading(draft: RangeDraft, text: string): string | null {
  if (METRIC_BY_ID[draft.metric].unit !== 'Md€') return null
  const value = readBound(draft.metric, text)
  const cap = value == null ? null : formatCap(value, 'EUR')
  return cap && `= ${cap.number} ${cap.unit}`
}

function BoundInput({ draft, which, onChange }: { draft: RangeDraft; which: 'min' | 'max'; onChange: (text: string) => void }) {
  const reading = capReading(draft, draft[which])
  const label = `${which === 'min' ? 'Minimum' : 'Maximum'} de ${METRIC_BY_ID[draft.metric].label}`
  return (
    <span className="bound">
      <input
        type="text"
        inputMode="decimal"
        className="bound-input"
        aria-label={label}
        placeholder={which}
        value={draft[which]}
        onChange={(e) => onChange(e.target.value)}
        spellCheck={false}
        autoComplete="off"
      />
      {reading && <span className="bound-reading micro num">{reading}</span>}
    </span>
  )
}

/** Une ligne du constructeur : indicateur ou champ de liste, bornes ou choix, bouton de retrait. */
export function CriterionRow({ draft, error, markets, autoFocus, onChange, onRemove }: Props) {
  const [open, setOpen] = useState(false)
  const label = criterionLabel(draft)
  const target = draft.kind === 'range' ? draft.metric : draft.field

  return (
    <div className="criterion" role="group" aria-label={`Critère : ${label}`}>
      <div className="criterion-line">
        <select
          className="criterion-select"
          aria-label="Indicateur"
          value={target}
          autoFocus={autoFocus}
          onChange={(e) => {
            const value = e.target.value as MetricId | ListField
            onChange(retarget(draft, value, isListField(value)))
          }}
        >
          {CHOICE_GROUPS.map((g) => (
            <optgroup key={g.label} label={g.label}>
              {g.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </optgroup>
          ))}
        </select>

        {draft.kind === 'range' ? (
          <span className="criterion-bounds">
            <BoundInput draft={draft} which="min" onChange={(min) => onChange({ ...draft, min })} />
            <span className="criterion-sep" aria-hidden="true">à</span>
            <BoundInput draft={draft} which="max" onChange={(max) => onChange({ ...draft, max })} />
            {UNIT_TEXT[METRIC_BY_ID[draft.metric].unit] && (
              <span className="criterion-unit micro">{UNIT_TEXT[METRIC_BY_ID[draft.metric].unit]}</span>
            )}
          </span>
        ) : (
          <ListChoices draft={draft} markets={markets} open={open} onOpenChange={setOpen} onChange={onChange} />
        )}

        <button type="button" className="criterion-remove" aria-label={`Retirer le critère ${label}`} onClick={onRemove}>×</button>
      </div>
      {error && <p className="criterion-error micro" role="alert">{error}</p>}
    </div>
  )
}

interface ListChoicesProps {
  draft: Extract<CriterionDraft, { kind: 'list' }>
  markets: Market[] | null
  open: boolean
  onOpenChange: (open: boolean) => void
  onChange: (draft: CriterionDraft) => void
}

function ListChoices({ draft, markets, open, onOpenChange, onChange }: ListChoicesProps) {
  const options = listOptions(draft.field, markets)
  const name = LIST_FIELD_BY_ID[draft.field].label
  const chosen = options.filter((o) => draft.values.includes(o.value)).map((o) => o.label)
  const toggle = (value: string) => onChange({
    ...draft,
    values: draft.values.includes(value) ? draft.values.filter((v) => v !== value) : [...draft.values, value],
  })

  return (
    <FilterMenu label={name} summary={menuSummary(draft.values.length ? name : `${name} : choisir`, chosen)}
      active={draft.values.length > 0} open={open} onOpenChange={onOpenChange}>
      <div className="filter-options">
        {options.map((o) => (
          <label key={o.value} className="filter-option">
            <input type="checkbox" checked={draft.values.includes(o.value)} onChange={() => toggle(o.value)} />
            <span className="filter-option-label">{o.label}</span>
          </label>
        ))}
      </div>
    </FilterMenu>
  )
}
