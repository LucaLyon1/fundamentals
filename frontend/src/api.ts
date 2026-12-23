/** Contrat de l'API (specs market-universe, stock-snapshot, market-data-refresh). */
import type {
  ProductStats, Provenance, TerminalEvent, TerminalStatus, TerminalStreamRequest, TerminalView, TerminalViewInput, TerminalViewSummary, VisualTemplate,
} from './terminalTypes'

export interface IndexInfo {
  id: string
  label: string
  count: number
  currency: string
}

export interface Market {
  id: string
  label: string
  indices: IndexInfo[]
}

export interface Breakdown {
  strongBuy: number
  buy: number
  hold: number
  sell: number
  strongSell: number
}

export type RecommendationLabel = 'strong_buy' | 'buy' | 'hold' | 'sell' | 'strong_sell'
export type DataStatus = 'ok' | 'stale' | 'unavailable'

export interface Stock {
  ticker: string
  name: string
  sector: string | null
  currency: string | null
  financialCurrency: string | null
  indices: string[]
  pe: number | null
  eps: number | null
  peg: number | null
  /** Valeur d'entreprise / EBITDA (Yahoo). */
  evToEbitda: number | null
  /** Capitalisation / flux de trésorerie opérationnel, en euros si les devises de cotation et des comptes diffèrent. */
  priceToCf: number | null
  marketCap: number | null
  dividendYield: number | null
  exDividendDate: string | null
  recommendationScore: number | null
  recommendationLabel: RecommendationLabel | null
  analystCount: number | null
  recommendationBreakdown: Breakdown | null
  /** Variation relative du score depuis −1 mois, en % ; négative = amélioration (spec analyst-revisions). */
  recommendationScoreChangePct: number | null
  targetPrice: number | null
  lastClose: number | null
  lastCloseDate: string | null
  dayChange: number | null
  dayChangePct: number | null
  upside: number | null
  upsidePct: number | null
  vol10: number | null
  vol20: number | null
  vol30: number | null
  vol50: number | null
  /** Volatilité 1 an, reprise de la couche légère de l'univers (null tant qu'elle n'est pas chargée). */
  vol252: number | null
  nextEarningsDate: string | null
  dataStatus: DataStatus
  asOf: string | null
}

/** Moyenne de la synthèse et nombre de valeurs prises en compte. */
export interface Mean {
  value: number | null
  count: number
}

export interface IndexSummary {
  pe: Mean
  dividendYield: Mean
  recommendationScore: Mean
  recommendationLabel: RecommendationLabel | null
  /** Valeurs au moins Buy (`value`), parmi celles qui ont un consensus (`count`). */
  buyCount: Mean
  vol30: Mean
  upsidePct: Mean
}

/** Secteur de l'indice et son nombre de valeurs (spec index-filters). */
export interface Sector {
  name: string
  count: number
}

export interface IndexStocks {
  market: string
  index: string
  lastRefreshedAt: string | null
  refreshing: boolean
  total: number
  okCount: number
  lastCloseDate: string | null
  summary: IndexSummary
  /** Secteurs de tout l'indice, filtres ignorés. */
  sectors: Sector[]
  /** Nombre de valeurs retenues par les filtres. */
  matchCount: number
  stocks: Stock[]
}

/** Recherche et filtres simples (spec index-filters). */
export interface Filters {
  q: string
  sectors: string[]
  consensus: RecommendationLabel[]
  positiveUpside: boolean
}

export const NO_FILTERS: Filters = { q: '', sectors: [], consensus: [], positiveUpside: false }

export function hasActiveFilter(f: Filters): boolean {
  return f.q.trim() !== '' || f.sectors.length > 0 || f.consensus.length > 0 || f.positiveUpside
}

/** Paramètres de filtre de l'API ; les filtres vides ou faux sont omis. */
export function appendFilters(params: URLSearchParams, f: Filters) {
  const q = f.q.trim()
  if (q) params.set('q', q)
  for (const s of f.sectors) params.append('sector', s)
  for (const c of f.consensus) params.append('consensus', c)
  if (f.positiveUpside) params.set('positiveUpside', 'true')
}

/** Clés de tri acceptées par l'API (spec stock-snapshot, « Clés de tri »). */
export type SortKey =
  | 'name' | 'sector' | 'lastClose' | 'dayChangePct' | 'marketCap' | 'vol10' | 'vol20' | 'vol30' | 'vol50' | 'vol252'
  | 'pe' | 'eps' | 'peg' | 'evToEbitda' | 'priceToCf' | 'dividendYield' | 'exDividendDate' | 'recommendationScore'
  | 'targetPrice' | 'upsidePct' | 'nextEarningsDate'

export type SortOrder = 'asc' | 'desc'

export interface StocksQuery {
  limit: number
  sort: SortKey
  order: SortOrder
  filters: Filters
}

export class ApiError extends Error {
  /** Statut HTTP, ou `null` si l'API n'a pas répondu. */
  readonly status: number | null

  constructor(message: string, status: number | null = null) {
    super(message)
    this.status = status
  }
}

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, { signal })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError("L'API ne répond pas.")
  }
  if (!response.ok) throw new ApiError(`L'API a renvoyé une erreur (${response.status}).`, response.status)
  return (await response.json()) as T
}

async function postJson<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
    })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError("L'API ne répond pas.")
  }
  if (!response.ok) throw new ApiError(`L'API a renvoyé une erreur (${response.status}).`, response.status)
  return (await response.json()) as T
}

export function fetchMarkets(signal?: AbortSignal): Promise<Market[]> {
  return getJson<Market[]>('/api/markets', signal)
}

/** Les `limit` premières valeurs retenues par les filtres, triées par l'API sur tout l'indice. */
export function fetchIndexStocks(market: string, index: string, query: StocksQuery, signal?: AbortSignal): Promise<IndexStocks> {
  const params = new URLSearchParams({ offset: '0', limit: String(query.limit), sort: query.sort, order: query.order })
  appendFilters(params, query.filters)
  return getJson<IndexStocks>(`/api/markets/${market}/indices/${index}/stocks?${params}`, signal)
}

// --- Onglet Secteurs (spec sector-overview) -----------------------------------

/** Agrégats d'un secteur, sur ses valeurs retenues par les filtres. */
export interface SectorStats {
  name: string
  count: number
  /** % de la capitalisation de tout l'indice, filtres ignorés ; null si elle est inconnue. */
  weight: number | null
  dayChangePct: Mean
  summary: IndexSummary
}

export interface IndexSectors {
  market: string
  index: string
  refreshing: boolean
  sectors: SectorStats[]
}

export function fetchIndexSectors(market: string, index: string, filters: Filters, signal?: AbortSignal): Promise<IndexSectors> {
  const params = new URLSearchParams()
  appendFilters(params, filters)
  return getJson<IndexSectors>(`/api/markets/${market}/indices/${index}/sectors?${params}`, signal)
}

// --- Onglet Calendrier corporate (spec corporate-calendar) ------------------

/** Horizons proposés, en jours. */
export const CALENDAR_HORIZONS = [7, 30, 90] as const
export type CalendarDays = (typeof CALENDAR_HORIZONS)[number]

export interface CalendarEvent {
  date: string
  type: 'earnings' | 'exDividend'
  stock: Stock
}

export interface IndexCalendar {
  market: string
  index: string
  refreshing: boolean
  /** Date du jour à Paris, et dernière date de l'horizon (bornes incluses). */
  from: string
  to: string
  events: CalendarEvent[]
}

export function fetchIndexCalendar(
  market: string, index: string, filters: Filters, days: CalendarDays, signal?: AbortSignal,
): Promise<IndexCalendar> {
  const params = new URLSearchParams({ days: String(days) })
  appendFilters(params, filters)
  return getJson<IndexCalendar>(`/api/markets/${market}/indices/${index}/calendar?${params}`, signal)
}

// --- Page d'une valeur (specs stock-details, stock-news, analyst-revisions) ------------------------

export interface PricePoint {
  date: string
  close: number
}

export interface StockDetails {
  totalRevenue: number | null
  revenueGrowth: number | null
  earningsGrowth: number | null
  grossMargin: number | null
  operatingMargin: number | null
  profitMargin: number | null
  returnOnEquity: number | null
  totalDebt: number | null
  totalCash: number | null
  debtToEquity: number | null
  freeCashflow: number | null
  beta: number | null
  fiftyTwoWeekHigh: number | null
  fiftyTwoWeekLow: number | null
}

export interface ConsensusMonth extends Breakdown {
  period: '-3m' | '-2m' | '-1m' | '0m'
}

export interface TargetRange {
  low: number | null
  mean: number | null
  median: number | null
  high: number | null
}

export interface NewsItem {
  title: string
  publisher: string | null
  publishedAt: string
  url: string
  summary: string | null
}

export interface StockNews {
  items: NewsItem[]
  fetchedAt: string | null
  refreshing: boolean
}

/** Variation des votes depuis -1m, -2m ou -3m ; le score va de 1 (strong buy) à 5 (strong sell). */
export interface VoteChange {
  since: '-1m' | '-2m' | '-3m'
  buy: number
  hold: number
  sell: number
  scoreFrom: number | null
  scoreTo: number | null
  scoreChange: number | null
}

export interface StockRevisions {
  votes: VoteChange[]
}

export interface StockPageData {
  market: string
  indices: string[]
  lastRefreshedAt: string | null
  refreshing: boolean
  stock: Stock
  history: PricePoint[]
  details: StockDetails | null
  consensusTrend: ConsensusMonth[] | null
  targetRange: TargetRange | null
  news: StockNews
  revisions: StockRevisions
}

export function fetchStock(ticker: string, signal?: AbortSignal): Promise<StockPageData> {
  return getJson<StockPageData>(`/api/stocks/${encodeURIComponent(ticker)}`, signal)
}

// --- Screener (spec stock-screener) ---------------------------------------------------

/** Indicateurs de la couche légère de l'univers (spec universe-quotes). */
export type LightMetric =
  | 'marketCapEur' | 'dayChangePct' | 'pe' | 'forwardPe' | 'priceToBook' | 'dividendYield' | 'recommendationScore'
  | 'vol10' | 'vol30' | 'vol50' | 'vol252' | 'perf1m' | 'perf3m' | 'fromHigh52w' | 'fromLow52w' | 'fromMa200'
/** Indicateurs tirés de la dernière fiche et des données approfondies. */
export type DeepMetric =
  | 'peg' | 'upsidePct' | 'analystCount' | 'revenueGrowth' | 'earningsGrowth' | 'grossMargin' | 'operatingMargin'
  | 'profitMargin' | 'returnOnEquity' | 'debtToEquity' | 'beta'
export type MetricId = LightMetric | DeepMetric
export type ListField = 'market' | 'index' | 'sector' | 'consensus'
export type ScreenerSort = 'name' | MetricId
export type Match = 'all' | 'any'

export interface RangeCriterion {
  kind: 'range'
  metric: MetricId
  min?: number
  max?: number
}

export interface ListCriterion {
  kind: 'list'
  field: ListField
  values: string[]
}

export type Criterion = RangeCriterion | ListCriterion

export interface ScreenerQuery {
  match: Match
  criteria: Criterion[]
  sort: ScreenerSort
  order: SortOrder
  offset: number
  limit: number
  /** `points` : toutes les valeurs retenues, réduites aux champs de la carte PEG × volatilité. */
  view?: 'rows' | 'points'
}

export interface ScreenerPoint {
  ticker: string
  name: string
  peg: number | null
  vol252: number | null
}

export type ScreenerStock = {
  ticker: string
  name: string
  market: string
  indices: string[]
  sector: string | null
  currency: string | null
  recommendationLabel: RecommendationLabel | null
  /** Date de la fiche approfondie ; null si la valeur n'a jamais été récupérée en profondeur. */
  deepAsOf: string | null
} & Record<MetricId, number | null>

export interface FxRates {
  date: string | null
  /** Unités de chaque devise pour 1 €. */
  rates: Record<string, number>
}

export interface DeepCoverage {
  fresh: number
  total: number
  running: boolean
}

export interface UniverseStatus {
  lastRefreshedAt: string | null
  refreshing: boolean
  fx: FxRates
  deep: DeepCoverage
}

export interface ScreenerResult {
  total: number
  matchCount: number
  /** Valeurs écartées dont au moins un critère n'a pu être évalué faute de donnée. */
  missingData: number
  universe: UniverseStatus
  stocks: ScreenerStock[]
  /** Présent avec `view = "points"`, à la place de la page de valeurs. */
  points?: ScreenerPoint[] | null
}

export function fetchScreener(query: ScreenerQuery, signal?: AbortSignal): Promise<ScreenerResult> {
  return postJson<ScreenerResult>('/api/screener', query, signal)
}

/** Agent du Screener (spec screener-agent) : critères vérifiés pour des actions, ou indices retenus. */
export interface ScreenerAgentResult {
  available: boolean
  reason: string | null
  universe: 'stocks' | 'indices' | null
  understood: string | null
  unsupported: string[]
  query: Pick<ScreenerQuery, 'match' | 'criteria' | 'sort' | 'order'> | null
  indices: ScreenerStock[] | null
  indexTotal: number
  indexMissing: string[]
}

export async function askScreenerAgent(text: string, signal?: AbortSignal): Promise<ScreenerAgentResult> {
  const out = await postJson<ScreenerAgentResult>('/api/screener/agent', { text }, signal)
  // Borne absente : null côté serveur, absente côté constructeur (« 0 » sinon).
  const criteria = out.query?.criteria.map((c) => (c.kind === 'range'
    ? { kind: c.kind, metric: c.metric, ...(c.min != null && { min: c.min }), ...(c.max != null && { max: c.max }) } : c))
  return out.query && criteria ? { ...out, query: { ...out.query, criteria } } : out
}

// --- Panier thématique (spec theme-basket) --------------------------------------

export interface ThemePick {
  ticker: string
  name: string
  sector: string | null
  currency: string | null
  marketCapEur: number | null
  reason: string
}

export interface ThemeResult {
  available: boolean
  reason: string | null
  understood: string | null
  picks: ThemePick[]
}

export function fetchTheme(text: string, signal?: AbortSignal): Promise<ThemeResult> {
  return postJson<ThemeResult>('/api/products/theme', { text }, signal)
}

// --- Macro (spec macro-dashboard) ----------------------------------------------

export interface MacroPoint {
  date: string
  value: number
}

/** price : cours, variations en % colorées ; index : VIX, en % non colorées ; rate : taux en %, variations en pb ;
 * spread : écart de taux en points de %, affiché et varié en pb. */
export type MarketUnit = 'price' | 'index' | 'rate' | 'spread'

export interface MarketSeries {
  id: string
  label: string
  source: 'yahoo' | 'fred'
  unit: MarketUnit
  last: number | null
  lastDate: string | null
  change1d: number | null
  change1w: number | null
  change1m: number | null
  changeYtd: number | null
  change1y: number | null
  history: MacroPoint[]
  dataStatus: DataStatus
  asOf: string | null
}

export interface EconomySeries {
  id: string
  label: string
  zone: 'us' | 'ea'
  source: 'fred'
  frequency: 'monthly' | 'quarterly' | 'weekly' | 'policy'
  /** billions : liquidité nette, en milliards de dollars ; index : NFCI. */
  unit: 'percent' | 'thousands' | 'points' | 'billions' | 'index'
  last: number | null
  /** 1er jour du mois ou du trimestre ; date de l'observation (hebdomadaire) ; pour un taux directeur, date du
   * dernier changement. */
  period: string | null
  previous: number | null
  previousPeriod: string | null
  /** En points de %, milliers, points ou milliards de dollars ; en pb pour un taux directeur. */
  change: number | null
  yearAgo: number | null
  history: MacroPoint[]
  dataStatus: DataStatus
  asOf: string | null
}

export interface ValuationSeries {
  id: string
  label: string
  sources: ('fred' | 'shiller')[]
  unit: 'ratio' | 'percent'
  frequency: 'monthly' | 'quarterly'
  /** Décimales d'affichage, propres à l'indicateur (CAPE 1, Tobin 2, S&P 500 / M2 3). */
  decimals: number
  last: number | null
  /** 1er jour du mois ou du trimestre. */
  period: string | null
  median: number | null
  /** Premier décile, premier et troisième quartiles, neuvième décile de tout l'historique, comme la médiane. */
  decile1: number | null
  quartile1: number | null
  quartile3: number | null
  decile9: number | null
  /** Part, en %, des valeurs antérieures strictement inférieures à la dernière. */
  percentile: number | null
  /** Première période de l'historique. */
  since: string | null
  /** Buffett et Tobin : valeur officielle recalée sur le S&P 500, datée de sa clôture. */
  estimate: { value: number; date: string } | null
  /** Tout l'historique. */
  history: MacroPoint[]
  dataStatus: DataStatus
  asOf: string | null
}

export interface MacroGroup<S> {
  id: string
  label: string
  series: S[]
}

export interface MacroStatus {
  lastRefreshedAt: string | null
  refreshing: boolean
}

export interface Macro extends MacroStatus {
  valuation: MacroGroup<ValuationSeries>[]
  markets: MacroGroup<MarketSeries>[]
  economy: MacroGroup<EconomySeries>[]
}

export function fetchMacro(signal?: AbortSignal): Promise<Macro> {
  return getJson<Macro>('/api/macro', signal)
}

/** Vue macro composée par l'IA (spec macro-composer) : identifiants de cartes, dans l'ordre de lecture. */
export interface MacroViewResult {
  available: boolean
  reason: string | null
  understood: string | null
  cards: string[]
  unsupported: string[]
}

export function composeMacroView(text: string, signal?: AbortSignal): Promise<MacroViewResult> {
  return postJson<MacroViewResult>('/api/macro/view', { text }, signal)
}

// --- Structuration (specs ticker-search, product-builder) --------------------------

/** Action trouvée par la recherche de valeurs auprès de Yahoo Finance. */
export interface SearchResult {
  ticker: string
  name: string
  /** Place de cotation, telle que Yahoo l'affiche (« Paris », « NASDAQ »). */
  exchange: string | null
  /** Action ou indice (spec ticker-search). */
  kind: 'stock' | 'index'
  inUniverse: boolean
}

/** Au plus 8 actions ou indices ; liste vide sous 2 caractères. `ApiError` de statut 503 si Yahoo ne répond pas. */
export function searchTickers(q: string, signal?: AbortSignal): Promise<SearchResult[]> {
  return getJson<SearchResult[]>(`/api/search?${new URLSearchParams({ q })}`, signal)
}

export type BuilderArchetype = 'autocall_phoenix' | 'athena' | 'barrier_reverse_convertible' | 'discount_certificate'
  | 'capital_protected_note' | 'shark_fin' | 'bonus_certificate'
export type ProductBasketMode = 'single' | 'worst_of' | 'equally_weighted'
export type ProductFrequency = 'monthly' | 'quarterly' | 'semi_annual' | 'annual'
export type StepDownFrequency = 'observation' | 'annual'
export type BarrierObservation = 'european' | 'american'

/** Paramètres envoyés au moteur ; un champ absent prend la valeur par défaut du mécanisme. */
export interface ProductParams {
  archetype: BuilderArchetype
  basketMode?: ProductBasketMode
  maturityMonths?: number
  observationFrequency?: ProductFrequency
  autocallBarrierPct?: number
  autocallStepDownPct?: number
  autocallStepDownFrequency?: StepDownFrequency
  couponBarrierPct?: number
  memoryCoupon?: boolean
  protectionBarrierPct?: number
  barrierObservation?: BarrierObservation
  couponRateAnnualPct?: number
  capitalProtectionFloorPct?: number
  capPct?: number
  bonusLevelPct?: number
  knockOutBarrierPct?: number
  rebatePct?: number
  /** Dividende saisi par sous-jacent (ticker → % par an), à la place de l'estimation. */
  dividends?: Record<string, number>
}

/** Bornes et défauts du moteur, servis par l'API : le formulaire n'en garde pas de copie. */
export interface ProductConfig {
  bounds: Record<string, [number, number]>
  defaults: Record<BuilderArchetype, Record<string, string | number | boolean>>
}

export function fetchProductConfig(signal?: AbortSignal): Promise<ProductConfig> {
  return getJson<ProductConfig>('/api/products/config', signal)
}

export interface ProductUnderlying {
  ticker: string
  name: string
  market: string | null
  inUniverse: boolean
  status: 'ok' | 'unavailable'
  currency: string | null
  sector: string | null
  initialLevel: number | null
  initialDate: string | null
  peg: number | null
  /** Volatilité 1 an (historique), en %. */
  vol252: number | null
  /** Action ou indice (spec product-builder). */
  kind: 'stock' | 'index'
  /** Dividende retenu, en % ; 0 s'il est inconnu. */
  dividendYield: number | null
  dividendSource: DividendSource | null
  upsidePct: number | null
}

/** Origine du dividende retenu : Yahoo (action), constituants (indice de l'application), saisi, ou inconnu (0 %). */
export type DividendSource = 'yahoo' | 'constituents' | 'override' | 'unknown'

export interface ScheduleRow {
  index: number
  month: number
  maturity: boolean
  autocallBarrierPct: number | null
  couponBarrierPct: number | null
}

export interface ProductTerms {
  archetype: BuilderArchetype
  basketMode: ProductBasketMode
  maturityMonths: number
  /** Nulle pour un mécanisme observé à l'échéance seulement (spec product-mechanisms). */
  observationFrequency: ProductFrequency | null
  autocallBarrierPct: number | null
  autocallStepDownPct: number | null
  autocallStepDownFrequency: StepDownFrequency | null
  couponBarrierPct: number | null
  memoryCoupon: boolean | null
  protectionBarrierPct: number | null
  barrierObservation: BarrierObservation | null
  couponRateAnnualPct: number | null
  capitalProtectionFloorPct: number | null
  capPct: number | null
  bonusLevelPct: number | null
  knockOutBarrierPct: number | null
  rebatePct: number | null
}

export interface RiskFreeRate {
  currency: string | null
  rate: number
  label: string
  note: string | null
}

export interface ProductPrice {
  underlyings: ProductUnderlying[]
  terms: ProductTerms
  schedule: ScheduleRow[]
  /** Raison d'un produit impossible à calculer. */
  error: string | null
  fairCouponPct: number | null
  /** Participation au pair : note à capital protégé, shark fin. */
  fairParticipationPct: number | null
  /** Prix juste en % du niveau initial : discount, bonus. */
  fairPricePct: number | null
  noFairValue: boolean
  valueAtCouponPct: number | null
  rate: RiskFreeRate | null
  provenance: Provenance | null
}

export function priceProduct(tickers: string[], params: ProductParams, signal?: AbortSignal): Promise<ProductPrice> {
  return postJson<ProductPrice>('/api/products/price', { tickers, params }, signal)
}

/** Apport de chaque valeur (spec basket-contribution) : le produit sans elle, sur les mêmes tirages. */
export interface ContributionResult {
  error: string | null
  measure: 'coupon' | 'participation' | 'price' | null
  fairPct: number | null
  lossProbability: number | null
  rows: { ticker: string; fairPct: number | null; lossProbability: number; negligible: boolean }[]
}

export function productContribution(tickers: string[], params: ProductParams,
  signal?: AbortSignal): Promise<ContributionResult> {
  return postJson<ContributionResult>('/api/products/contribution', { tickers, params }, signal)
}

// --- Diagnostic et Monte Carlo du produit (specs product-diagnosis, product-monte-carlo) ---------

/** Moyennes équipondérées du panier ; un dividende absent compte pour 0 %, un potentiel inconnu est écarté. */
export interface BasketSummary {
  count: number
  meanVol252: number | null
  /** Nulle pour une seule valeur. */
  meanCorrelation: number | null
  correlationMethod: 'daily' | 'weekly'
  correlationWindow: string
  meanDividendYield: number
  meanUpsidePct: number | null
  /** Nombre de valeurs de la moyenne du potentiel. */
  upsideCount: number
  /** Secteurs distincts ; un indice n'en a pas. */
  sectors: string[]
  indexCount: number
}

export interface AssetRisk {
  ticker: string
  /** Performance à l'échéance sous la protection, rappel ou non, en %. */
  belowProtectionProbability: number
  /** La moins performante à la fin de vie du produit, en %. */
  worstProbability: number
}

export interface WorstOfRisk {
  protectionBarrierPct: number
  assets: AssetRisk[]
  meanRisk: number
  worstBelowProtectionProbability: number
  lossProbability: number
}

/** Facteur de risque du profil : 0 faible, 1 modéré, 2 élevé (spec product-diagnosis). */
export interface RiskFactor {
  id: 'volatility' | 'correlation' | 'loss'
  value: number
  level: 0 | 1 | 2
}

export interface ProductProfile {
  label: 'prudent' | 'balanced' | 'aggressive'
  score: number
  factors: RiskFactor[]
}

export interface ProductDiagnosis {
  underlyings: ProductUnderlying[]
  terms: ProductTerms
  error: string | null
  profile: ProductProfile | null
  basket: BasketSummary | null
  riskWorstOf: WorstOfRisk | null
  stats: ProductStats | null
  rate: RiskFreeRate | null
  provenance: Provenance | null
}

export function diagnoseProduct(tickers: string[], params: ProductParams, signal?: AbortSignal): Promise<ProductDiagnosis> {
  return postJson<ProductDiagnosis>('/api/products/diagnosis', { tickers, params }, signal)
}

export const MONTE_CARLO_PATHS = [5000, 20000, 50000] as const
export type MonteCarloPaths = (typeof MONTE_CARLO_PATHS)[number]

export interface MonteCarloFigures {
  convergence: { paths: number; fairCouponPct: number | null }[]
  /** Classes de 5 points du total remboursé (non actualisé), en % du nominal. */
  histogram: { low: number; high: number; probability: number }[]
  belowNominalProbability: number
  /** Probabilité que le produit s'arrête à chaque observation (rappel ou échéance). */
  life: { index: number; month: number; probability: number }[]
  /** Niveau du panier en %, aux observations vécues : chaque trajectoire s'arrête à sa fin de vie. */
  sample: number[][]
}

export interface MonteCarloResult {
  terms: ProductTerms
  schedule: ScheduleRow[]
  error: string | null
  paths: number
  /** Durée du calcul, en secondes. */
  seconds: number | null
  stats: ProductStats | null
  figures: MonteCarloFigures | null
  provenance: Provenance | null
}

/** Matrice de sensibilité (spec product-sensitivity) : le paramètre cliqué en lignes, un axe au choix en colonnes. */
export type ProductAxis = 'protection_barrier_pct' | 'coupon_barrier_pct' | 'autocall_barrier_pct' | 'autocall_step_down_pct'
  | 'maturity_months' | 'capital_protection_floor_pct' | 'cap_pct' | 'bonus_level_pct' | 'knock_out_barrier_pct'
  | 'rebate_pct'
export type SensitivityColumn = ProductAxis | 'vol'

export interface SensitivityCell {
  fairPct: number | null // mesure au pair (coupon, participation, prix) ; nul : aucune, ou combinaison impossible
  lossProbability: number | null
  reason: string | null // motif d'une combinaison impossible
}

export interface ProductSensitivity {
  error: string | null
  grid: {
    row: ProductAxis
    column: SensitivityColumn
    rows: number[]
    columns: number[] // décalages en points pour la volatilité
    cells: SensitivityCell[][]
    productRow: number
    productColumn: number
  } | null
  provenance: Provenance | null
}

export function productSensitivity(tickers: string[], params: ProductParams, row: ProductAxis, column: SensitivityColumn,
  signal?: AbortSignal): Promise<ProductSensitivity> {
  return postJson<ProductSensitivity>('/api/products/sensitivity', { tickers, params, row, column }, signal)
}

/** Suggestions de sous-jacents à ajouter au panier (spec underlying-suggestions). */
export type SuggestionSort = 'correlation' | 'correlation_high' | 'peg' | 'upside'

export interface Suggestion {
  ticker: string
  name: string
  sector: string | null
  currency: string | null
  /** Moyenne des corrélations avec les sous-jacents du panier (6 mois). */
  correlation: number
  /** Volatilité historique annualisée sur la durée du produit, en % ; nulle si l'historique est plus court. */
  volPct: number | null
  peg: number | null
  upsidePct: number | null
  /** Indice pour un panier fait uniquement d'indices (change suggest-index-underlyings), action sinon. */
  kind: 'stock' | 'index'
}

export function fetchSuggestions(tickers: string[], maturityMonths: number, sort: SuggestionSort, solid: boolean,
  large: boolean, signal?: AbortSignal): Promise<{ suggestions: Suggestion[] }> {
  return postJson('/api/products/suggestions', { tickers, maturityMonths, sort, solid, large }, signal)
}

export function runMonteCarlo(tickers: string[], params: ProductParams, paths: MonteCarloPaths,
  signal?: AbortSignal): Promise<MonteCarloResult> {
  return postJson<MonteCarloResult>('/api/products/monte-carlo', { tickers, params, paths }, signal)
}

/** Backtest roulé (spec product-backtest) : un investissement relancé, mêmes termes, à chaque rappel ou échéance. */
export const BACKTEST_HORIZONS = [5, 10, 20, 'max'] as const
export type BacktestHorizon = (typeof BACKTEST_HORIZONS)[number]
export type RollOutcome = 'called' | 'matured' | 'loss' | 'running'

export interface Roll {
  launch: string
  outcome: RollOutcome
  observation: number | null
  end: string | null
  lifeYears: number | null
  totalPct: number | null
  value: number | null
  basketLevelPct: number | null
}

export interface BacktestSide {
  finalValue: number
  annualReturnPct: number
  maxDrawdownPct: number
}

/** Crise marquée sur le backtest : bornée à la fenêtre, avec les rolls en vie pendant la crise. */
export interface BacktestCrisis {
  name: string
  start: string
  end: string
  basketChangePct: number
  rolls: number
  losses: number
  worstTotalPct: number | null
  /** Du début de la crise à la fin du dernier roll touché ; `null` si un roll touché court encore. */
  productThroughPct: number | null
  basketThroughPct: number | null
}

export interface RolledBacktest {
  referencePct: number
  measure: 'coupon' | 'participation' | 'price'
  start: string
  end: string
  historyStart: string | null
  product: BacktestSide
  basket: BacktestSide
  rollsDone: number
  called: number
  matured: number
  losses: number
  worstLaunch: string
  worstTotalPct: number
  averageLifeYears: number
  crisisRolls: number
  crisisLosses: number
  crises: BacktestCrisis[]
  productCurve: { date: string; value: number }[]
  basketCurve: { date: string; value: number }[]
  rolls: Roll[]
}

export interface BacktestResponse {
  terms: ProductTerms
  error: string | null
  referenceSource: 'user' | 'fair' | null
  result: RolledBacktest | null
  provenance: Provenance | null
}

export function runBacktest(tickers: string[], params: ProductParams, horizon: BacktestHorizon,
  signal?: AbortSignal): Promise<BacktestResponse> {
  return postJson<BacktestResponse>('/api/products/backtest', { tickers, params, horizon }, signal)
}

export function backtestCommentary(tickers: string[], params: ProductParams, horizon: BacktestHorizon,
  signal?: AbortSignal): Promise<{ available: boolean; text: string | null }> {
  return postJson('/api/products/backtest/commentary', { tickers, params, horizon }, signal)
}

/** Optimiseur (spec product-optimizer) : objectif en une phrase, recherche sur grille du pricer. */
export type OptMetric = 'fair' | 'loss_probability' | 'early_recall_probability' | 'expected_life_years'

export interface OptConstraint {
  metric: OptMetric
  op: 'min' | 'max'
  value: number
}

export interface OptPoint {
  params: Partial<Record<ProductAxis, number>>
  fairPct: number | null
  lossProbability: number
  earlyRecallProbability: number | null
  expectedLifeYears: number
  violation: number
}

export interface OptimizeResponse {
  available: boolean
  reason: string | null
  understood: string | null
  unsupported: string[]
  metric: OptMetric | null
  direction: 'max' | 'min' | null
  axes: Partial<Record<ProductAxis, number[]>>
  constraints: OptConstraint[]
  error: string | null
  result: {
    current: OptPoint
    best: OptPoint
    met: boolean
    alternatives: OptPoint[]
    tried: number
    feasible: number
  } | null
}

export function optimizeProduct(tickers: string[], params: ProductParams, objective: string,
  signal?: AbortSignal): Promise<OptimizeResponse> {
  return postJson<OptimizeResponse>('/api/products/optimize', { tickers, params, objective }, signal)
}

/** Rapport PDF du produit (spec product-report) : le fichier et son nom, donné par le serveur. */
export interface ProductReportFile {
  blob: Blob
  fileName: string
}

/** Message d'une erreur du rapport : `detail` du serveur, chaîne ou liste de champs en cause. */
function reportError(detail: unknown, status: number): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail.map((d) => (d as { message?: string }).message).filter(Boolean)
    if (messages.length > 0) return messages.join(' ; ')
  }
  return `L'API a renvoyé une erreur (${status}).`
}

export async function fetchProductReport(tickers: string[], params: ProductParams, paths: number | null,
  horizon: BacktestHorizon = 10, signal?: AbortSignal): Promise<ProductReportFile> {
  let response: Response
  try {
    response = await fetch('/api/products/report', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tickers, params, ...(paths != null ? { paths } : {}), horizon }), signal,
    })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError("L'API ne répond pas.")
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null
    throw new ApiError(reportError(body?.detail, response.status), response.status)
  }
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const fileName = /filename="([^"]+)"/.exec(disposition)?.[1] ?? 'rapport.pdf'
  return { blob: await response.blob(), fileName }
}

// --- Market-wide News (spec market-news) ----------------------------------------

export type NewsCategory = 'macro' | 'equities' | 'rates' | 'commodities_fx' | 'corporate' | 'geopolitics'
export type ScoringMethod = 'jev' | 'deterministic'
export type NewsSentiment = 'bullish' | 'neutral' | 'bearish'

/** Cotation du jour d'une valeur liée à un article (couche légère de l'univers). */
export interface NewsTicker {
  ticker: string
  name: string
  currency: string | null
  lastClose: number | null
  dayChangePct: number | null
}

export interface MarketNewsItem {
  id: string
  title: string
  summary: string | null
  publisher: string | null
  publishedAt: string
  url: string
  category: NewsCategory
  importance: number
  scoringMethod: ScoringMethod
  whyItMatters: string | null
  relatedTickers: string[]
  sentiment: NewsSentiment
  tickers: NewsTicker[]
}

export interface MarketNewsStatus {
  lastRefreshedAt: string | null
  refreshing: boolean
}

export interface MarketNewsResponse extends MarketNewsStatus {
  totalCount: number
  matchCount: number
  items: MarketNewsItem[]
}

export function fetchMarketNews(
  params: { categories?: NewsCategory[]; minImportance?: number; limit?: number },
  signal?: AbortSignal,
): Promise<MarketNewsResponse> {
  const query = new URLSearchParams()
  for (const cat of params.categories ?? []) query.append('category', cat)
  if (params.minImportance != null) query.set('minImportance', String(params.minImportance))
  if (params.limit != null) query.set('limit', String(params.limit))
  const qs = query.toString()
  return getJson<MarketNewsResponse>(qs ? `/api/news?${qs}` : '/api/news', signal)
}

// --- Terminal (spec ai-terminal) ---------------------------------------------------

async function sendJson<T>(url: string, method: 'PATCH' | 'DELETE', body?: unknown): Promise<T | null> {
  let response: Response
  try {
    response = await fetch(url, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError("L'API ne répond pas.")
  }
  if (!response.ok) throw new ApiError(`L'API a renvoyé une erreur (${response.status}).`, response.status)
  return response.status === 204 ? null : ((await response.json()) as T)
}

export function fetchTerminalStatus(signal?: AbortSignal): Promise<TerminalStatus> {
  return getJson<TerminalStatus>('/api/terminal/status', signal)
}

export function fetchTerminalViews(signal?: AbortSignal): Promise<TerminalViewSummary[]> {
  return getJson<TerminalViewSummary[]>('/api/terminal/views', signal)
}

export function fetchTerminalView(id: string, signal?: AbortSignal): Promise<TerminalView> {
  return getJson<TerminalView>(`/api/terminal/views/${encodeURIComponent(id)}`, signal)
}

export function createTerminalView(view: TerminalViewInput): Promise<TerminalView> {
  return postJson<TerminalView>('/api/terminal/views', view)
}

export async function updateTerminalView(id: string, patch: Partial<TerminalViewInput>): Promise<TerminalView> {
  return (await sendJson<TerminalView>(`/api/terminal/views/${encodeURIComponent(id)}`, 'PATCH', patch))!
}

export async function deleteTerminalView(id: string): Promise<void> {
  await sendJson(`/api/terminal/views/${encodeURIComponent(id)}`, 'DELETE')
}

/** Bibliothèque des visuels des spécialistes (spec agent-visuals) : modèles intégrés et gardés. */
export function fetchVisualTemplates(signal?: AbortSignal): Promise<VisualTemplate[]> {
  return getJson<VisualTemplate[]>('/api/terminal/visuals/templates', signal)
}

/** Garde dans la bibliothèque un modèle créé à la volée. */
export function keepVisualTemplate(id: string): Promise<VisualTemplate> {
  return postJson<VisualTemplate>(`/api/terminal/visuals/templates/${encodeURIComponent(id)}/keep`, {})
}

export async function deleteVisualTemplate(id: string): Promise<void> {
  await sendJson(`/api/terminal/visuals/templates/${encodeURIComponent(id)}`, 'DELETE')
}

/** Un bloc `event: <type>\ndata: <json>` du flux ; `null` s'il est incomplet ou illisible. */
export function parseSseBlock(block: string): TerminalEvent | null {
  let type = ''
  const data: string[] = []
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith('event:')) type = line.slice(6).trim()
    else if (line.startsWith('data:')) data.push(line.slice(5).trimStart())
  }
  if (!type || data.length === 0) return null
  try {
    return { type, ...JSON.parse(data.join('\n')) } as TerminalEvent
  } catch {
    return null
  }
}

/**
 * Un tour du Terminal : `POST /api/terminal/stream`, puis chaque événement SSE transmis à `onEvent` dans l'ordre
 * d'arrivée. Se termine à la fin du flux ; `signal` l'interrompt (AbortError).
 */
export async function streamTerminal(
  request: TerminalStreamRequest, onEvent: (event: TerminalEvent) => void, signal?: AbortSignal,
): Promise<void> {
  let response: Response
  try {
    response = await fetch('/api/terminal/stream', {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(request), signal,
    })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError("L'API ne répond pas.")
  }
  if (!response.ok || !response.body) throw new ApiError(`L'API a renvoyé une erreur (${response.status}).`, response.status)
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    buffer += done ? decoder.decode() : decoder.decode(value, { stream: true })
    const blocks = buffer.split(/\r?\n\r?\n/)
    buffer = done ? '' : blocks.pop()!
    for (const block of blocks) {
      const event = parseSseBlock(block)
      if (event) onEvent(event)
    }
    if (done) return
  }
}
