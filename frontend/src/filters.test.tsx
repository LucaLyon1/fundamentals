/** Recherche et filtres dans l'écran complet (spec index-filters, screener-table « Affichage par pages de 20 »). */
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { MARKETS, mockApi, serveIndex, stock, stockPage } from './test-utils'

const SP100 = '/api/markets/us/indices/sp100/stocks'
const NQ100 = '/api/markets/us/indices/nasdaq100/stocks'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

// 101 valeurs : les 12 premières en Technology, une sur deux à Buy, le reste à Hold.
const SP100_STOCKS = Array.from({ length: 101 }, (_, i) => stock({
  ticker: i === 0 ? 'MSFT' : `T${i}`, name: i === 0 ? 'Microsoft Corporation' : `Société ${i}`,
  marketCap: 1e12 - i, sector: i < 12 ? 'Technology' : 'Healthcare',
  recommendationLabel: i % 2 === 0 ? 'buy' : 'hold',
}))

function open(extra: Record<string, unknown> = {}) {
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    [SP100]: serveIndex('us', 'sp100', SP100_STOCKS),
    [NQ100]: serveIndex('us', 'nasdaq100', SP100_STOCKS.slice(0, 30)),
    ...extra,
  })
  render(<App />)
  return fetchMock
}

const lastCall = (fetchMock: ReturnType<typeof mockApi>, path: string) =>
  new URL(fetchMock.mock.calls.map((c) => c[0] as string).filter((u) => u.startsWith(path)).at(-1)!, 'http://test').searchParams
const search = () => screen.getByRole('searchbox', { name: 'Rechercher une société ou un ticker' }) as HTMLInputElement
// Dans la barre : le tableau a aussi des en-têtes « Secteur » et « Consensus ».
const trigger = (menu: string) =>
  within(screen.getByRole('region', { name: 'Recherche et filtres' })).getByRole('button', { name: new RegExp(`^${menu}`) })

async function check(menu: 'Secteur' | 'Consensus', name: string) {
  await userEvent.click(trigger(menu))
  await userEvent.click(within(screen.getByRole('group', { name: menu })).getByLabelText(new RegExp(`^${name}`)))
  await userEvent.keyboard('{Escape}')
}

describe('filtres dans l’écran', () => {
  it('la barre est entre la synthèse et le tableau', async () => {
    open()
    const table = await screen.findByRole('table')
    const bar = screen.getByRole('region', { name: 'Recherche et filtres' })
    const summary = screen.getByRole('region', { name: 'Synthèse de l’indice' })
    expect(summary.compareDocumentPosition(bar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(bar.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('liste filtrée : « 12 sur 12 », sans bouton « Afficher 20 de plus »', async () => {
    open()
    await screen.findByRole('table')
    await check('Secteur', 'Technology')
    await waitFor(() => expect(screen.getByText('12 sur 12')).toBeInTheDocument())
    expect(screen.getByText('12 valeurs sur 101')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Afficher 20 de plus' })).toBeNull()
  })

  it('changement d’indice : les filtres sont conservés', async () => {
    const fetchMock = open()
    await screen.findByRole('table')
    await check('Consensus', 'Buy')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'nasdaq100')
    await waitFor(() => expect(lastCall(fetchMock, NQ100).getAll('consensus')).toEqual(['buy']))
    expect(trigger('Consensus')).toHaveTextContent('Consensus : Buy')
    await waitFor(() => expect(screen.getByText('15 valeurs sur 30')).toBeInTheDocument())
  })

  it('retour depuis une valeur : la recherche est conservée', async () => {
    const fetchMock = open({ '/api/stocks/MSFT': stockPage({ stock: SP100_STOCKS[0] }) })
    await screen.findByRole('table')
    fireEvent.change(search(), { target: { value: 'micro' } })
    await waitFor(() => expect(lastCall(fetchMock, SP100).get('q')).toBe('micro'))
    await userEvent.click(await screen.findByRole('link', { name: /MSFT/ }))
    await screen.findByRole('heading', { name: /Microsoft Corporation/ })
    await userEvent.click(screen.getByRole('link', { name: '← S&P 100' }))
    await screen.findByRole('table')
    expect(search().value).toBe('micro')
    expect(lastCall(fetchMock, SP100).get('q')).toBe('micro')
    expect(screen.getByText('1 valeur sur 101')).toBeInTheDocument()
  })

  it('recherche sans résultat : message et effacement', async () => {
    open()
    await screen.findByRole('table')
    fireEvent.change(search(), { target: { value: 'zzzz' } })
    expect(await screen.findByText('Aucune valeur ne correspond à ces filtres')).toBeInTheDocument()
    expect(screen.getAllByRole('columnheader').length).toBeGreaterThan(0) // en-têtes toujours visibles
    expect(screen.getByText('0 sur 0')).toBeInTheDocument()
    const table = screen.getByRole('table')
    await userEvent.click(within(table).getByRole('button', { name: 'Effacer les filtres' }))
    await waitFor(() => expect(screen.getByText('20 sur 101')).toBeInTheDocument())
    expect(search().value).toBe('')
    expect(screen.queryByText('Aucune valeur ne correspond à ces filtres')).toBeNull()
  })
})
