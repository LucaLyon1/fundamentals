/** Outils de test du Terminal : flux SSE rejoué et cartes du catalogue GenUI. */
import type {
  DropScreenCard, FundamentalsTableCard, KpiStripCard, MacroContextCard, MentorCritiqueCard, TerminalEvent, TerminalStatus,
  ThesisSynthesisCard,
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
    type: 'ThesisSynthesisCard', id: 'analyst-asml', title: 'Synthèse Analyst', priority: 0.9, density: 'standard',
    pinned: false, epistemicKind: 'opinion', subjects: ['ASML'],
    provenance: { sources: ['ia:analyst'], asOf: '2026-12-02T09:31:00Z', stale: false },
    agent: 'analyst', headline: 'Croissance solide, valorisation exigeante', stance: 'bullish',
    points: ['Carnet de commandes record'], risks: ['Restrictions export Chine'],
    ...overrides,
  }
}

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
