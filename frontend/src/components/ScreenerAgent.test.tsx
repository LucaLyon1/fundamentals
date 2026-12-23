/** Agent du Screener (spec screener-agent) : phrase traduite, appliquée au constructeur ou en tableau d'indices. */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ScreenerAgentResult, ScreenerStock } from '../api'
import App from '../App'
import { MARKETS, mockApi, screenerBodies, screenerStock, serveScreener } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

const STOCKS = Array.from({ length: 6 }, (_, i) => screenerStock({
  ticker: `S${i}`, name: `Société ${i}`, market: i % 2 ? 'europe' : 'us', marketCapEur: 1e11 - i * 1e9, peg: 0.8 + i * 0.3,
  vol252: 30 - i,
}))
const plain = (text: string | null) => (text ?? '').replace(/[\u202f\u00a0]/g, ' ')

function agentReply(overrides: Partial<ScreenerAgentResult>): ScreenerAgentResult {
  return {
    available: true, reason: null, universe: 'stocks', understood: 'Valeurs européennes avec un PEG ≤ 1,5.',
    unsupported: [], query: null, indices: null, indexTotal: 0, indexMissing: [], ...overrides,
  }
}

function openScreener(reply: () => ScreenerAgentResult | Promise<ScreenerAgentResult>) {
  window.history.replaceState(null, '', '/screener')
  const fetchMock = mockApi({ '/api/markets': MARKETS, '/api/screener': serveScreener(STOCKS), '/api/screener/agent': reply })
  render(<App />)
  return fetchMock
}

const field = () => screen.getByRole('textbox', { name: 'Décrire un screen' })

describe('agent du Screener', () => {
  it('actions : critères, combinaison et tri remplacent ceux du constructeur', async () => {
    // Scénarios « Phrase envoyée », « PEG et région », « Demande ESG ».
    let finish: (r: ScreenerAgentResult) => void = () => {}
    const fetchMock = openScreener(() => new Promise((resolve) => { finish = resolve }))
    expect(await screen.findByRole('button', { name: 'Screener' })).toBeDisabled()
    await userEvent.type(field(), 'valeurs européennes avec un PEG sous 1,5, peu volatiles, bien notées ESG{Enter}')
    expect(screen.getByRole('button', { name: 'Traduction…' })).toBeDisabled()
    const body = JSON.parse(String(fetchMock.mock.calls.find((c) => c[0] === '/api/screener/agent')![1]!.body))
    expect(body.text).toBe('valeurs européennes avec un PEG sous 1,5, peu volatiles, bien notées ESG')
    finish(agentReply({
      unsupported: ['notation ESG'],
      query: { match: 'all', sort: 'vol252', order: 'asc', criteria: [
        { kind: 'list', field: 'market', values: ['europe'] }, { kind: 'range', metric: 'peg', max: 1.5 }] },
    }))
    expect(await screen.findByText('Valeurs européennes avec un PEG ≤ 1,5.')).toBeInTheDocument()
    expect(screen.getByText('notation ESG')).toBeInTheDocument()
    await waitFor(() => {
      const last = screenerBodies(fetchMock).at(-1)!
      expect(last.criteria).toEqual([{ kind: 'list', field: 'market', values: ['europe'] }, { kind: 'range', metric: 'peg', max: 1.5 }])
      expect([last.sort, last.order]).toEqual(['vol252', 'asc'])
    })
    const rows = within(screen.getByRole('region', { name: 'Critères' })).getAllByRole('combobox', { name: 'Indicateur' })
    expect(rows.map((r) => (r as HTMLSelectElement).value)).toEqual(['market', 'peg'])
  })

  it('indices : tableau des indices retenus, constructeur inchangé', async () => {
    // Scénarios « Indices peu volatils » et « Décompte ».
    const index = (ticker: string, name: string, vol252: number): ScreenerStock => screenerStock({
      ticker, name, market: 'europe', indices: [], sector: null, currency: 'EUR', vol252, perf1m: 1.2, perf3m: -2.5,
      fromHigh52w: -4.1, dividendYield: name === 'DAX' ? null : 3.1 })
    const fetchMock = openScreener(() => agentReply({
      universe: 'indices', understood: 'Indices européens avec une volatilité 1 an ≤ 18 %.', indexTotal: 17,
      indexMissing: ['IBEX 35'], indices: [index('^SSMI', 'SMI', 13.2), index('^GDAXI', 'DAX', 16.8)],
    }))
    await screen.findByRole('button', { name: 'Screener' })
    const before = screenerBodies(fetchMock).length
    await userEvent.type(field(), 'indices européens avec une volatilité 1 an sous 18 %{Enter}')
    const table = await screen.findByRole('region', { name: 'Indices' })
    expect(plain(within(table).getByText(/retenus sur/).textContent))
      .toBe('2 indices retenus sur 17 · écartés faute d’historique : IBEX 35')
    const rows = within(table).getAllByRole('row').slice(1) as HTMLTableRowElement[]
    expect(rows.map((r) => plain(r.cells[0].textContent))).toEqual(['SMI ^SSMI', 'DAX ^GDAXI'])
    expect(plain(rows[0].cells[3].textContent)).toBe('13,2 %')
    expect(rows[1].cells[7].textContent).toBe('—')
    expect(screenerBodies(fetchMock)).toHaveLength(before)
  })

  it('agent indisponible : la raison, constructeur inchangé', async () => {
    // Scénario « Clé absente ».
    const fetchMock = openScreener(() => agentReply({ available: false, reason: 'clé API Anthropic absente', universe: null }))
    await screen.findByRole('button', { name: 'Screener' })
    const before = screenerBodies(fetchMock).length
    await userEvent.type(field(), 'valeurs peu volatiles{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent('Agent IA indisponible : clé API Anthropic absente')
    expect(screenerBodies(fetchMock)).toHaveLength(before)
  })
})
