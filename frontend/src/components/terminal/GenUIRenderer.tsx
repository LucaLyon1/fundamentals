import type { CSSProperties, ReactNode } from 'react'
import { formatDateTime } from '../../format'
import { epistemicBadge, sourceLabel } from '../../terminalLabels'
import type { CardSpan } from '../../terminalLayout'
import type { Provenance, TerminalCard } from '../../terminalTypes'
import {
  ConsensusView, DropScreenView, FinancialStatementsView, FundamentalsTable, KpiStrip, MacroContextView, MarketBreadthView,
  MentorCritiqueView, NewsImpactView, PriceChartView, RiskProfileView, TechnicalSnapshotView, ThesisSynthesisView,
} from './cards'
import { AgentVisualView } from './visuals'

function body(card: TerminalCard): ReactNode {
  switch (card.type) {
    case 'KpiStripCard': return <KpiStrip card={card} />
    case 'FundamentalsTableCard': return <FundamentalsTable card={card} />
    case 'PriceChartCard': return <PriceChartView card={card} />
    case 'ConsensusCard': return <ConsensusView card={card} />
    case 'FinancialStatementsCard': return <FinancialStatementsView card={card} />
    case 'MacroContextCard': return <MacroContextView card={card} />
    case 'MarketBreadthCard': return <MarketBreadthView card={card} />
    case 'RiskProfileCard': return <RiskProfileView card={card} />
    case 'TechnicalSnapshotCard': return <TechnicalSnapshotView card={card} />
    case 'NewsImpactCard': return <NewsImpactView card={card} />
    case 'DropScreenCard': return <DropScreenView card={card} />
    case 'ThesisSynthesisCard': return <ThesisSynthesisView card={card} />
    case 'MentorCritiqueCard': return <MentorCritiqueView card={card} />
    case 'AgentVisualCard': return <AgentVisualView card={card} />
  }
}

function ProvenanceLine({ provenance }: { provenance: Provenance }) {
  const parts = [
    provenance.sources.length > 0 ? provenance.sources.map(sourceLabel).join(', ') : null,
    provenance.asOf ? `au ${formatDateTime(provenance.asOf)}` : null,
  ].filter(Boolean)
  return (
    <footer className="term-provenance micro">
      {parts.length > 0 ? `Source : ${parts.join(' · ')}` : 'Source inconnue'}
      {provenance.stale && <span className="term-stale"> · périmé</span>}
    </footer>
  )
}

interface Props {
  card: TerminalCard
  /** La carte est en cours de retrait (transition d'élagage). */
  leaving?: boolean
  onTogglePin?: (id: string) => void
  onRemove?: (id: string) => void
  /** Colonnes occupées dans la grille du canvas ; sans elles, la densité de la carte décide. */
  span?: CardSpan
}

/** Rend une carte du catalogue fermé : enveloppe commune (badge, titre, épinglage, provenance) et corps typé. */
export function GenUIRenderer({ card, leaving = false, onTogglePin, onRemove, span }: Props) {
  const opinion = card.epistemicKind === 'opinion'
  const titleId = `term-card-${card.id}`
  return (
    <article
      className={`term-card density-${card.density}${span ? ' has-span' : ''}${opinion ? ' is-opinion' : ''}${card.pinned ? ' is-pinned' : ''}${leaving ? ' is-leaving' : ''}`}
      style={span ? { '--span-wide': span.wide, '--span-mid': span.mid } as CSSProperties : undefined}
      aria-labelledby={titleId}
      data-card-type={card.type}
    >
      <header className="term-card-head">
        <span className={`term-badge${opinion ? ' opinion' : ''}`}>{epistemicBadge(card)}</span>
        <h3 id={titleId} className="term-card-title">{card.title}</h3>
        <span className="term-card-actions">
          {onTogglePin && (
            <button type="button" className="term-pin" aria-pressed={card.pinned}
              aria-label={`Épingler « ${card.title} »`} onClick={() => onTogglePin(card.id)}>
              {card.pinned ? 'Épinglée' : 'Épingler'}
            </button>
          )}
          {onRemove && (
            <button type="button" className="screen-action" aria-label={`Retirer « ${card.title} »`} title="Retirer"
              onClick={() => onRemove(card.id)}>×</button>
          )}
        </span>
      </header>
      {body(card)}
      <ProvenanceLine provenance={card.provenance} />
    </article>
  )
}
