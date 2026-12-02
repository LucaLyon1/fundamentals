import { useState, type FormEvent } from 'react'
import { formatDateTime } from '../../format'
import type { TerminalViewSummary } from '../../terminalTypes'
import type { ActiveView } from '../../useTerminal'
import { FilterMenu } from '../FilterMenu'

export const MAX_TITLE = 80
const TITLE_ERROR = `Titre requis, ${MAX_TITLE} caractères au plus`

function titleError(title: string): string | null {
  const t = title.trim()
  return t.length === 0 || t.length > MAX_TITLE ? TITLE_ERROR : null
}

interface Props {
  views: TerminalViewSummary[] | null
  error: string | null
  current: ActiveView | null
  /** Le canvas a un contenu à sauvegarder. */
  canSave: boolean
  onRefresh: () => void
  onOpen: (id: string) => void
  onSave: (title: string) => void
  onUpdate: () => void
  onRename: (id: string, title: string) => void
  onDelete: (id: string) => void
}

/** Menu « Vues » (spec ai-terminal, « Vues sauvegardées en SQLite ») : ouvrir, sauvegarder, renommer, supprimer. */
export function SavedViewsMenu({ views, error, current, canSave, onRefresh, onOpen, onSave, onUpdate, onRename, onDelete }: Props) {
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState<{ title: string; error: string | null } | null>(null)
  const [renaming, setRenaming] = useState<{ id: string; title: string; error: string | null } | null>(null)
  const [deleting, setDeleting] = useState<string | null>(null)

  const toggle = (next: boolean) => {
    setOpen(next)
    if (next) onRefresh()
    else {
      setForm(null)
      setRenaming(null)
      setDeleting(null)
    }
  }

  const submitSave = (e: FormEvent) => {
    e.preventDefault()
    if (!form) return
    const error = titleError(form.title)
    if (error) return setForm({ ...form, error })
    onSave(form.title.trim())
    toggle(false)
  }

  const submitRename = (e: FormEvent) => {
    e.preventDefault()
    if (!renaming) return
    const error = titleError(renaming.title)
    if (error) return setRenaming({ ...renaming, error })
    onRename(renaming.id, renaming.title.trim())
    setRenaming(null)
  }

  return (
    <FilterMenu label="Vues sauvegardées" summary="Vues" active={current !== null} open={open} onOpenChange={toggle}>
      <div className="screens-panel">
        <p className="screens-section">Vues sauvegardées</p>
        {views === null ? (
          <p className="filter-empty">{error ? 'Vues indisponibles' : 'Chargement…'}</p>
        ) : views.length === 0 ? (
          <p className="filter-empty">Aucune vue sauvegardée</p>
        ) : (
          <ul className="screens-list">
            {views.map((v) => (
              <li key={v.id} className="screen-row">
                {renaming?.id === v.id ? (
                  <form className="screen-form" onSubmit={submitRename}>
                    <input className="screen-input" aria-label={`Nouveau titre de « ${v.title} »`} value={renaming.title} autoFocus
                      onChange={(e) => setRenaming({ ...renaming, title: e.target.value, error: null })} />
                    <button type="submit" className="filter-trigger">Renommer</button>
                    <button type="button" className="filter-clear" onClick={() => setRenaming(null)}>Annuler</button>
                    {renaming.error && <p className="screen-error micro" role="alert">{renaming.error}</p>}
                  </form>
                ) : deleting === v.id ? (
                  <div className="screen-confirm" role="group" aria-label="Confirmation">
                    <span>Supprimer « {v.title} » ?</span>
                    <button type="button" className="filter-trigger" onClick={() => { onDelete(v.id); setDeleting(null) }}>Confirmer</button>
                    <button type="button" className="filter-clear" onClick={() => setDeleting(null)}>Annuler</button>
                  </div>
                ) : (
                  <>
                    <button type="button" className="screen-open" onClick={() => { onOpen(v.id); toggle(false) }}>
                      <span className="screen-name">{v.title}</span>
                      <span className="micro screen-description">Modifiée le {formatDateTime(v.updatedAt)}</span>
                    </button>
                    <button type="button" className="screen-action" aria-label={`Renommer « ${v.title} »`}
                      onClick={() => setRenaming({ id: v.id, title: v.title, error: null })}>✎</button>
                    <button type="button" className="screen-action" aria-label={`Supprimer « ${v.title} »`}
                      onClick={() => setDeleting(v.id)}>×</button>
                  </>
                )}
              </li>
            ))}
          </ul>
        )}

        <div className="screens-footer">
          {current && canSave && (
            <button type="button" className="screen-command" onClick={() => { onUpdate(); toggle(false) }}>
              Mettre à jour « {current.title} »
            </button>
          )}
          {form === null ? (
            <button type="button" className="screen-command" disabled={!canSave}
              onClick={() => setForm({ title: '', error: null })}>
              Sauvegarder le canvas
            </button>
          ) : (
            <form className="screen-form" onSubmit={submitSave}>
              <input className="screen-input" aria-label="Titre de la vue" placeholder="Titre de la vue" value={form.title} autoFocus
                onChange={(e) => setForm({ ...form, title: e.target.value, error: null })} />
              <button type="submit" className="filter-trigger">Sauvegarder</button>
              {form.error && <p className="screen-error micro" role="alert">{form.error}</p>}
            </form>
          )}
          {error && <p className="screen-error micro" role="alert">{error}</p>}
        </div>
      </div>
    </FilterMenu>
  )
}
