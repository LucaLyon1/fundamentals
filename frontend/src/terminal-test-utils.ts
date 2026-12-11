/** Outils de test du Terminal : flux SSE rejoué et cartes du catalogue GenUI. */
import productFixture from './__fixtures__/product.json'
import type {
  AgentVisualCard, BasketCard, BasketRow, DropScreenCard, FundamentalsTableCard, KpiStripCard, MacroContextCard, MentorCritiqueCard,
  PayoffDiagramCard, ProductSummaryCard, ResolvedVisual, ScenarioStressCard, TermSheetCard, TerminalEvent, TerminalStatus, ThesisSynthesisCard,
  VisualSpec,
} from './terminalTypes'

/** Événements encodés comme le backend : `event:` puis `data:` JSON, blocs séparés par une ligne vide. */
export function encodeSse(events: TerminalEvent[]): string {
  return events.map(({ type, ...data }) => `event: ${type}\ndata: ${JSON.stringify(data)}\n\n`).join('')
}

/** Réponse `text/event-stream` qui rejoue `events` d'un coup. */
export function sseResponse(events: TerminalEvent[]): Response {
  return new Response(encodeSse(events), { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
}

/** Flux piloté par le test : `push` envoie des événements, `close` termine le flux. */
export function controlledStream() {
  let controller!: ReadableStreamDefaultController<Uint8Array>
  const body = new ReadableStream<Uint8Array>({ start(c) { controller = c } })
  return {
    response: new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } }),
    push: (events: TerminalEvent[]) => controller.enqueue(new TextEncoder().encode(encodeSse(events))),
    close: () => controller.close(),
  }
}

export const READY: TerminalStatus = {
  anthropicConfigured: true, jevConfigured: true, ready: true,
  fastModel: 'claude-haiku-5-5', reasoningModel: 'claude-sonnet-5-5', jevModel: 'multilingual',
  systemOne: 'laya', layaUrl: 'http://127.0.0.1:8001',
}

export const MISSING_ANTHROPIC: TerminalStatus = { ...READY, anthropicConfigured: false, ready: false }
export const LAYA_DOWN: TerminalStatus = { ...READY, jevConfigured: false, ready: false }

const FACTS = { sources: ['yahoo:fiche', 'yahoo:cotation'], asOf: '2026-12-02T09:30:00Z', stale: false }

export function kpiCard(overrides: Partial<KpiStripCard> = {}): KpiStripCard {
  return {
    type: 'KpiStripCard', id: 'kpi-msft', title: 'Microsoft Corporation (MSFT)', priority: 1, density: 'compact',
    pinned: false, epistemicKind: 'facts', provenance: FACTS, subjects: ['MSFT'], ticker: 'MSFT',
    items: [
      { label: 'Cours', value: 512.4, format: 'money', currency: 'USD' },
      { label: 'Jour', value: -1.24, format: 'signedPct', currency: null },
      { label: 'P/E', value: 28.4, format: 'multiple', currency: null },
      { label: 'PEG', value: null, format: 'multiple', currency: null },
      { label: 'Capi.', value: 3.48e12, format: 'compactMoney', currency: 'EUR' },
    ],
    ...overrides,
  }
}

export function fundamentalsCard(overrides: Partial<FundamentalsTableCard> = {}): FundamentalsTableCard {
  return {
    type: 'FundamentalsTableCard', id: 'fundamentals-aapl', title: 'Fondamentaux', priority: 0.8, density: 'standard',
    pinned: false, epistemicKind: 'facts', provenance: FACTS, subjects: ['AAPL'],
    columns: ['marketCapEur', 'pe', 'forwardPe', 'peg', 'priceToBook', 'dividendYield', 'revenueGrowth', 'operatingMargin',
      'profitMargin', 'returnOnEquity', 'debtToEquity', 'upsidePct', 'consensus'],
    rows: [{
      ticker: 'AAPL', name: 'Apple Inc.', currency: 'USD', marketCapEur: 3.1e12, pe: 34.2, forwardPe: 29.8, peg: 2.4,
      priceToBook: 48.1, dividendYield: 0.45, revenueGrowth: 6.1, operatingMargin: 31.5, profitMargin: 24.3,
      returnOnEquity: 151.2, debtToEquity: 1.5, upsidePct: 4.2, recommendationLabel: 'buy',
    }],
    ...overrides,
  }
}

export function macroCard(overrides: Partial<MacroContextCard> = {}): MacroContextCard {
  return {
    type: 'MacroContextCard', id: 'macro-context', title: 'Contexte macro', priority: 0.7, density: 'standard',
    pinned: false, epistemicKind: 'facts', subjects: ['macro'],
    provenance: { sources: ['yahoo:macro', 'fred'], asOf: '2026-12-01T22:00:00Z', stale: false },
    items: [
      { id: 'us10y', label: 'Taux US 10 ans', kind: 'market', unit: 'rate', last: 4.12, change: -18, period: '2026-12-01', frequency: null },
      { id: 'fedfunds', label: 'Taux Fed', kind: 'economy', unit: 'percent', last: 3.75, change: -25, period: '2026-10-29', frequency: 'policy' },
    ],
    ...overrides,
  }
}

export function thesisCard(overrides: Partial<ThesisSynthesisCard> = {}): ThesisSynthesisCard {
  return {
    type: 'ThesisSynthesisCard', id: 'analyst-asml', title: 'Synthèse Financial Analyst', priority: 0.9, density: 'standard',
    pinned: false, epistemicKind: 'opinion', subjects: ['ASML'],
    provenance: { sources: ['ia:financial_analyst'], asOf: '2026-12-02T09:31:00Z', stale: false },
    agent: 'financial_analyst', headline: 'Croissance solide, valorisation exigeante', stance: 'bullish',
    points: ['Carnet de commandes record'], risks: ['Restrictions export Chine'],
    ...overrides,
  }
}

/** Carte d'opinion du Technical Analyst, avec ses rubriques. */
export function technicalOpinionCard(overrides: Partial<ThesisSynthesisCard> = {}): ThesisSynthesisCard {
  return thesisCard({
    id: 'technical-analyst-nvda', title: 'Synthèse Technical Analyst', subjects: ['NVDA'], agent: 'technical_analyst',
    provenance: { sources: ['ia:technical_analyst'], asOf: '2026-12-02T09:31:00Z', stale: false },
    headline: 'Tendance haussière intacte', stance: 'bullish', points: ['Cours au-dessus des moyennes 50 et 200'],
    risks: ['RSI proche de 70'],
    sections: [
      { label: 'Tendance', items: ['NVDA : haussière'] },
      { label: 'Niveaux clés', items: ['NVDA : support 120,50 USD, résistance 140,00 USD'] },
      { label: 'Invalidation', items: ['NVDA : clôture sous 112,00 USD'] },
    ],
    ...overrides,
  })
}

/** Carte de l'ancien Trader Mentor, telle qu'une vue sauvegardée la contient encore. */
export function mentorCard(overrides: Partial<MentorCritiqueCard> = {}): MentorCritiqueCard {
  return {
    type: 'MentorCritiqueCard', id: 'mentor-nvda', title: 'Critique du Trader Mentor', priority: 0.8, density: 'standard',
    pinned: false, epistemicKind: 'opinion', subjects: ['NVDA'],
    provenance: { sources: ['ia:trader_mentor'], asOf: '2026-12-02T09:31:00Z', stale: false },
    agent: 'trader_mentor', headline: 'Idée défendable, entrée à soigner', strengths: ['Tendance de fond intacte'],
    biases: ['Biais de récence après la hausse'], invalidationCriteria: ['Clôture sous la moyenne 200 jours'],
    riskReward: 'Asymétrie modeste au cours actuel.',
    ...overrides,
  }
}

export function dropScreenCard(overrides: Partial<DropScreenCard> = {}): DropScreenCard {
  const row = {
    sector: 'Technology', sectorMedian: -8.4, fromHigh52w: -41.2, revenueGrowth: 12.5, earningsGrowth: 30.1,
    operatingMargin: 28.4, pe: 31.2, forwardPe: 22.6, upsidePct: 38.5, recommendationLabel: 'buy' as const,
  }
  return {
    type: 'DropScreenCard', id: 'screen-drops', title: 'Baisses à fondamentaux intacts', priority: 1, density: 'expanded',
    pinned: false, epistemicKind: 'facts', provenance: FACTS, subjects: ['AMD', 'NVDA'], period: '3m',
    criteria: ['Baisse d’au moins 10 % sur 3 mois', 'Marge opérationnelle positive'], scopeCount: 542, matchCount: 82,
    columns: ['sector', 'perf', 'sectorMedian', 'fromHigh52w', 'revenueGrowth', 'earningsGrowth', 'operatingMargin', 'pe',
      'forwardPe', 'upsidePct', 'consensus'],
    rows: [
      { ...row, ticker: 'AMD', name: 'Advanced Micro Devices', perf: -31.4, inBasket: true },
      { ...row, ticker: 'NVDA', name: 'NVIDIA Corporation', perf: -24.0, inBasket: false },
    ],
    ...overrides,
  }
}

/** Ligne de panier complète, champs absents à `null` comme le JSON du backend. */
export function basketRow(overrides: Partial<BasketRow> = {}): BasketRow {
  return {
    ticker: 'ASML.AS', name: 'ASML Holding', market: 'europe', sector: 'Technology', currency: 'EUR',
    marketCapEur: 2.58e11, vol30: 31.4, vol90: 29.8, vol252: 34.1, verdict: 'solid',
    tests: [
      { id: 'revenue_growth', label: 'Croissance du chiffre d’affaires positive', status: 'pass' },
      { id: 'debt_to_equity', label: 'Dette / fonds propres < 1,5', status: 'unknown' },
    ],
    dividendYield: 0.9, nextEarningsDate: '2027-01-21',
    position: {
      allTimeHigh: 1021.8, allTimeHighDate: '2024-07-11', fromAllTimeHigh: -3.2, maxDrawdown1y: -28.4,
      maxDrawdown5y: -54.6, historyStart: null, range52w: 92.0, flags: ['near_high'],
    },
    ...overrides,
  }
}

export function basketCard(overrides: Partial<BasketCard> = {}): BasketCard {
  return {
    type: 'BasketCard', id: 'basket-asml-as-sap-de', title: 'Panier de 2 valeurs', priority: 1, density: 'expanded',
    pinned: false, epistemicKind: 'facts', provenance: FACTS, subjects: ['ASML.AS', 'SAP.DE'], basketId: 'basket-asml-as-sap-de',
    mode: 'named', criteria: [],
    aggregates: {
      count: 2, currencies: ['EUR'], multiCurrency: false, meanVol252: 31.0, basketVol252: 27.5, meanCorrelation: 0.62,
      leastCorrelated: { a: 'ASML.AS', b: 'SAP.DE', correlation: 0.62 }, mostCorrelated: { a: 'ASML.AS', b: 'SAP.DE', correlation: 0.62 },
      meanDividendYield: 0.0, nextEarnings: { ticker: 'SAP.DE', date: '2027-01-15' }, solidCount: 1, fragileCount: 1,
    },
    rows: [
      basketRow(),
      basketRow({ ticker: 'SAP.DE', name: 'SAP SE', marketCapEur: 2.21e11, vol30: 24.0, vol90: null, vol252: null,
        verdict: 'fragile', dividendYield: 0, nextEarningsDate: '2027-01-15',
        position: { allTimeHigh: null, allTimeHighDate: null, fromAllTimeHigh: null, maxDrawdown1y: null, maxDrawdown5y: null,
          historyStart: null, range52w: null, flags: [] } }),
    ],
    missingHistory: ['SAP.DE'],
    ...overrides,
  }
}

/** Spécification de visuel complète, champs absents à `null` comme le JSON du backend. */
export function visualSpec(overrides: Partial<VisualSpec> = {}): VisualSpec {
  return {
    kind: 'scatter', title: 'Croissance et valorisation', dataset: 'stocks', view: null,
    x: { field: 'revenueGrowth', label: null }, y: { field: 'forwardPe', label: null }, series: [], sense: null,
    references: [],
    quadrants: { x: 'median', y: 'median', labels: ['Cher et lent', 'Cher et rapide', 'Bon marché et lent', 'Bon marché et rapide'] },
    ...overrides,
  }
}

/** Visuel résolu : un quadrant de 5 valeurs par défaut. */
export function resolvedVisual(overrides: Partial<ResolvedVisual> = {}): ResolvedVisual {
  return {
    spec: visualSpec(), columns: ['Croissance CA', 'P/E prévisionnel'],
    points: [
      { label: 'AAPL', x: 6.1, y: 29.4 }, { label: 'MSFT', x: 14.2, y: 31.0 }, { label: 'NVDA', x: 62.0, y: 34.5 },
      { label: 'AMD', x: 18.0, y: 27.2 }, { label: 'ASML', x: 9.5, y: 30.1 },
    ],
    rows: [], series: [], steps: [], matrix: null, references: [], quadrantX: 14.2, quadrantY: 30.1, kpis: [], notes: [],
    currency: null, omitted: [], total: null,
    ...overrides,
  }
}

/** Visuel du Market Strategist (faits) ; `visual` remplace le quadrant par défaut. */
export function visualCard(overrides: Partial<AgentVisualCard> = {}): AgentVisualCard {
  return {
    type: 'AgentVisualCard', id: 'visual-ms-growth-value-aapl', title: 'Croissance et valorisation', priority: 0.5,
    density: 'standard', pinned: false, epistemicKind: 'facts', subjects: ['AAPL', 'MSFT', 'NVDA', 'AMD', 'ASML'],
    provenance: { sources: ['yahoo:fiche'], asOf: '2026-12-02T09:31:00Z', stale: false },
    agent: 'market_strategist', templateId: 'ms-growth-value', templateStatus: 'builtin', visual: resolvedVisual(),
    ...overrides,
  }
}

/** « Le produit en clair » du Phoenix de la fixture du backend : mêmes faits que sa term sheet. */
export function productSummaryCard(overrides: Partial<ProductSummaryCard> = {}): ProductSummaryCard {
  const { rate: _rate, notes: _notes, ...terms } = productFixture.phoenix[0] as unknown as TermSheetCard
  return {
    ...terms, type: 'ProductSummaryCard', id: `${terms.productId}-summary`, title: 'Le produit en clair',
    stats: { ...terms.stats, observations: [] }, lossExample: { performance: -50, redemption: 50, american: false },
    backtest: null, backtestNote: 'historique commun trop court pour le backtest',
    ...overrides,
  }
}

/** Remboursement à maturité du Phoenix de la fixture. */
export function payoffCard(overrides: Partial<PayoffDiagramCard> = {}): PayoffDiagramCard {
  return { ...(productFixture.phoenix[1] as unknown as PayoffDiagramCard), ...overrides }
}

/** Term sheet du Phoenix de la fixture. */
export function termSheetCard(overrides: Partial<TermSheetCard> = {}): TermSheetCard {
  return { ...(productFixture.phoenix[0] as unknown as TermSheetCard), ...overrides }
}

/** Scénarios de stress du Phoenix de la fixture. */
export function stressCard(overrides: Partial<ScenarioStressCard> = {}): ScenarioStressCard {
  return { ...(productFixture.phoenix[2] as unknown as ScenarioStressCard), ...overrides }
}
