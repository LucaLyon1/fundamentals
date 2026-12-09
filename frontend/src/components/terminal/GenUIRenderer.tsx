import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { formatDateTime } from '../../format'
import { epistemicBadge, sourceLabel } from '../../terminalLabels'
import type { CardSpan } from '../../terminalLayout'
import type { Provenance, TerminalCard } from '../../terminalTypes'
import {
  ConsensusView, DropScreenView, FinancialStatementsView, FundamentalsTable, KpiStrip, MacroContextView, MarketBreadthView,
  MentorCritiqueView, NewsImpactView, PriceChartView, RiskProfileView, TechnicalSnapshotView, ThesisSynthesisView,
} from './cards'
import { BasketView } from './BasketCard'
import { BacktestView, PricingGridView, SensitivityView } from './ProductAnalyticsCards'
import { PayoffView, ProductSummaryView, StressView, TermSheetView } from './ProductCards'
import { StructureMenu } from './StructureMenu'
import { MAX_STRUCTURED, useTerminalActions, type RowSelection } from './structuring'
import { AgentVisualView } from './visuals'

function body(card: TerminalCard, selection?: RowSelection): ReactNode {
  switch (card.type) {
    case 'KpiStripCard': return <KpiStrip card={card} />
    case 'FundamentalsTableCard': return <FundamentalsTable card={card} selection={selection} />
    case 'PriceChartCard': return <PriceChartView card={card} />
    case 'ConsensusCard': return <ConsensusView card={card} />
    case 'FinancialStatementsCard': return <FinancialStatementsView card={card} />
    case 'MacroContextCard': return <MacroContextView card={card} />
    case 'MarketBreadthCard': return <MarketBreadthView card={card} />
    case 'RiskProfileCard': return <RiskProfileView card={card} />
    case 'TechnicalSnapshotCard': return <TechnicalSnapshotView card={card} />
    case 'NewsImpactCard': return <NewsImpactView card={card} />
    case 'DropScreenCard': return <DropScreenView card={card} selection={selection} />
    case 'BasketCard': return <BasketView card={card} />
    case 'ProductSummaryCard': return <ProductSummaryView card={card} />
    case 'TermSheetCard': return <TermSheetView card={card} />
    case 'PayoffDiagramCard': return <PayoffView card={card} />
    case 'ScenarioStressCard': return <StressView card={card} />
    case 'BacktestCard': return <BacktestView card={card} />
    case 'PricingGridCard': return <PricingGridView card={card} />
    case 'SensitivityCard': return <SensitivityView card={card} />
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

/** Cartes graphiques et tableaux de valeurs que l'on peut agrandir dans une modale. */
const ZOOMABLE = new Set<TerminalCard['type']>([
  'PriceChartCard', 'AgentVisualCard', 'FundamentalsTableCard', 'DropScreenCard', 'BasketCard', 'TermSheetCard',
  'PayoffDiagramCard', 'BacktestCard', 'PricingGridCard',
])

/** Modale d'une carte agrandie : le SVG prend la largeur de la fenêtre, libellés compris ; un tableau montre toutes
 * ses colonnes (densité `expanded`). Échap, « × » ou un clic hors du panneau la ferment ; le focus revient alors au
 * bouton « Agrandir ». */
function ZoomDialog({ card, onClose }: { card: TerminalCard; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = `term-zoom-${card.id}`
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    // Retiré du DOM à la fermeture, le dialogue quitte aussi la couche du dessus : rien à défaire ici.
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '')  // environnement sans `showModal` (tests)
  }, [])
  return (
    <dialog ref={ref} className="term-zoom" aria-labelledby={titleId} onClose={onClose}
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div className="term-zoom-body">
        <header className="term-card-head">
          <span className={`term-badge${card.epistemicKind === 'opinion' ? ' opinion' : ''}`}>{epistemicBadge(card)}</span>
          <h3 id={titleId} className="term-card-title">{card.title}</h3>
          <span className="term-card-actions">
            <button type="button" className="screen-action" aria-label="Fermer" title="Fermer" onClick={onClose}>×</button>
          </span>
        </header>
        {body({ ...card, density: 'expanded' })}
        <ProvenanceLine provenance={card.provenance} />
      </div>
    </dialog>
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

/** Tableaux de valeurs qu'on peut structurer depuis le canvas (spec ai-terminal, « Structuration depuis un tableau »). */
function stockRows(card: TerminalCard): { ticker: string }[] | null {
  return card.type === 'DropScreenCard' || card.type === 'FundamentalsTableCard' ? card.rows : null
}

/** Rend une carte du catalogue fermé : enveloppe commune (badge, titre, épinglage, provenance) et corps typé. */
export function GenUIRenderer({ card, leaving = false, onTogglePin, onRemove, span }: Props) {
  const opinion = card.epistemicKind === 'opinion'
  const titleId = `term-card-${card.id}`
  const [zoomed, setZoomed] = useState(false)
  // Valeurs cochées : partagées entre le menu « Structurer » de l'en-tête et les cases du tableau ; absentes hors du
  // Terminal (pas de contexte) et dans la modale agrandie.
  const actions = useTerminalActions()
  const rows = actions ? stockRows(card) : null
  const [checked, setChecked] = useState<ReadonlySet<string>>(new Set())
  const chosen = rows ? rows.map((r) => r.ticker).filter((t) => checked.has(t)) : []
  const selection: RowSelection | undefined = rows ? {
    selected: checked,
    toggle: (ticker) => setChecked((prev) => {
      const next = new Set(prev)
      if (!next.delete(ticker)) next.add(ticker)
      return next
    }),
    setAll: (on) => setChecked(new Set(on ? rows.slice(0, MAX_STRUCTURED).map((r) => r.ticker) : [])),
  } : undefined
  const zoomButton = useRef<HTMLButtonElement>(null)
  const closeZoom = () => {
    setZoomed(false)
    zoomButton.current?.focus()
  }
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
          {rows && <StructureMenu tickers={chosen} onSent={() => setChecked(new Set())} />}
          {ZOOMABLE.has(card.type) && (
            <button ref={zoomButton} type="button" className="screen-action term-zoom-btn"
              aria-label={`Agrandir « ${card.title} »`} title="Agrandir" onClick={() => setZoomed(true)}>⤢</button>
          )}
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
      {body(card, selection)}
      <ProvenanceLine provenance={card.provenance} />
      {zoomed && <ZoomDialog card={card} onClose={closeZoom} />}
    </article>
  )
}
