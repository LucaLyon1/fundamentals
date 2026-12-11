/**
 * Terminal en pause (spec ai-terminal) : l'application n'y mène plus, mais le Terminal reste testé,
 * rendu directement avec sa barre d'état, comme il l'était dans son onglet.
 */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../../App'
import { useTerminal } from '../../useTerminal'
import { TopBar } from '../TopBar'
import { TerminalPage } from './TerminalPage'
import macro from '../../__fixtures__/macro.json'
import type { MarketNewsResponse } from '../../api'
import { MARKETS, mockApi, screenerStock, serveScreener, stock, stockPage } from '../../test-utils'
import {
  controlledStream, fundamentalsCard, kpiCard, macroCard, technicalOpinionCard, LAYA_DOWN, MISSING_ANTHROPIC, READY, sseResponse,
} from '../../terminal-test-utils'
import type { TerminalEvent, TerminalStatus, TerminalStreamRequest, TerminalView } from '../../terminalTypes'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

interface Server {
  status?: TerminalStatus
  /** Réponses successives de `POST /api/terminal/stream`. */
  streams?: Response[]
  extra?: Record<string, unknown>
}

/** Le Terminal tel que son onglet le montrait : barre d'état des moteurs, puis fil et canvas. */
function TerminalHarness() {
  const terminal = useTerminal(true)
  const noop = () => {}
  return (
    <>
      <TopBar markets={null} market={null} index={null} data={null} error={null}
        onMarketChange={noop} onIndexChange={noop} onRetry={noop}
        terminal={{ status: terminal.status, viewTitle: terminal.view?.title ?? null }} />
      <TerminalPage terminal={terminal} />
    </>
  )
}

function openTerminal({ status = READY, streams = [], extra = {} }: Server = {}) {
  const requests: TerminalStreamRequest[] = []
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    '/api/terminal/status': status,
    '/api/terminal/stream': (_url: string, init?: RequestInit) => {
      requests.push(JSON.parse(String(init?.body)) as TerminalStreamRequest)
      return streams.shift() ?? sseResponse([])
    },
    ...extra,
  })
  render(<TerminalHarness />)
  return { fetchMock, requests }
}

const prompt = () => screen.getByRole('textbox', { name: 'Demande au Terminal' })
const canvas = () => screen.getByRole('region', { name: 'Canvas' })
const pipeline = () => screen.getByRole('list', { name: 'Avancement du tour' })
const step = (label: string) => within(pipeline()).getByText(label).closest('li')!

async function ask(text: string) {
  await userEvent.type(prompt(), text)
  await userEvent.click(screen.getByRole('button', { name: 'Envoyer' }))
}

const MULTI_AGENT_TURN: TerminalEvent[] = [
  { type: 'routing', stage: 'started' },
  { type: 'routing', stage: 'decided', intent: 'comparison', agents: ['financial_analyst', 'market_strategist', 'technical_analyst'], tickers: ['NVDA', 'AMD'], fetch: false },
  { type: 'agent_started', agent: 'financial_analyst', label: 'Financial Analyst' },
  { type: 'agent_started', agent: 'market_strategist', label: 'Market Strategist' },
  { type: 'agent_started', agent: 'technical_analyst', label: 'Technical Analyst' },
]
const MULTI_AGENT_END: TerminalEvent[] = [
  { type: 'agent_completed', agent: 'financial_analyst', label: 'Financial Analyst', ok: true, error: null, seconds: 4.2 },
  { type: 'agent_completed', agent: 'market_strategist', label: 'Market Strategist', ok: true, error: null, seconds: 3.1 },
  { type: 'agent_completed', agent: 'technical_analyst', label: 'Technical Analyst', ok: true, error: null, seconds: 5 },
  { type: 'ui_selecting', candidates: 7 },
  { type: 'card_ready', card: kpiCard() },
  { type: 'card_ready', card: macroCard() },
  { type: 'card_ready', card: technicalOpinionCard() },
  { type: 'message_delta', text: 'NVDA reste plus cher ' },
  { type: 'message_delta', text: 'que AMD.' },
  { type: 'done', intent: 'comparison', agents: ['financial_analyst', 'market_strategist', 'technical_analyst'], cardIds: ['kpi-msft', 'macro-context', 'technical-analyst-nvda'] },
]

describe('Terminal', () => {
  it('ouverture : sélecteurs masqués, moteurs prêts, canvas vide', async () => {
    openTerminal()
    await waitFor(() => expect(screen.getByText('Laya · Claude prêts')).toBeInTheDocument())
    expect(screen.queryByRole('combobox', { name: 'Marché' })).not.toBeInTheDocument()
    const suggestions = screen.getByRole('region', { name: 'Suggestions' })
    expect(within(suggestions).getAllByRole('button').length).toBeGreaterThan(0)
    expect(prompt()).toHaveValue('')
  })

  it('clé manquante : la barre la nomme, puis le flux renvoie une erreur explicite', async () => {
    openTerminal({
      status: MISSING_ANTHROPIC,
      streams: [sseResponse([{
        type: 'error', variable: 'ANTHROPIC_API_KEY',
        message: 'Variable ANTHROPIC_API_KEY manquante : ajoutez-la dans backend/.env puis relancez le serveur.',
      }])],
    })
    await waitFor(() => expect(screen.getByText('Clé manquante : ANTHROPIC_API_KEY')).toBeInTheDocument())
    await ask('Analyse AAPL')
    expect(await screen.findByRole('alert')).toHaveTextContent('Variable ANTHROPIC_API_KEY manquante')
    expect(step('Routage Laya')).toHaveClass('failed')
  })

  it('Laya injoignable : la barre et l’avis le disent, « Revérifier » relit l’état', async () => {
    const statuses = [LAYA_DOWN, READY]
    openTerminal({ extra: { '/api/terminal/status': () => statuses.shift() ?? READY } })
    await waitFor(() => expect(screen.getByText('Laya injoignable')).toBeInTheDocument())
    expect(screen.getByRole('status')).toHaveTextContent('Laya ne répond pas à http://127.0.0.1:8001 : lancez laya-serve')
    await userEvent.click(screen.getByRole('button', { name: 'Revérifier' }))
    await waitFor(() => expect(screen.getByText('Laya · Claude prêts')).toBeInTheDocument())
  })

  it('tour multi-agents : télémétrie et squelettes avant les cartes, puis cartes, badges et réponse', async () => {
    const stream = controlledStream()
    const { requests } = openTerminal({ streams: [stream.response] })
    await ask('Compare NVDA et AMD compte tenu des taux US et critique mon idée d’achat sur NVDA')

    act(() => stream.push(MULTI_AGENT_TURN))
    await waitFor(() => expect(step('Agents')).toHaveClass('active'))
    expect(step('Routage Laya')).toHaveClass('done')
    expect(step('Routage Laya')).toHaveTextContent('Comparaison · NVDA · AMD')
    expect(step('Agents')).toHaveTextContent('Financial Analyst… · Market Strategist… · Technical Analyst…')
    expect(canvas()).toHaveAttribute('aria-busy', 'true')
    expect(canvas().querySelectorAll('.term-card-skeleton')).toHaveLength(3)
    expect(screen.getByRole('button', { name: 'Arrêter' })).toBeInTheDocument()

    act(() => {
      stream.push(MULTI_AGENT_END)
      stream.close()
    })
    await waitFor(() => expect(within(canvas()).getAllByRole('article')).toHaveLength(3))
    expect(canvas()).toHaveAttribute('aria-busy', 'false')
    // Tour terminé : la télémétrie se replie en une ligne sous la réponse.
    expect(screen.queryByRole('list', { name: 'Avancement du tour' })).not.toBeInTheDocument()
    const answer = screen.getByRole('region', { name: 'Réponse' })
    expect(within(answer).getByText('NVDA reste plus cher que AMD.')).toBeInTheDocument()
    expect(within(answer).getByText('Laya : Comparaison (NVDA, AMD) · Cache local · Financial Analyst 4,2 s'
      + ' · Market Strategist 3,1 s · Technical Analyst 5,0 s · 3 cartes retenues sur 7')).toBeInTheDocument()
    // Canvas groupé : l'opinion IA d'abord, puis les faits vérifiés.
    expect(within(canvas()).getAllByRole('heading', { level: 2 }).map((h) => h.textContent))
      .toEqual(['Synthèse IA 1', 'Données vérifiées 2'])
    // Placement : l'opinion seule dans son groupe prend toute la largeur ; les deux faits se partagent la ligne.
    const span = (title: string) => within(canvas()).getByRole('heading', { name: title }).closest('article')!
      .style.getPropertyValue('--span-wide')
    expect(span('Synthèse Technical Analyst')).toBe('12')
    expect(Number(span('Microsoft Corporation (MSFT)')) + Number(span('Contexte macro'))).toBe(12)
    expect(within(canvas()).getAllByText('Faits vérifiés')).toHaveLength(2)
    expect(within(canvas()).getByText('Opinion IA · Technical Analyst · Expérimental')).toBeInTheDocument()
    // Le dernier échange n'est pas répété dans le fil de gauche.
    expect(within(screen.getByRole('complementary', { name: 'Conversation' })).queryByText('NVDA reste plus cher que AMD.'))
      .not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Envoyer' })).toBeInTheDocument()

    expect(requests[0]).toEqual({
      prompt: 'Compare NVDA et AMD compte tenu des taux US et critique mon idée d’achat sur NVDA',
      history: [], cards: [], context: null,
    })
  })

  it('élagage : la carte épinglée reste, la carte non épinglée hors sujet est retirée', async () => {
    const { requests } = openTerminal({
      streams: [
        sseResponse([
          { type: 'card_ready', card: macroCard() },
          { type: 'card_ready', card: fundamentalsCard() },
          { type: 'message_delta', text: 'Voici AAPL.' },
          { type: 'done', intent: 'stock_analysis', agents: [], cardIds: ['macro-context', 'fundamentals-aapl'] },
        ]),
        sseResponse([
          { type: 'routing', stage: 'started' },
          { type: 'card_pruned', cardId: 'fundamentals-aapl' },
          { type: 'card_ready', card: kpiCard({ id: 'kpi-asml', title: 'ASML Holding (ASML)', subjects: ['ASML'] }) },
          { type: 'done', intent: 'stock_analysis', agents: [], cardIds: ['kpi-asml'] },
        ]),
      ],
    })
    await ask('Analyse AAPL')
    await waitFor(() => expect(within(canvas()).getAllByRole('article')).toHaveLength(2))
    await userEvent.click(screen.getByRole('button', { name: 'Épingler « Contexte macro »' }))
    expect(screen.getByRole('button', { name: 'Épingler « Contexte macro »' })).toHaveAttribute('aria-pressed', 'true')

    await ask('Analyse maintenant ASML et sa croissance')
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Fondamentaux' })).not.toBeInTheDocument())
    const titles = within(canvas()).getAllByRole('heading').map((h) => h.textContent)
    expect(titles).toEqual(['Données vérifiées 1', 'ASML Holding (ASML)', 'Épinglées 1', 'Contexte macro'])
    // Le premier échange passe dans le fil de gauche, le second est la réponse en tête.
    expect(within(screen.getByRole('complementary', { name: 'Conversation' })).getByText('Voici AAPL.')).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Réponse' })).getByText('Analyse maintenant ASML et sa croissance'))
      .toBeInTheDocument()

    expect(requests[1].history).toEqual([
      { role: 'user', content: 'Analyse AAPL' },
      { role: 'assistant', content: 'Voici AAPL.' },
    ])
    expect(requests[1].cards).toEqual([
      { id: 'macro-context', type: 'MacroContextCard', title: 'Contexte macro', pinned: true, subjects: ['macro'],
        content: { ...macroCard(), pinned: true } },
      // La carte entière part avec la demande : le serveur peut la modifier sur place.
      { id: 'fundamentals-aapl', type: 'FundamentalsTableCard', title: 'Fondamentaux', pinned: false, subjects: ['AAPL'],
        content: fundamentalsCard() },
    ])
  })

  it('une carte hors catalogue n’est jamais rendue', async () => {
    openTerminal({
      streams: [sseResponse([
        { type: 'card_ready', card: { ...kpiCard(), type: 'HtmlCard' } as never },
        { type: 'card_ready', card: macroCard() },
        { type: 'done', intent: 'macro', agents: [], cardIds: ['macro-context'] },
      ])],
    })
    await ask('Contexte macro')
    await waitFor(() => expect(within(canvas()).getAllByRole('article')).toHaveLength(1))
    expect(within(canvas()).getByRole('heading', { level: 3 })).toHaveTextContent('Contexte macro')
  })

  it('vues sauvegardées : sauvegarde du canvas, nouveau canvas, puis réouverture exacte', async () => {
    const saved: TerminalView = {
      id: 'abc123', title: 'Thèse Semis EU', createdAt: '2026-12-02T10:00:00Z', updatedAt: '2026-12-02T10:00:00Z',
      messages: [{ role: 'user', content: 'Semis EU' }, { role: 'assistant', content: 'ASML en tête.' }],
      cards: [{ ...macroCard(), pinned: true }],
    }
    const posts: unknown[] = []
    openTerminal({
      streams: [sseResponse([
        { type: 'card_ready', card: macroCard() },
        { type: 'message_delta', text: 'ASML en tête.' },
        { type: 'done', intent: 'macro', agents: [], cardIds: ['macro-context'] },
      ])],
      extra: {
        '/api/terminal/views': (_url: string, init?: RequestInit) => {
          if (init?.method === 'POST') {
            posts.push(JSON.parse(String(init.body)))
            return saved
          }
          return posts.length > 0 ? [saved] : []
        },
        '/api/terminal/views/abc123': saved,
      },
    })
    await ask('Semis EU')
    await waitFor(() => expect(within(canvas()).getAllByRole('article')).toHaveLength(1))

    await userEvent.click(screen.getByRole('button', { name: 'Vues' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sauvegarder le canvas' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Titre de la vue' }), 'Thèse Semis EU')
    await userEvent.click(screen.getByRole('button', { name: 'Sauvegarder' }))
    await waitFor(() => expect(screen.getByText('Vue « Thèse Semis EU »', { selector: '.topbar-status span' })).toBeInTheDocument())
    expect(posts[0]).toEqual({
      title: 'Thèse Semis EU',
      messages: [{ role: 'user', content: 'Semis EU' }, { role: 'assistant', content: 'ASML en tête.' }],
      cards: [macroCard()],
    })

    await userEvent.click(screen.getByRole('button', { name: 'Nouveau canvas' }))
    expect(screen.getByRole('region', { name: 'Suggestions' })).toBeInTheDocument()
    expect(screen.queryByText('ASML en tête.')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Vues' }))
    await userEvent.click(await screen.findByRole('button', { name: /^Thèse Semis EU/ }))
    await waitFor(() => expect(screen.getByText('ASML en tête.')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Épingler « Contexte macro »' })).toHaveAttribute('aria-pressed', 'true')
  })

})

describe('Terminal en pause', () => {
  it.each([
    { from: '/valeur/NVDA', button: 'Analyser dans Terminal' },
    { from: '/macro', button: 'Interpréter le régime macro' },
    { from: '/screener', button: 'Analyser la sélection dans Terminal' },
    { from: '/news', button: 'Analyze in Terminal' },
  ])('$from : pas de bouton « $button », aucune requête au Terminal', async ({ from, button }) => {
    const news: MarketNewsResponse = {
      lastRefreshedAt: '2026-12-02T10:15:00Z', refreshing: false, totalCount: 1, matchCount: 1,
      items: [{
        id: 'n1', title: 'Nvidia beats estimates', summary: null, publisher: 'Reuters', publishedAt: '2026-12-02T10:00:00Z',
        url: 'https://example.com/n1', category: 'corporate', importance: 4, scoringMethod: 'jev', whyItMatters: null,
        relatedTickers: ['NVDA'], sentiment: 'bullish', tickers: [],
      }],
    }
    const stocks = Array.from({ length: 8 }, (_, i) => screenerStock({ ticker: `AAA${i}`, name: `Alpha ${i}`, marketCapEur: 1e12 - i }))
    const page = stockPage({ stock: stock({ ticker: 'NVDA', name: 'NVIDIA Corporation' }) })
    window.history.replaceState(null, '', from)
    const fetchMock = mockApi({
      '/api/markets': MARKETS, '/api/macro': macro, '/api/screener': serveScreener(stocks), '/api/news': news,
      '/api/stocks/NVDA': page,
    })
    render(<App />)
    // Page chargée : son contenu propre est affiché.
    await screen.findAllByText(from === '/valeur/NVDA' ? 'NVIDIA Corporation' : from === '/news' ? 'Nvidia beats estimates'
      : from === '/screener' ? 'Alpha 0' : 'CAPE de Shiller', { exact: false }, { timeout: 3000 })
    expect(screen.queryByRole('button', { name: button })).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.some((c) => String(c[0]).startsWith('/api/terminal'))).toBe(false)
  })
})
