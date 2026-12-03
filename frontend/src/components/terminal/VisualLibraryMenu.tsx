import { useState } from 'react'
import { deleteVisualTemplate, fetchVisualTemplates } from '../../api'
import { AGENT_LABELS, VISUAL_KIND_LABELS } from '../../terminalLabels'
import type { SpecialistName, VisualTemplate } from '../../terminalTypes'
import { FilterMenu } from '../FilterMenu'

const SPECIALISTS: SpecialistName[] = ['financial_analyst', 'market_strategist', 'technical_analyst']

/**
 * Menu « Bibliothèque » (spec agent-visuals, « Panneau de la bibliothèque ») : les modèles intégrés et gardés de chaque
 * spécialiste, relus à chaque ouverture ; « Retirer » sur les modèles gardés.
 */
export function VisualLibraryMenu() {
  const [open, setOpen] = useState(false)
  const [templates, setTemplates] = useState<VisualTemplate[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    try {
      setTemplates(await fetchVisualTemplates())
      setError(null)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const toggle = (next: boolean) => {
    setOpen(next)
    if (next) void load()
  }

  const remove = async (id: string) => {
    try {
      await deleteVisualTemplate(id)
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <FilterMenu label="Bibliothèque des visuels" summary="Bibliothèque" active={false} open={open} onOpenChange={toggle}>
      <div className="screens-panel">
        {templates === null ? (
          <p className="filter-empty">{error ? 'Bibliothèque indisponible' : 'Chargement…'}</p>
        ) : SPECIALISTS.map((agent) => {
          const own = templates.filter((t) => t.agent === agent)
          return (
            <section key={agent} aria-label={AGENT_LABELS[agent]}>
              <p className="screens-section">{AGENT_LABELS[agent]}</p>
              <ul className="screens-list">
                {own.map((t) => (
                  <li key={t.id} className="screen-row">
                    <span className="screen-open term-library-item">
                      <span className="screen-name">{t.title}</span>
                      <span className="micro screen-description">
                        {VISUAL_KIND_LABELS[t.spec.kind]}{t.status === 'kept' ? ' · Gardé' : ''} · {t.purpose}
                      </span>
                    </span>
                    {t.status === 'kept' && (
                      <button type="button" className="filter-clear" aria-label={`Retirer « ${t.title} »`}
                        onClick={() => void remove(t.id)}>Retirer</button>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )
        })}
        {error && templates !== null && <p className="screen-error micro" role="alert">{error}</p>}
      </div>
    </FilterMenu>
  )
}
