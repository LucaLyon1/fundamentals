/**
 * Contrat du Terminal (spec ai-terminal) : miroir strict du catalogue GenUI « Option A » (`backend/app/terminal_ui.py`)
 * et des événements du flux SSE (`backend/app/terminal_service.py`). Le catalogue est fermé : une carte d'un autre
 * type n'est jamais rendue.
 */
import type { Breakdown, MetricId, NewsSentiment, PricePoint, RecommendationLabel, TargetRange } from './api'

export type Density = 'compact' | 'standard' | 'expanded'
export type EpistemicKind = 'facts' | 'opinion' | 'hybrid'
export type Stance = 'bullish' | 'neutral' | 'bearish'
export type AgentName = 'analyst' | 'economist' | 'trader_mentor'

export interface Provenance {
  sources: string[]
  asOf: string | null
  stale: boolean
}

interface CardBase {
  id: string
  title: string
  priority: number
  density: Density
  pinned: boolean
  epistemicKind: EpistemicKind
  provenance: Provenance
  subjects: string[]
}

// --- Cartes de faits -------------------------------------------------------------------

export type KpiFormat = 'pct' | 'signedPct' | 'multiple' | 'money' | 'compactMoney' | 'number' | 'bp'

export interface Kpi {
  label: string
  value: number | null
  format: KpiFormat
  currency: string | null
}

export interface KpiStripCard extends CardBase {
  type: 'KpiStripCard'
  epistemicKind: 'facts'
  ticker: string | null
  items: Kpi[]
}

/** Indicateurs du catalogue du Screener : une ligne de tableau les porte tous, `columns` choisit ceux affichés. */
export type StockMetrics = Partial<Record<MetricId, number | null>>

/** Colonne d'un tableau de valeurs : un indicateur du catalogue, ou une colonne propre à la carte. */
export type TableColumn = MetricId | 'sector' | 'consensus' | 'perf' | 'sectorMedian'

export interface FundamentalsRow extends StockMetrics {
  ticker: string
  name: string
  currency?: string | null
  sector?: string | null
  recommendationLabel: RecommendationLabel | null
}

export interface FundamentalsTableCard extends CardBase {
  type: 'FundamentalsTableCard'
  epistemicKind: 'facts'
  columns: TableColumn[]
  rows: FundamentalsRow[]
}

export interface PriceSeries {
  ticker: string
  currency: string | null
  points: PricePoint[]
}

export interface PriceChartCard extends CardBase {
  type: 'PriceChartCard'
  epistemicKind: 'facts'
  period: '6mo' | '2y' | '5y'
  series: PriceSeries[]
}

export interface ConsensusCard extends CardBase {
  type: 'ConsensusCard'
  epistemicKind: 'facts'
  ticker: string
  currency: string | null
  recommendationLabel: RecommendationLabel | null
  recommendationScore: number | null
  analystCount: number | null
  breakdown: Breakdown | null
  lastClose: number | null
  targetRange: TargetRange | null
  upsidePct: number | null
}

export interface StatementLine {
  statement: 'income' | 'balance' | 'cashflow'
  line: string
  label: string
  values: (number | null)[]
}

export interface FinancialStatementsCard extends CardBase {
  type: 'FinancialStatementsCard'
  epistemicKind: 'facts'
  ticker: string
  currency: string | null
  periods: string[]
  lines: StatementLine[]
}

export interface MacroItem {
  id: string
  label: string
  kind: 'market' | 'economy'
  unit: 'price' | 'index' | 'rate' | 'spread' | 'percent' | 'thousands' | 'points'
  last: number | null
  change: number | null
  period: string | null
  /** Économie : l'écart d'un taux directeur est en pb. */
  frequency: 'monthly' | 'quarterly' | 'policy' | null
}

export interface MacroContextCard extends CardBase {
  type: 'MacroContextCard'
  epistemicKind: 'facts'
  items: MacroItem[]
}

export interface RiskRow {
  ticker: string
  period: '6mo' | '2y' | '5y'
  sessions: number
  vol30: number | null
  annualVol: number | null
  maxDrawdown: number | null
  periodReturn: number | null
  beta: number | null
  fromHigh52w: number | null
  fromLow52w: number | null
}

export interface RiskProfileCard extends CardBase {
  type: 'RiskProfileCard'
  epistemicKind: 'facts'
  rows: RiskRow[]
}

export interface NewsImpactItem {
  id: string
  title: string
  url: string
  publisher: string | null
  publishedAt: string
  importance: number
  sentiment: NewsSentiment
  relatedTickers: string[]
}

export interface NewsImpactCard extends CardBase {
  type: 'NewsImpactCard'
  epistemicKind: 'facts'
  items: NewsImpactItem[]
}

export interface DropScreenRow extends StockMetrics {
  ticker: string
  name: string
  sector: string | null
  /** Variation sur la période du screening, en %. */
  perf: number | null
  /** Médiane du même secteur sur le même marché, même période. */
  sectorMedian: number | null
  recommendationLabel: RecommendationLabel | null
  /** Retenue par l'Analyst dans son panier. */
  inBasket: boolean
}

export interface DropScreenCard extends CardBase {
  type: 'DropScreenCard'
  epistemicKind: 'facts'
  period: '1m' | '3m'
  criteria: string[]
  scopeCount: number
  matchCount: number
  columns: TableColumn[]
  rows: DropScreenRow[]
}

// --- Cartes d'opinion ------------------------------------------------------------------

export interface ThesisSynthesisCard extends CardBase {
  type: 'ThesisSynthesisCard'
  epistemicKind: 'opinion'
  agent: 'analyst' | 'economist'
  headline: string
  stance: Stance
  points: string[]
  risks: string[]
}

export interface MentorCritiqueCard extends CardBase {
  type: 'MentorCritiqueCard'
  epistemicKind: 'opinion'
  agent: 'trader_mentor'
  headline: string
  strengths: string[]
  biases: string[]
  invalidationCriteria: string[]
  riskReward: string
}

export type TerminalCard =
  | KpiStripCard | FundamentalsTableCard | PriceChartCard | ConsensusCard | FinancialStatementsCard
  | MacroContextCard | RiskProfileCard | NewsImpactCard | DropScreenCard | ThesisSynthesisCard | MentorCritiqueCard

export type CardType = TerminalCard['type']

export const CARD_TYPES: readonly CardType[] = [
  'KpiStripCard', 'FundamentalsTableCard', 'PriceChartCard', 'ConsensusCard', 'FinancialStatementsCard',
  'MacroContextCard', 'RiskProfileCard', 'NewsImpactCard', 'DropScreenCard', 'ThesisSynthesisCard', 'MentorCritiqueCard',
]

export function isKnownCard(card: { type: string }): card is TerminalCard {
  return (CARD_TYPES as readonly string[]).includes(card.type)
}

// --- Flux SSE -----------------------------------------------------------------------------

export type Intent =
  | 'stock_analysis' | 'comparison' | 'macro' | 'news' | 'thesis_critique' | 'drop_screen' | 'canvas_edit' | 'general'

export type TerminalEvent =
  | { type: 'routing'; stage: 'started' }
  | { type: 'routing'; stage: 'decided'; intent: Intent; agents: AgentName[]; tickers: string[]; fetch: boolean }
  | { type: 'card_pruned'; cardId: string }
  | { type: 'data_fetching'; key: string; label: string; status: 'started' | 'done' | 'failed' }
  | { type: 'agent_started'; agent: AgentName; label: string }
  | { type: 'agent_completed'; agent: AgentName; label: string; ok: boolean; error: string | null; seconds: number }
  | { type: 'ui_selecting'; candidates: number }
  | { type: 'card_ready'; card: TerminalCard }
  | { type: 'message_delta'; text: string }
  | { type: 'done'; intent: Intent; agents: AgentName[]; cardIds: string[] }
  | { type: 'error'; message: string; variable?: string }

export type TerminalEventType = TerminalEvent['type']

// --- Requêtes, statut et vues -------------------------------------------------------------

export interface TerminalMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface TerminalContext {
  source: 'stock' | 'screener' | 'macro' | 'news' | null
  tickers: string[]
}

export interface TerminalCardState {
  id: string
  type: string
  title: string
  pinned: boolean
  subjects: string[]
  /** La carte complète : le serveur la modifie sur place quand la demande le veut. */
  content: TerminalCard
}

export interface TerminalStreamRequest {
  prompt: string
  history: TerminalMessage[]
  cards: TerminalCardState[]
  context: TerminalContext | null
}

export interface TerminalStatus {
  anthropicConfigured: boolean
  /** Moteur System One prêt : clé Jev présente, ou serveur Laya joignable. */
  jevConfigured: boolean
  ready: boolean
  fastModel: string
  reasoningModel: string
  /** Modèle du moteur System One. */
  jevModel: string
  systemOne: 'laya' | 'jev'
  /** Adresse du serveur Laya local, quand Laya est le moteur. */
  layaUrl: string | null
}

export interface TerminalViewSummary {
  id: string
  title: string
  createdAt: string
  updatedAt: string
}

export interface TerminalView extends TerminalViewSummary {
  messages: TerminalMessage[]
  cards: TerminalCard[]
}

export interface TerminalViewInput {
  title: string
  messages: TerminalMessage[]
  cards: TerminalCard[]
}
