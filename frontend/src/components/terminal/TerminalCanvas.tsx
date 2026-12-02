import type { TerminalCard } from '../../terminalTypes'
import { densityFor, layoutSpans } from '../../terminalLayout'
import { groupCards, type CardGroups } from '../../useTerminal'
import { GenUIRenderer } from './GenUIRenderer'

interface Props {
  cards: TerminalCard[]
  /** Cartes du dernier tour ; `null` sans tour (vue rouverte). */
  currentIds: string[] | null
  pruning: string[]
  /** Squelettes Graphite à afficher en attendant les cartes du tour. */
  skeletons: number
  onTogglePin: (id: string) => void
  onRemove: (id: string) => void
}

const SECTIONS: { key: keyof CardGroups; title: string }[] = [
  { key: 'opinion', title: 'Synthèse IA' },
  { key: 'facts', title: 'Données vérifiées' },
  { key: 'pinned', title: 'Épinglées' },
  { key: 'earlier', title: 'Tours précédents' },
]

/**
 * Canvas du Terminal, par ordre de lecture : opinions puis faits du dernier tour, épinglées, tours précédents.
 * Chaque groupe est une grille de 12 colonnes dont chaque ligne est remplie (`layoutSpans`) ; une carte élargie
 * est rendue à la densité de sa largeur. Une carte élaguée ou retirée s'efface avant de quitter la grille.
 */
export function TerminalCanvas({ cards, currentIds, pruning, skeletons, onTogglePin, onRemove }: Props) {
  const groups = groupCards(cards, currentIds)
  return (
    <section className="term-canvas" aria-label="Canvas" aria-busy={skeletons > 0}>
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
      {SECTIONS.filter((s) => groups[s.key].length > 0).map((s) => {
        const spans = layoutSpans(groups[s.key])
        return (
          <section key={s.key} className="term-group" aria-labelledby={`term-group-${s.key}`}>
            <h2 id={`term-group-${s.key}`} className="group-title">
              {s.title} <span className="num">{groups[s.key].length}</span>
            </h2>
            <div className="term-grid">
              {groups[s.key].map((card, i) => (
                <GenUIRenderer key={card.id} card={{ ...card, density: densityFor(spans[i].wide) }} span={spans[i]}
                  leaving={pruning.includes(card.id)} onTogglePin={onTogglePin} onRemove={onRemove} />
              ))}
            </div>
          </section>
        )
      })}
    </section>
  )
}
