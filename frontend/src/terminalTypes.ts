/**
 * Contrat du Terminal (spec ai-terminal) : miroir strict du catalogue GenUI « Option A » (`backend/app/terminal_ui.py`)
 * et des événements du flux SSE (`backend/app/terminal_service.py`). Le catalogue est fermé : une carte d'un autre
 * type n'est jamais rendue.
 */
import type { Breakdown, MetricId, NewsSentiment, PricePoint, RecommendationLabel, TargetRange } from './api'

export type Density = 'compact' | 'standard' | 'expanded'
export type EpistemicKind = 'facts' | 'opinion' | 'hybrid'
export type Stance = 'bullish' | 'neutral' | 'bearish'
/** Spécialistes du Terminal (spec terminal-specialists) ; le Structureur suit l'intention `structuring`. */
export type SpecialistName = 'market_strategist' | 'financial_analyst' | 'technical_analyst' | 'structurer'
/** Anciens agents : leurs cartes restent lisibles dans les vues sauvegardées. */
export type LegacyAgentName = 'analyst' | 'economist' | 'trader_mentor'
export type AgentName = SpecialistName | LegacyAgentName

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
  period: '6mo' | '1y' | '2y' | '5y'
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
  period: '6mo' | '1y' | '2y' | '5y'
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

export interface BreadthItem {
  group: 'market' | 'sector'
  key: string
  label: string
  count: number
  /** Médianes, en %. */
  perf1m: number | null
  perf3m: number | null
  /** Part des valeurs au-dessus de leur moyenne 200 jours, en %. */
  aboveMa200: number | null
  forwardPe: number | null
  vol30: number | null
}

export interface MarketBreadthCard extends CardBase {
  type: 'MarketBreadthCard'
  epistemicKind: 'facts'
  markets: BreadthItem[]
  sectors: BreadthItem[]
}

export type Trend = 'up' | 'down' | 'neutral'

export interface TechnicalRow {
  ticker: string
  currency: string | null
  sessions: number
  lastClose: number | null
  sma20: number | null
  sma50: number | null
  sma200: number | null
  /** Écart du cours à chaque moyenne, en %. */
  vsSma20: number | null
  vsSma50: number | null
  vsSma200: number | null
  cross50200: 'golden' | 'death' | null
  cross50200Date: string | null
  rsi14: number | null
  macd: number | null
  macdSignal: number | null
  macdHist: number | null
  macdCross: 'bullish' | 'bearish' | null
  macdCrossDate: string | null
  trend: Trend
  supports: number[]
  resistances: number[]
  /** 0 au plus bas des 52 semaines, 100 au plus haut. */
  range52w: number | null
  windowHigh: number | null
  windowHighDate: string | null
  fromWindowHigh: number | null
}

export interface TechnicalSnapshotCard extends CardBase {
  type: 'TechnicalSnapshotCard'
  epistemicKind: 'facts'
  period: '6mo' | '1y' | '2y' | '5y'
  rows: TechnicalRow[]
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
  /** Retenue par le Financial Analyst dans son panier. */
  inBasket: boolean
}

export interface DropScreenCard extends CardBase {
  type: 'DropScreenCard'
  epistemicKind: 'facts'
  period: '1m' | '3m'
  criteria: string[]
  scopeCount: number
  matchCount: number
  /** Valeurs retenues, le nombre demandé ; absent des vues plus anciennes. */
  selectedCount?: number | null
  columns: TableColumn[]
  rows: DropScreenRow[]
}

// --- Panier construit (spec basket-analytics) ----------------------------------------------

/** Verdict de fondamentaux : « Solides », « Mixtes », « Fragiles » ou « Inconnus ». */
export type BasketVerdict = 'solid' | 'mixed' | 'fragile' | 'unknown'

export interface FundamentalTest {
  id: string
  label: string
  status: 'pass' | 'fail' | 'unknown'
}

/** Position technique sur l'historique complet de la valeur. */
export interface BasketPosition {
  allTimeHigh: number | null
  allTimeHighDate: string | null
  /** Écart au plus haut historique, en %, ≤ 0. */
  fromAllTimeHigh: number | null
  maxDrawdown1y: number | null
  maxDrawdown5y: number | null
  /** Début de l'historique disponible, si plus court que la fenêtre. */
  historyStart: string | null
  /** 0 au plus bas 52 semaines, 100 au plus haut. */
  range52w: number | null
  flags: ('near_high' | 'deep_drop')[]
}

export interface BasketRow {
  ticker: string
  name: string
  market: string
  sector: string | null
  currency: string | null
  marketCapEur: number | null
  vol30: number | null
  vol90: number | null
  vol252: number | null
  verdict: BasketVerdict
  tests: FundamentalTest[]
  dividendYield: number | null
  nextEarningsDate: string | null
  position: BasketPosition
}

export interface CorrelatedPair {
  a: string
  b: string
  correlation: number
}

export interface BasketAggregates {
  count: number
  currencies: string[]
  multiCurrency: boolean
  meanVol252: number | null
  /** Volatilité 1 an du panier équipondéré. */
  basketVol252: number | null
  meanCorrelation: number | null
  leastCorrelated: CorrelatedPair | null
  mostCorrelated: CorrelatedPair | null
  meanDividendYield: number | null
  nextEarnings: { ticker: string; date: string } | null
  solidCount: number
  fragileCount: number
}

export interface BasketCard extends CardBase {
  type: 'BasketCard'
  epistemicKind: 'facts'
  basketId: string
  mode: 'named' | 'criteria'
  /** Critères en clair ; vide pour un panier de valeurs citées. */
  criteria: string[]
  aggregates: BasketAggregates
  /** Dans l'ordre du panier. */
  rows: BasketRow[]
  /** Valeurs dont l'historique n'a pas pu être lu. */
  missingHistory: string[]
}

// --- Produit structuré (spec product-structurer) -----------------------------------------

export type Archetype = 'autocall_phoenix' | 'athena' | 'barrier_reverse_convertible' | 'capital_protected_note'
export type BasketMode = 'single' | 'worst_of' | 'equally_weighted' | 'best_of'
export type ObservationFrequency = 'monthly' | 'quarterly' | 'semi_annual' | 'annual'

/** Paramètres complets d'un produit ; nuls quand ils sont sans objet pour le mécanisme. */
export interface ProductTerms {
  archetype: Archetype
  basketMode: BasketMode
  maturityMonths: number
  observationFrequency?: ObservationFrequency | null
  autocallBarrierPct?: number | null
  autocallStepDownPct?: number | null
  couponBarrierPct?: number | null
  memoryCoupon?: boolean | null
  protectionBarrierPct?: number | null
  barrierObservation?: 'european' | 'american' | null
  /** Coupon donné par l'utilisateur ; nul : coupon au pair seulement. */
  couponRateAnnualPct?: number | null
  capitalProtectionFloorPct?: number | null
  /** Paramètres pris par défaut (noms en snake_case, ceux du moteur). */
  defaults: string[]
}

export interface Underlying {
  ticker: string
  name: string
  currency: string | null
  initialLevel: number
  initialDate: string
  vol252: number
  dividendYield: number
}

export interface RiskFreeRate {
  currency: string | null
  rate: number
  label: string
  note: string | null
}

export interface ObservationRow {
  index: number
  month: number
  maturity: boolean
  autocallBarrierPct: number | null
  couponBarrierPct: number | null
  /** Rappel à cette date ; à maturité, probabilité d'y arriver. */
  recallProbability: number | null
  couponProbability: number | null
}

/** Indicateurs simulés, au coupon de référence ; probabilités et montants en %. */
export interface ProductStats {
  fairCouponPct: number | null
  fairParticipationPct: number | null
  /** Prix juste d'un discount ou d'un bonus (sous-onglet Produit seulement). */
  fairPricePct?: number | null
  noFairValue: boolean
  referenceCouponPct: number | null
  valueAtCouponPct: number | null
  earlyRecallProbability: number | null
  expectedLifeYears: number
  lossProbability: number
  meanLossPct: number | null
  protectionBreachProbability: number | null
  /** Shark fin : barrière désactivante touchée (sous-onglet Produit seulement). */
  knockOutProbability?: number | null
  couponRatio: number | null
  repaymentP10: number
  repaymentP50: number
  repaymentP90: number
  observations: ObservationRow[]
}

export interface StressRow {
  id: 'central' | 'vol' | 'correlation' | 'shock' | 'rate'
  label: string
  valuePct: number
  earlyRecallProbability: number | null
  lossProbability: number
  expectedLifeYears: number
}

export interface PayoffPoint {
  performance: number
  redemption: number
  /** Barrière américaine touchée pendant la vie du produit. */
  redemptionTouched: number | null
}

interface ProductCardBase extends CardBase {
  epistemicKind: 'facts'
  productId: string
  basketId: string | null
  params: ProductTerms
  disclaimer: string
}

/** Mauvais cas chiffré : performance finale 10 points sous la protection, remboursement lu sur le payoff. */
export interface LossExample {
  performance: number
  /** En % du nominal ; dernier coupon compris quand le mécanisme le verse. */
  redemption: number
  /** Barrière américaine : remboursement si la barrière a été touchée. */
  american: boolean
}

/** Ce que la carte « Le produit en clair » retient du backtest ; fréquences en %. */
export interface BacktestSummary {
  launches: number
  firstLaunch: string
  lastLaunch: string
  lossFrequency: number
  earlyRecallFrequency: number | null
}

/** « Le produit en clair » (spec product-structurer) : faits du produit, phrases composées par `productSummary.ts`. */
export interface ProductSummaryCard extends ProductCardBase {
  type: 'ProductSummaryCard'
  underlyings: Underlying[]
  /** Indicateurs simulés, sans l'échéancier des observations. */
  stats: ProductStats
  lossExample: LossExample | null
  backtest: BacktestSummary | null
  /** Raison de l'absence de backtest. */
  backtestNote: string | null
}

export interface TermSheetCard extends ProductCardBase {
  type: 'TermSheetCard'
  underlyings: Underlying[]
  rate: RiskFreeRate
  stats: ProductStats
  notes: string[]
}

export interface PayoffDiagramCard extends ProductCardBase {
  type: 'PayoffDiagramCard'
  referenceCouponPct: number | null
  participationPct: number | null
  points: PayoffPoint[]
}

export interface ScenarioStressCard extends ProductCardBase {
  type: 'ScenarioStressCard'
  referenceCouponPct: number | null
  participationPct: number | null
  rows: StressRow[]
}

// --- Analyses du produit (spec product-analytics) ------------------------------------------

/** Coupon au pair pour les mécanismes à coupon, participation au pair pour la note protégée. */
export type ProductMeasure = 'coupon' | 'participation'
export type BacktestOutcome = 'called' | 'matured' | 'loss'

export interface BacktestPoint {
  launch: string
  /** Total remboursé, coupons compris, en % du nominal. */
  totalPct: number
  outcome: BacktestOutcome
}

export interface BacktestObservation {
  index: number
  month: number
  maturity: boolean
  /** Rappel à cette date ; à maturité, part des lancements qui y arrivent. */
  frequency: number | null
}

export interface BacktestComparison {
  earlyRecallSimulated: number | null
  earlyRecallHistorical: number | null
  lossSimulated: number
  lossHistorical: number
  lifeSimulated: number
  lifeHistorical: number
}

export interface Backtest {
  referencePct: number
  measure: ProductMeasure
  launches: number
  firstLaunch: string
  lastLaunch: string
  observations: BacktestObservation[]
  earlyRecallFrequency: number | null
  maturityFrequency: number
  lossFrequency: number
  meanLossPct: number | null
  worstTotalPct: number
  worstLaunch: string
  meanLifeYears: number
  meanAnnualReturnPct: number
  comparison: BacktestComparison
  points: BacktestPoint[]
}

export interface GridCell {
  /** Nul sans valeur positive au pair. */
  fairPct: number | null
  lossProbability: number
}

export interface PricingGrid {
  measure: ProductMeasure
  rowParam: 'protection_barrier_pct' | 'capital_protection_floor_pct'
  rows: number[]
  maturities: number[]
  /** Une liste par ligne, une cellule par maturité. */
  cells: GridCell[][]
  productRow: number
  productMaturity: number
}

export interface SensitivityRow {
  id: 'correlation_down' | 'correlation_up' | 'vol_down' | 'vol_up' | 'dividend_down' | 'dividend_up'
  label: string
  fairPct: number | null
  fairChange: number | null
  valuePct: number
  valueChange: number
}

export interface UnderlyingSensitivity {
  ticker: string
  fairChange: number | null
}

export interface Sensitivities {
  measure: ProductMeasure
  referencePct: number
  centralFairPct: number | null
  centralValuePct: number
  rows: SensitivityRow[]
  /** Triés par écart décroissant en valeur absolue ; vide pour une valeur seule. */
  underlyings: UnderlyingSensitivity[]
  driver: string | null
}

export interface BacktestCard extends ProductCardBase {
  type: 'BacktestCard'
  backtest: Backtest
}

export interface PricingGridCard extends ProductCardBase {
  type: 'PricingGridCard'
  grid: PricingGrid
}

export interface SensitivityCard extends ProductCardBase {
  type: 'SensitivityCard'
  sensitivities: Sensitivities
}

// --- Cartes d'opinion ------------------------------------------------------------------

/** Rubrique propre à un spécialiste : « Régime », « Valorisation », « Niveaux clés »… */
export interface OpinionSection {
  label: string
  items: string[]
}

export interface ThesisSynthesisCard extends CardBase {
  type: 'ThesisSynthesisCard'
  epistemicKind: 'opinion'
  /** Les spécialistes ; `analyst` et `economist` viennent des vues sauvegardées. */
  agent: SpecialistName | 'analyst' | 'economist'
  headline: string
  stance: Stance
  /** Absent des vues sauvegardées avant les spécialistes. */
  sections?: OpinionSection[]
  points: string[]
  risks: string[]
}

/** Carte de l'ancien Trader Mentor : plus produite, rendue pour les vues sauvegardées. */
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

// --- Visuels des spécialistes (spec agent-visuals) ------------------------------------------

export type VisualKind = 'line' | 'bar' | 'scatter' | 'waterfall' | 'heatmap' | 'table'
export type VisualDataset =
  | 'stocks' | 'peers' | 'basket' | 'history' | 'rsi' | 'technicals' | 'breadth' | 'macro' | 'financials' | 'dcf'
  | 'correlation'
export type TemplateStatus = 'builtin' | 'kept' | 'draft'

export interface VisualEncoding {
  field: string
  label: string | null
}

/** Modèle de visuel : une spécification déclarative, sans aucune donnée (`backend/app/visual_grammar.py`). */
export interface VisualSpec {
  kind: VisualKind
  title: string
  dataset: VisualDataset
  view: string | null
  x: VisualEncoding | null
  y: VisualEncoding | null
  series: VisualEncoding[]
  sense: 'higher_is_better' | 'lower_is_better' | null
  references: { axis: 'x' | 'y'; value: number | null; to: number | null; level: 'supports' | 'resistances' | null; label: string }[]
  /** Libellés : haut-gauche, haut-droite, bas-gauche, bas-droite. */
  quadrants: { x: 'median' | number; y: 'median' | number; labels: string[] } | null
}

export interface ResolvedReference {
  axis: 'x' | 'y'
  value: number
  /** Fin d'une zone ; `null` pour une ligne. */
  to: number | null
  label: string
}

/** Visuel résolu par le backend : chaque nombre vient d'un outil Python. */
export interface ResolvedVisual {
  spec: VisualSpec
  /** Libellés des séries, des colonnes ou des axes (x puis y pour un nuage). */
  columns: string[]
  points: { label: string; x: number; y: number }[]
  rows: { label: string; values: (number | string | null)[] }[]
  /** Séries d'une ligne : (date, valeur). */
  series: { label: string; points: [string, number | null][] }[]
  steps: { label: string; value: number; total: boolean }[]
  matrix: {
    rowLabel: string
    columnLabel: string
    /** En-têtes numériques (DCF). */
    rows: number[]
    columns: number[]
    /** En-têtes texte (tickers d'une corrélation) ; absents des vues plus anciennes. */
    rowLabels?: string[]
    columnLabels?: string[]
    values: (number | null)[][]
    /** Valeur de comparaison (dernière clôture), pour la connotation. */
    reference: number | null
    /** `diverging` : teinte selon le signe et la valeur absolue ; absent des vues plus anciennes (`reference`). */
    scale?: 'reference' | 'diverging'
    /** Méthode et fenêtre, en micro (« Rendements quotidiens · 1 an »). */
    caption?: string | null
  } | null
  references: ResolvedReference[]
  quadrantX: number | null
  quadrantY: number | null
  kpis: { label: string; value: number | null; unit: string | null }[]
  notes: string[]
  currency: string | null
  /** Valeurs omises faute de donnée, nommées (« NVDA : P/E prévisionnel inconnu »). */
  omitted: string[]
  /** Nombre d'éléments avant troncature, s'il y en a eu une. */
  total: number | null
}

export interface AgentVisualCard extends CardBase {
  type: 'AgentVisualCard'
  /** Opinion si le visuel lit des hypothèses de l'IA (DCF), faits sinon. */
  epistemicKind: 'facts' | 'opinion'
  agent: SpecialistName
  templateId: string
  templateStatus: TemplateStatus
  visual: ResolvedVisual
  /** Panier construit lu par le visuel : il suit les modifications du panier. */
  basketId?: string | null
}

export interface VisualTemplate {
  id: string
  agent: SpecialistName
  status: TemplateStatus
  title: string
  /** Phrase d'usage, lue par System One pour choisir le modèle. */
  purpose: string
  spec: VisualSpec
  createdAt: string | null
}

export type TerminalCard =
  | KpiStripCard | FundamentalsTableCard | PriceChartCard | ConsensusCard | FinancialStatementsCard
  | MacroContextCard | MarketBreadthCard | RiskProfileCard | TechnicalSnapshotCard | NewsImpactCard | DropScreenCard
  | BasketCard | ProductSummaryCard | TermSheetCard | PayoffDiagramCard | ScenarioStressCard | BacktestCard | PricingGridCard
  | SensitivityCard | ThesisSynthesisCard | MentorCritiqueCard | AgentVisualCard

export type CardType = TerminalCard['type']

export const CARD_TYPES: readonly CardType[] = [
  'KpiStripCard', 'FundamentalsTableCard', 'PriceChartCard', 'ConsensusCard', 'FinancialStatementsCard',
  'MacroContextCard', 'MarketBreadthCard', 'RiskProfileCard', 'TechnicalSnapshotCard', 'NewsImpactCard',
  'DropScreenCard', 'BasketCard', 'ProductSummaryCard', 'TermSheetCard', 'PayoffDiagramCard', 'ScenarioStressCard', 'BacktestCard',
  'PricingGridCard', 'SensitivityCard', 'ThesisSynthesisCard', 'MentorCritiqueCard', 'AgentVisualCard',
]

export function isKnownCard(card: { type: string }): card is TerminalCard {
  return (CARD_TYPES as readonly string[]).includes(card.type)
}

// --- Flux SSE -----------------------------------------------------------------------------

export type Intent =
  | 'stock_analysis' | 'comparison' | 'technical_analysis' | 'macro' | 'news' | 'basket' | 'structuring' | 'drop_screen'
  | 'canvas_edit' | 'general'

export type TerminalEvent =
  | { type: 'routing'; stage: 'started' }
  | { type: 'routing'; stage: 'decided'; intent: Intent; agents: SpecialistName[]; tickers: string[]; fetch: boolean }
  | { type: 'card_pruned'; cardId: string }
  | { type: 'data_fetching'; key: string; label: string; status: 'started' | 'done' | 'failed' }
  | { type: 'agent_started'; agent: SpecialistName; label: string }
  | { type: 'agent_completed'; agent: SpecialistName; label: string; ok: boolean; error: string | null; seconds: number }
  | { type: 'ui_selecting'; candidates: number }
  | { type: 'card_ready'; card: TerminalCard }
  /** Un spécialiste construit un visuel absent de sa bibliothèque ; il arrivera en `card_ready` d'`id` = `buildId`. */
  | { type: 'visual_building'; buildId: string; agent: SpecialistName; label: string }
  | { type: 'visual_failed'; buildId: string; agent: SpecialistName; message: string }
  | { type: 'message_delta'; text: string }
  | { type: 'done'; intent: Intent; agents: SpecialistName[]; cardIds: string[] }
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
