import { useState, type FormEvent } from 'react'
import { LIMIT_ERROR, MAX_NAME, MAX_SCREENS, NAME_ERROR, PRESETS, TAKEN_ERROR, type Preset, type SavedScreen } from '../screens'
import { FilterMenu } from './FilterMenu'

interface Props {
  saved: SavedScreen[]
  /** Screen ouvert (prédéfini ou enregistré), et s'il a été modifié depuis. */
  current: { id: string; name: string } | null
  modified: boolean
  /** Le dernier enregistrement a échoué : stockage du navigateur indisponible. */
  storageError: boolean
  onOpen: (screen: Preset | SavedScreen) => void
  /** Nouveau screen, ou remplacement du screen `replaceId` qui porte déjà ce nom. */
  onSave: (name: string, replaceId?: string) => void
  onUpdate: () => void
  onRename: (id: string, name: string) => void
  onDelete: (id: string) => void
}


function nameError(name: string): string | null {
  const trimmed = name.trim()
  return trimmed.length === 0 || trimmed.length > MAX_NAME ? NAME_ERROR : null
}

type SaveForm = { name: string; error: string | null; replace: SavedScreen | null }

/** Menu « Screens » (spec screener-presets) : prédéfinis, screens enregistrés, enregistrement et gestion. */
export function ScreensMenu({ saved, current, modified, storageError, onOpen, onSave, onUpdate, onRename, onDelete }: Props) {
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState<SaveForm | null>(null)
  const [renaming, setRenaming] = useState<{ id: string; name: string; error: string | null } | null>(null)
  const [deleting, setDeleting] = useState<string | null>(null)

  const close = (next: boolean) => {
    setOpen(next)
    if (!next) {
      setForm(null)
      setRenaming(null)
      setDeleting(null)
    }
  }
  const choose = (screen: Preset | SavedScreen) => {
    onOpen(screen)
    close(false)
  }

  const submitSave = (e: FormEvent) => {
    e.preventDefault()
    if (!form) return
    const name = form.name.trim()
    const error = nameError(name)
    if (error) return setForm({ ...form, error })
    const existing = saved.find((s) => s.name === name)
    if (existing) return setForm({ ...form, error: null, replace: existing })
    if (saved.length >= MAX_SCREENS) return setForm({ ...form, error: LIMIT_ERROR })
    onSave(name)
    close(false)
  }

  const submitRename = (e: FormEvent) => {
    e.preventDefault()
    if (!renaming) return
    const name = renaming.name.trim()
    const error = nameError(name) ?? (saved.some((s) => s.name === name && s.id !== renaming.id) ? TAKEN_ERROR : null)
    if (error) return setRenaming({ ...renaming, error })
    onRename(renaming.id, name)
    setRenaming(null)
  }

  const currentSaved = current && saved.some((s) => s.id === current.id) ? current : null

  return (
    <FilterMenu label="Screens" summary="Screens" active={false} open={open} onOpenChange={close}>
      <div className="screens-panel">
        <p className="screens-section">Prédéfinis</p>
        <ul className="screens-list">
          {PRESETS.map((p) => (
            <li key={p.id}>
              <button type="button" className="screen-open" onClick={() => choose(p)}>
                <span className="screen-name">{p.name}</span>
                <span className="micro screen-description">{p.description}</span>
              </button>
            </li>
          ))}
        </ul>

        <p className="screens-section">Mes screens</p>
        {saved.length === 0 ? (
          <p className="filter-empty">Aucun screen enregistré</p>
        ) : (
          <ul className="screens-list">
            {saved.map((s) => (
              <li key={s.id} className="screen-row">
                {renaming?.id === s.id ? (
                  <form className="screen-form" onSubmit={submitRename}>
                    <input className="screen-input" aria-label={`Nouveau nom de « ${s.name} »`} value={renaming.name} autoFocus
                      onChange={(e) => setRenaming({ ...renaming, name: e.target.value, error: null })} />
                    <button type="submit" className="filter-trigger">Renommer</button>
                    <button type="button" className="filter-clear" onClick={() => setRenaming(null)}>Annuler</button>
                    {renaming.error && <p className="screen-error micro" role="alert">{renaming.error}</p>}
                  </form>
                ) : deleting === s.id ? (
                  <div className="screen-confirm" role="group" aria-label="Confirmation">
                    <span>Supprimer « {s.name} » ?</span>
                    <button type="button" className="filter-trigger" onClick={() => { onDelete(s.id); setDeleting(null) }}>Confirmer</button>
                    <button type="button" className="filter-clear" onClick={() => setDeleting(null)}>Annuler</button>
                  </div>
                ) : (
                  <>
                    <button type="button" className="screen-open" onClick={() => choose(s)}>
                      <span className="screen-name">{s.name}</span>
                    </button>
                    <button type="button" className="screen-action" aria-label={`Renommer « ${s.name} »`}
                      onClick={() => setRenaming({ id: s.id, name: s.name, error: null })}>✎</button>
                    <button type="button" className="screen-action" aria-label={`Supprimer « ${s.name} »`}
                      onClick={() => setDeleting(s.id)}>×</button>
                  </>
                )}
              </li>
            ))}
          </ul>
        )}

        <div className="screens-footer">
          {currentSaved && modified && (
            <button type="button" className="screen-command" onClick={() => { onUpdate(); close(false) }}>
              Mettre à jour « {currentSaved.name} »
            </button>
          )}
          {form === null ? (
            <button type="button" className="screen-command" onClick={() => setForm({ name: '', error: null, replace: null })}>
              Enregistrer le screen actuel
            </button>
          ) : form.replace ? (
            <div className="screen-confirm" role="group" aria-label="Confirmation">
              <span>Remplacer le screen « {form.replace.name} » ?</span>
              <button type="button" className="filter-trigger" onClick={() => { onSave(form.replace!.name, form.replace!.id); close(false) }}>Confirmer</button>
              <button type="button" className="filter-clear" onClick={() => setForm({ ...form, replace: null })}>Annuler</button>
            </div>
          ) : (
            <form className="screen-form" onSubmit={submitSave}>
              <input className="screen-input" aria-label="Nom du screen" placeholder="Nom du screen" value={form.name} autoFocus
                onChange={(e) => setForm({ ...form, name: e.target.value, error: null })} />
              <button type="submit" className="filter-trigger">Enregistrer</button>
              {form.error && <p className="screen-error micro" role="alert">{form.error}</p>}
            </form>
          )}
          {storageError && <p className="screen-error micro" role="alert">Enregistrement impossible dans ce navigateur</p>}
          <p className="micro screens-note">Enregistrés dans ce navigateur</p>
        </div>
      </div>
    </FilterMenu>
  )
}
