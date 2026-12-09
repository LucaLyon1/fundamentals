import type { CSSProperties } from 'react'
import { AGENT_LABELS } from '../../terminalLabels'
import type { TerminalCard } from '../../terminalTypes'
import { densityFor, layoutSpans, type CardSpan } from '../../terminalLayout'
import { groupCards, type CardGroups, type VisualBuild } from '../../useTerminal'
import { GenUIRenderer } from './GenUIRenderer'

interface Props {
  cards: TerminalCard[]
  /** Cartes du dernier tour ; `null` sans tour (vue rouverte). */
  currentIds: string[] | null
  pruning: string[]
  /** Squelettes Graphite à afficher en attendant les cartes du tour. */
  skeletons: number
  /** Visuels en construction : une carte de chargement chacun, en tête de « Données vérifiées ». */
  building?: VisualBuild[]
  onTogglePin: (id: string) => void
  onRemove: (id: string) => void
}

const SECTIONS: { key: keyof CardGroups; title: string }[] = [
  { key: 'stocks', title: 'Valeurs' },
  { key: 'product', title: 'Produit' },
  { key: 'opinion', title: 'Synthèse IA' },
  { key: 'facts', title: 'Données vérifiées' },
  { key: 'pinned', title: 'Épinglées' },
  { key: 'earlier', title: 'Tours précédents' },
]

/** Carte de chargement d'un visuel construit à la volée (sa nature n'est connue qu'à son arrivée). */
function BuildingCard({ build, span }: { build: VisualBuild; span: CardSpan }) {
  const agent = AGENT_LABELS[build.agent]
  return (
    <div className="term-card density-standard has-span term-card-building" role="status"
      aria-label={`Construction du visuel du ${agent}`}
      style={{ '--span-wide': span.wide, '--span-mid': span.mid } as CSSProperties}>
      <header className="term-card-head">
        <span className="term-badge">Visuel du {agent}</span>
        <p className="term-card-title">Construction du visuel…</p>
      </header>
      <span className="skeleton skeleton-wide" aria-hidden="true" />
      <span className="skeleton term-skeleton-chart" aria-hidden="true" />
    </div>
  )
}

/**
 * Canvas du Terminal, par ordre de lecture : tableaux de valeurs, opinions puis faits du dernier tour, épinglées, tours précédents.
 * Chaque groupe est une grille de 12 colonnes dont chaque ligne est remplie (`layoutSpans`) ; une carte élargie
 * est rendue à la densité de sa largeur. Une carte élaguée ou retirée s'efface avant de quitter la grille.
 */
export function TerminalCanvas({ cards, currentIds, pruning, skeletons, building = [], onTogglePin, onRemove }: Props) {
  const groups = groupCards(cards, currentIds)
  const pending = (key: keyof CardGroups) => (key === 'facts' ? building : [])
  return (
    <section className="term-canvas" aria-label="Canvas" aria-busy={skeletons > 0 || building.length > 0}>
      {skeletons > 0 && (
        <div className="term-grid">
          {Array.from({ length: skeletons }, (_, i) => (
            <div key={`skeleton-${i}`} className="term-card density-standard term-card-skeleton" aria-hidden="true">
              <span className="skeleton skeleton-narrow" />
              <span className="skeleton skeleton-wide" />
              <span className="skeleton skeleton-wide" />
            </div>
          ))}
        </div>
      )}
      {SECTIONS.filter((s) => groups[s.key].length + pending(s.key).length > 0).map((s) => {
        const waiting = pending(s.key)
        const spans = layoutSpans([
          ...waiting.map(() => ({ type: 'AgentVisualCard' as const, density: 'standard' as const })),
          ...groups[s.key],
        ])
        return (
          <section key={s.key} className="term-group" aria-labelledby={`term-group-${s.key}`}>
            <h2 id={`term-group-${s.key}`} className="group-title">
              {s.title} <span className="num">{groups[s.key].length}</span>
            </h2>
            <div className="term-grid">
              {waiting.map((b, i) => <BuildingCard key={b.buildId} build={b} span={spans[i]} />)}
              {groups[s.key].map((card, i) => {
                const span = spans[waiting.length + i]
                return (
                  <GenUIRenderer key={card.id} card={{ ...card, density: densityFor(span.wide) }} span={span}
                    leaving={pruning.includes(card.id)} onTogglePin={onTogglePin} onRemove={onRemove} />
                )
              })}
            </div>
          </section>
        )
      })}
    </section>
  )
}
