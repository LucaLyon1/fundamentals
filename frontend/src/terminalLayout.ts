/**
 * Placement des cartes du canvas (DESIGN.md, Terminal) : la densité choisie par System One est un souhait de largeur,
 * pas une consigne. Les cartes d'un groupe sont rangées dans l'ordre en lignes de 12 colonnes, et chaque ligne est
 * complétée : la place restante est partagée entre ses cartes. Aucun trou à droite, aucune carte isolée sur un tiers.
 */
import type { CardType, Density, TerminalCard } from './terminalTypes'

export const COLUMNS = 12

/** Cartes illisibles sur 4 colonnes : texte d'opinion, tableaux larges, graphique. */
const WIDE_TYPES: readonly CardType[] = [
  'FundamentalsTableCard', 'RiskProfileCard', 'FinancialStatementsCard', 'DropScreenCard', 'BasketCard', 'PriceChartCard',
  'MarketBreadthCard', 'TechnicalSnapshotCard', 'ThesisSynthesisCard', 'MentorCritiqueCard', 'AgentVisualCard',
]

export interface CardSpan {
  /** Colonnes occupées au-delà de 1 400 px. */
  wide: number
  /** Colonnes occupées de 800 à 1 400 px, où une carte compacte prend déjà la moitié de la largeur. */
  mid: number
}

/** Largeur souhaitée par carte, puis lignes complétées ; `compact` : colonnes d'une carte compacte. */
function pack(cards: Pick<TerminalCard, 'type' | 'density'>[], compact: number): number[] {
  const spans = cards.map((c) => {
    const wanted = c.density === 'compact' ? compact : c.density === 'standard' ? 6 : COLUMNS
    return Math.max(wanted, WIDE_TYPES.includes(c.type) ? 6 : 0)
  })
  let row: number[] = []
  let used = 0
  const close = () => {
    const free = COLUMNS - used
    row.forEach((i, k) => { spans[i] += Math.floor(free / row.length) + (k < free % row.length ? 1 : 0) })
    row = []
    used = 0
  }
  spans.forEach((span, i) => {
    if (used + span > COLUMNS) close()
    row.push(i)
    used += span
  })
  close()
  return spans
}

export function layoutSpans(cards: Pick<TerminalCard, 'type' | 'density'>[]): CardSpan[] {
  const wide = pack(cards, 4)
  const mid = pack(cards, 6)
  return cards.map((_, i) => ({ wide: wide[i], mid: mid[i] }))
}

/** Densité de rendu d'après la largeur obtenue : une carte élargie montre tout son contenu. */
export function densityFor(span: number): Density {
  return span < 6 ? 'compact' : span < COLUMNS ? 'standard' : 'expanded'
}
