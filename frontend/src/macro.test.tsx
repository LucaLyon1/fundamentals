/** Onglet Macro dans l'application complète (specs index-tabs, index-navigation, macro-dashboard). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import macro from './__fixtures__/macro.json'
import { MARKETS, mockApi, sectorStats, serveIndex, stock } from './test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

const STOCKS = [stock({ ticker: 'AAPL', name: 'Apple Inc.', recommendationLabel: 'buy' })]
const sectors = (market: string, index: string) => ({ market, index, refreshing: false, sectors: [sectorStats()] })

/** `macroHandler` à `null` : l'API macro ne répond pas (404). */
function openAt(path: string, macroHandler: unknown = macro) {
  window.history.replaceState(null, '', path)
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    ...(macroHandler === null ? {} : { '/api/macro': macroHandler }),
    '/api/markets/us/indices/sp100/stocks': serveIndex('us', 'sp100', STOCKS),
    '/api/markets/europe/indices/eurostoxx50/stocks': serveIndex('europe', 'eurostoxx50', STOCKS),
    '/api/markets/europe/indices/ftse100/stocks': serveIndex('europe', 'ftse100', STOCKS),
    '/api/markets/asia/indices/nikkei225/stocks': serveIndex('asia', 'nikkei225', STOCKS),
    '/api/markets/asia/indices/nikkei225/sectors': sectors('asia', 'nikkei225'),
  })
  render(<App />)
  return fetchMock
}

const nav = () => screen.getByRole('navigation', { name: 'Navigation principale' })
const tab = (name: string) => within(nav()).getByRole('link', { name })
const filterBar = () => screen.getByRole('region', { name: 'Recherche et filtres' })

async function chooseIndex(market: string, index: string) {
  await waitFor(() => expect(screen.getByRole('combobox', { name: 'Marché' })).not.toBeDisabled())
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Marché' }), market)
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), index)
  await waitFor(() => expect(nav()).toBeInTheDocument())
}

describe('onglet Macro', () => {
  it('ouverture directe de /macro : sept onglets, Macro courant', async () => {
    openAt('/macro')
    await waitFor(() => expect(nav()).toBeInTheDocument())
    expect(within(nav()).getAllByRole('link').map((l) => l.textContent))
      .toEqual(['Dashboard', 'Secteurs', 'Calendrier corporate', 'Screener', 'Macro', 'News', 'Structuration'])
    expect(tab('Macro')).toHaveAttribute('aria-current', 'page')
    expect(tab('Macro')).toHaveAttribute('href', '/macro')
  })

  it('zones : ni synthèse ni filtres, en-tête d’écran juste après la barre supérieure, sélecteurs masqués', async () => {
    const fetchMock = openAt('/macro')
    await waitFor(() => expect(nav()).toBeInTheDocument())
    expect(screen.queryByRole('region', { name: 'Synthèse de l’indice' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Recherche et filtres' })).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Marché' })).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Indice' })).not.toBeInTheDocument()
    const topbar = document.querySelector('header.topbar')!
    // En-tête d'écran juste après la barre supérieure (spec index-tabs, « Ordre des zones »).
    expect(topbar.nextElementSibling?.firstElementChild).toBe(screen.getByRole('heading', { level: 1, name: 'Macro' }).parentElement)
    // La liste de l'indice n'est pas interrogée sur Macro.
    expect(fetchMock.mock.calls.some((c) => (c[0] as string).includes('/indices/'))).toBe(false)
  })

  it('aller-retour par Macro : indice et filtres conservés', async () => {
    openAt('/')
    await chooseIndex('europe', 'ftse100')
    await userEvent.click(within(filterBar()).getByRole('button', { name: /^Consensus/ }))
    await userEvent.click(within(screen.getByRole('group', { name: 'Consensus' })).getByLabelText(/^Buy/))
    await userEvent.keyboard('{Escape}')
    await userEvent.click(tab('Macro'))
    await waitFor(() => expect(screen.queryByRole('combobox', { name: 'Indice' })).not.toBeInTheDocument())
    await userEvent.click(tab('Dashboard'))
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Indice' })).toHaveValue('ftse100'))
    expect(within(filterBar()).getByRole('button', { name: /^Consensus/ })).toHaveTextContent(/Buy/)
  })

  it('Nikkei 225 retrouvé sur Secteurs après un passage par Macro', async () => {
    openAt('/')
    await chooseIndex('asia', 'nikkei225')
    await userEvent.click(tab('Macro'))
    await waitFor(() => expect(tab('Macro')).toHaveAttribute('aria-current', 'page'))
    expect(screen.queryByRole('combobox', { name: 'Marché' })).not.toBeInTheDocument()
    await userEvent.click(tab('Secteurs'))
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Indice' })).toHaveValue('nikkei225'))
    expect(tab('Secteurs')).toHaveAttribute('aria-current', 'page')
  })
})

describe('barre supérieure sur l’onglet Macro', () => {
  it('fraîcheur des données macro', async () => {
    openAt('/macro', { ...macro, lastRefreshedAt: '2026-12-01T07:30:00Z' })
    await waitFor(() => expect(screen.getByText(/Macro mise à jour le/))
      .toHaveTextContent('Macro mise à jour le 01 dec 26 08:30'))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('rafraîchissement macro en cours', async () => {
    openAt('/macro', { ...macro, lastRefreshedAt: null, refreshing: true })
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Chargement des données macro…'))
    expect(screen.getByText('Premier chargement en cours')).toBeInTheDocument()
  })

  it('API injoignable : message et « Réessayer »', async () => {
    const fetchMock = openAt('/macro', null)
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Données indisponibles'))
    const before = fetchMock.mock.calls.filter((c) => c[0] === '/api/macro').length
    await userEvent.click(within(screen.getByRole('alert')).getByRole('button', { name: 'Réessayer' }))
    await waitFor(() => expect(fetchMock.mock.calls.filter((c) => c[0] === '/api/macro').length).toBe(before + 1))
  })
})
