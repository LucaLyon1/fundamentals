/** État du Terminal : application des événements du flux (fonction pure) et lecture du flux SSE. */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { parseSseBlock, streamTerminal } from './api'
import {
  basketCard, dropScreenCard, fundamentalsCard, kpiCard, macroCard, payoffCard, productSummaryCard, thesisCard, visualCard,
} from './terminal-test-utils'
import type { TerminalCard, TerminalEvent } from './terminalTypes'
import { applyEvent, EMPTY_TERMINAL, groupCards, newTurn, type TerminalState } from './useTerminal'

afterEach(() => vi.unstubAllGlobals())

const run = (state: TerminalState, events: TerminalEvent[]) => events.reduce(applyEvent, state)
const started = (state: TerminalState = EMPTY_TERMINAL): TerminalState => ({ ...state, turn: newTurn() })

describe('applyEvent', () => {
  it('les cartes du tour passent devant celles des tours précédents, dans leur ordre d’arrivée', () => {
    const before = { ...started(), cards: [macroCard()], turn: newTurn() }
    const after = run(before, [
      { type: 'card_ready', card: kpiCard() },
      { type: 'card_ready', card: fundamentalsCard() },
    ])
    expect(after.cards.map((c) => c.id)).toEqual(['kpi-msft', 'fundamentals-aapl', 'macro-context'])
    expect(after.turn!.cardIds).toEqual(['kpi-msft', 'fundamentals-aapl'])
  })

  it('groupes du canvas : tableaux, opinions puis faits du tour, épinglées, puis tours précédents', () => {
    const cards = [kpiCard(), thesisCard(), macroCard({ pinned: true }), fundamentalsCard()]
    const ids = (g: ReturnType<typeof groupCards>) => Object.fromEntries(
      Object.entries(g).map(([k, list]) => [k, list.map((c: { id: string }) => c.id)]))
    expect(ids(groupCards(cards, ['kpi-msft', 'analyst-asml']))).toEqual({
      stocks: [], product: [], opinion: ['analyst-asml'], facts: ['kpi-msft'], pinned: ['macro-context'],
      earlier: ['fundamentals-aapl'],
    })
    // Le tableau de valeurs du tour passe en tête ; épinglé et venu d'un tour précédent, il reste dans « Épinglées ».
    expect(ids(groupCards(cards, ['kpi-msft', 'fundamentals-aapl'])).stocks).toEqual(['fundamentals-aapl'])
    const pinnedTable = fundamentalsCard({ pinned: true })
    expect(ids(groupCards([kpiCard(), pinnedTable], ['kpi-msft']))).toMatchObject({ stocks: [], pinned: ['fundamentals-aapl'] })
    // Une épinglée renvoyée par le tour reste avec les cartes du tour.
    expect(groupCards(cards, ['macro-context']).facts.map((c) => c.id)).toEqual(['macro-context'])
    // Sans tour (vue rouverte), les non épinglées sont les cartes actuelles.
    expect(ids(groupCards(cards, null))).toEqual({
      stocks: ['fundamentals-aapl'], product: [], opinion: ['analyst-asml'], facts: ['kpi-msft'],
      pinned: ['macro-context'], earlier: [],
    })
  })

  it('groupe « Produit » : le produit en clair puis son payoff ; les détails restent des faits', () => {
    const stress = { ...payoffCard(), id: 'product-x-stress', type: 'ScenarioStressCard' } as unknown as TerminalCard
    const cards = [thesisCard(), payoffCard(), stress, productSummaryCard()]
    const groups = groupCards(cards, null)
    expect(groups.product.map((c) => c.type)).toEqual(['ProductSummaryCard', 'PayoffDiagramCard'])
    expect(groups.facts.map((c) => c.id)).toEqual(['product-x-stress'])
  })

  it('groupe « Valeurs » : screening, panier, puis fondamentaux, quel que soit l’ordre d’arrivée', () => {
    const cards = [fundamentalsCard(), kpiCard(), basketCard(), dropScreenCard()]
    expect(groupCards(cards, null).stocks.map((c) => c.type)).toEqual(['DropScreenCard', 'BasketCard', 'FundamentalsTableCard'])
  })

  it('un tour de modification garde les cartes du tour précédent comme cartes actuelles', () => {
    const state = { ...EMPTY_TERMINAL, cards: [kpiCard(), macroCard()], turn: newTurn(['kpi-msft', 'macro-context']) }
    const after = run(state, [
      { type: 'routing', stage: 'decided', intent: 'canvas_edit', agents: [], tickers: [], fetch: false },
      { type: 'card_ready', card: macroCard({ title: 'Contexte macro modifié' }) },
    ])
    expect(after.turn!.cardIds).toEqual(['kpi-msft', 'macro-context'])
    expect(after.cards.map((c) => c.title)).toEqual(['Microsoft Corporation (MSFT)', 'Contexte macro modifié'])
  })

  it('une carte remplacée garde son épinglage', () => {
    const state = { ...started(), cards: [macroCard({ pinned: true })] }
    const after = applyEvent(state, { type: 'card_ready', card: macroCard({ title: 'Contexte macro mis à jour' }) })
    expect(after.cards).toHaveLength(1)
    expect(after.cards[0]).toMatchObject({ title: 'Contexte macro mis à jour', pinned: true })
  })

  it('une carte élaguée passe en transition, une seule fois', () => {
    const state = { ...started(), cards: [kpiCard()] }
    const after = run(state, [{ type: 'card_pruned', cardId: 'kpi-msft' }, { type: 'card_pruned', cardId: 'kpi-msft' }])
    expect(after.pruning).toEqual(['kpi-msft'])
    expect(after.cards).toHaveLength(1)
  })

  it('les fragments de réponse forment un seul message de l’assistant', () => {
    const after = run(started({ ...EMPTY_TERMINAL, messages: [{ role: 'user', content: 'Q' }] }), [
      { type: 'message_delta', text: 'Bon' },
      { type: 'message_delta', text: 'jour.' },
      { type: 'done', intent: 'general', agents: [], cardIds: [] },
    ])
    expect(after.messages).toEqual([{ role: 'user', content: 'Q' }, { role: 'assistant', content: 'Bonjour.' }])
    expect(after.turn).toMatchObject({ running: false, stage: 'done' })
  })

  it('télémétrie : routage, données, agents et sélection', () => {
    const after = run(started(), [
      { type: 'routing', stage: 'decided', intent: 'macro', agents: ['market_strategist'], tickers: [], fetch: true },
      { type: 'data_fetching', key: 'financials:AAPL', label: 'États financiers AAPL', status: 'started' },
      { type: 'data_fetching', key: 'financials:AAPL', label: 'États financiers AAPL', status: 'done' },
      { type: 'agent_started', agent: 'market_strategist', label: 'Market Strategist' },
      { type: 'agent_completed', agent: 'market_strategist', label: 'Market Strategist', ok: false, error: 'Délai dépassé', seconds: 30 },
      { type: 'ui_selecting', candidates: 4 },
    ])
    expect(after.turn).toMatchObject({
      stage: 'ui', intent: 'macro', candidates: 4,
      fetches: [{ key: 'financials:AAPL', status: 'done' }],
      agents: [{ agent: 'market_strategist', status: 'failed', error: 'Délai dépassé', seconds: 30 }],
    })
  })

  it('erreur : le tour s’arrête à l’étape atteinte avec le message', () => {
    const after = run(started(), [{ type: 'error', message: 'Variable ANTHROPIC_API_KEY manquante', variable: 'ANTHROPIC_API_KEY' }])
    expect(after.turn).toMatchObject({
      running: false, stage: 'routing', error: { message: 'Variable ANTHROPIC_API_KEY manquante', variable: 'ANTHROPIC_API_KEY' },
    })
  })

  it('visuel en construction : remplacé par la carte du même identifiant', () => {
    const building: TerminalEvent = { type: 'visual_building', buildId: 'visual-ms-new', agent: 'market_strategist', label: 'Market Strategist' }
    const waiting = run(started(), [building])
    expect(waiting.turn?.building).toEqual([{ buildId: 'visual-ms-new', agent: 'market_strategist', label: 'Market Strategist' }])
    const built = run(waiting, [{ type: 'card_ready', card: visualCard({ id: 'visual-ms-new', templateStatus: 'draft' }) }])
    expect(built.turn?.building).toEqual([])
    expect(built.cards.map((c) => c.id)).toEqual(['visual-ms-new'])
  })

  it('visuel en échec : la carte de chargement est retirée, sans carte', () => {
    const after = run(started(), [
      { type: 'visual_building', buildId: 'visual-ms-new', agent: 'market_strategist', label: 'Market Strategist' },
      { type: 'visual_failed', buildId: 'visual-ms-new', agent: 'market_strategist', message: 'spécification refusée deux fois' },
    ])
    expect(after.turn?.building).toEqual([])
    expect(after.cards).toEqual([])
  })
})

describe('flux SSE', () => {
  it('lit un bloc `event` / `data`', () => {
    expect(parseSseBlock('event: card_pruned\ndata: {"cardId": "kpi-aapl"}')).toEqual({ type: 'card_pruned', cardId: 'kpi-aapl' })
    expect(parseSseBlock('data: {}')).toBeNull()
    expect(parseSseBlock('event: done\ndata: {incomplet')).toBeNull()
  })

  it('réassemble les blocs coupés entre deux morceaux du flux', async () => {
    const chunks = ['event: message_delta\ndata: {"te', 'xt": "Bon"}\n\nevent: message_delta\ndata: {"text": "jour"}\n', '\n']
    const body = new ReadableStream<Uint8Array>({
      start(c) {
        for (const chunk of chunks) c.enqueue(new TextEncoder().encode(chunk))
        c.close()
      },
    })
    vi.stubGlobal('fetch', vi.fn(async () => new Response(body)))
    const events: TerminalEvent[] = []
    await streamTerminal({ prompt: 'x', history: [], cards: [], context: null }, (e) => events.push(e))
    expect(events).toEqual([{ type: 'message_delta', text: 'Bon' }, { type: 'message_delta', text: 'jour' }])
  })

  it('réponse en erreur : ApiError avec le statut', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 422 })))
    await expect(streamTerminal({ prompt: '', history: [], cards: [], context: null }, () => {}))
      .rejects.toMatchObject({ status: 422 })
  })
})
