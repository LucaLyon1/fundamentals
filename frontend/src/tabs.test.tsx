/** Onglets de l'écran d'un indice (spec index-tabs) et onglet Secteurs dans l'écran complet (spec sector-overview). */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { IndexSectors } from './api'
import App from './App'
import { navigate } from './router'
import { MARKETS, mockApi, PRODUCT_CONFIG, sectorStats, serveIndex, stock, stockPage } from './test-utils'

const SP100 = '/api/markets/us/indices/sp100/stocks'
const NQ100 = '/api/markets/us/indices/nasdaq100/stocks'
const SP100_SECTORS = '/api/markets/us/indices/sp100/sectors'
const NQ100_SECTORS = '/api/markets/us/indices/nasdaq100/sectors'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

// 60 valeurs : AAPL en tête (plus forte capitalisation, plus faible PER), une sur deux à Buy, trois secteurs.
const STOCKS = Array.from({ length: 60 }, (_, i) => stock({
  ticker: i === 0 ? 'AAPL' : `T${i}`, name: i === 0 ? 'Apple Inc.' : `Société ${i}`,
  marketCap: 1e12 - i, pe: i === 0 ? 1 : 100 - i,
  sector: ['Technology', 'Energy', 'Utilities'][i % 3], recommendationLabel: i % 2 === 0 ? 'buy' : 'hold',
}))

const sectorsOf = (index: string) => (): IndexSectors => ({
  market: 'us', index, refreshing: false,
  sectors: [sectorStats(), sectorStats({ name: 'Energy', weight: 20 }), sectorStats({ name: 'Utilities', weight: 5 })],
})

function openAt(path: string, extra: Record<string, unknown> = {}) {
  window.history.replaceState(null, '', path)
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    [SP100]: serveIndex('us', 'sp100', STOCKS),
    [NQ100]: serveIndex('us', 'nasdaq100', STOCKS.slice(0, 30)),
    [SP100_SECTORS]: sectorsOf('sp100'),
    [NQ100_SECTORS]: sectorsOf('nasdaq100'),
    '/api/markets/us/indices/sp100/calendar': { market: 'us', index: 'sp100', refreshing: false, from: '2026-11-30', to: '2026-12-29', events: [] },
    '/api/stocks/AAPL': stockPage(),
    '/api/products/config': PRODUCT_CONFIG,
    ...extra,
  })
  render(<App />)
  return fetchMock
}

const calls = (fetchMock: ReturnType<typeof mockApi>, path: string) =>
  fetchMock.mock.calls.map((c) => c[0] as string).filter((u) => u.startsWith(path))
const lastParams = (fetchMock: ReturnType<typeof mockApi>, path: string) =>
  new URL(calls(fetchMock, path).at(-1)!, 'http://test').searchParams

const nav = () => screen.getByRole('navigation', { name: 'Navigation principale' })
const tab = (name: string) => within(nav()).getByRole('link', { name })
const sectorsTable = () => document.querySelector('table.sectors-table')
const stocksTable = () => document.querySelector('table.stocks:not(.sectors-table)')
const filterBar = () => screen.getByRole('region', { name: 'Recherche et filtres' })
const trigger = (menu: string) => within(filterBar()).getByRole('button', { name: new RegExp(`^${menu}`) })

async function check(menu: string, name: string) {
  await userEvent.click(trigger(menu))
  await userEvent.click(within(screen.getByRole('group', { name: menu })).getByLabelText(new RegExp(`^${name}`)))
  await userEvent.keyboard('{Escape}')
}

describe('onglets de l’écran d’un indice', () => {
  it('ouverture : Dashboard, Secteurs, Calendrier corporate, Screener, Macro, News et Structuration, Dashboard courant, tableau des valeurs visible', async () => {
    openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    expect(within(nav()).getAllByRole('link').map((l) => l.textContent)).toEqual(['Dashboard', 'Secteurs', 'Calendrier corporate', 'Screener', 'Macro', 'News', 'Structuration'])
    expect(tab('Dashboard')).toHaveAttribute('aria-current', 'page')
    expect(tab('Secteurs')).not.toHaveAttribute('aria-current')
  })

  it('barre latérale : Structuration courante sur un sous-onglet, aucune entrée courante sur la page d’une valeur', async () => {
    // Spec app-shell, scénarios « Sous-onglet de Structuration » et « Page d'une valeur ».
    openAt('/structuration/monte-carlo')
    await waitFor(() => expect(tab('Structuration')).toHaveAttribute('aria-current', 'page'))
    expect(within(nav()).getAllByRole('link').filter((l) => l.hasAttribute('aria-current'))).toHaveLength(1)
    act(() => navigate('/valeur/AAPL'))
    await screen.findByRole('heading', { level: 1, name: /Apple Inc\./ })
    expect(within(nav()).getAllByRole('link').filter((l) => l.hasAttribute('aria-current'))).toHaveLength(0)
  })

  it('Structuration : une seule navigation horizontale, les sous-onglets sous l’en-tête d’écran', async () => {
    // Spec product-builder, « Une seule navigation horizontale ».
    openAt('/structuration/diagnostic')
    const header = await screen.findByRole('heading', { level: 1, name: 'Structuration' })
    const content = document.querySelector('.app-main')!
    const navs = within(content as HTMLElement).getAllByRole('navigation')
    expect(navs.map((n) => n.getAttribute('aria-label'))).toEqual(['Étapes de la structuration'])
    expect(within(navs[0]).getAllByRole('link').map((l) => l.textContent)).toEqual(['Produit', 'Optimisation', 'Diagnostic', 'Monte Carlo', 'Backtest', 'Comparaison'])
    expect(header.compareDocumentPosition(navs[0]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('Terminal en pause : /terminal affiche le Dashboard, avec les sélecteurs, sans requête au Terminal', async () => {
    const fetchMock = openAt('/terminal')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    expect(tab('Dashboard')).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('combobox', { name: 'Marché' })).toBeInTheDocument()
    expect(fetchMock.mock.calls.some((c) => String(c[0]).startsWith('/api/terminal'))).toBe(false)
  })

  it('Structuration : sous-onglet Produit, sans synthèse ni filtres ni sélecteurs', async () => {
    // Scénarios « Ouverture de l'onglet », « Onglet Structuration » (zones et sélecteurs) et URL des onglets.
    openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    await userEvent.click(tab('Structuration'))
    expect(window.location.pathname).toBe('/structuration')
    expect(tab('Structuration')).toHaveAttribute('aria-current', 'page')
    const subtabs = screen.getByRole('navigation', { name: 'Étapes de la structuration' })
    expect(within(subtabs).getByRole('link', { name: 'Produit' })).toHaveAttribute('aria-current', 'page')
    expect(await screen.findByRole('heading', { name: 'Mécanisme' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Synthèse de l’indice' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Recherche et filtres' })).toBeNull()
    expect(screen.queryByRole('combobox', { name: 'Marché' })).toBeNull()
    expect(nav().compareDocumentPosition(subtabs) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('aller-retour par Structuration : Nasdaq 100 filtré sur BUY conservé', async () => {
    // Scénarios « Aller-retour par Structuration » et « Onglet Structuration » (sélecteurs).
    const fetchMock = openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'nasdaq100')
    await waitFor(() => expect(calls(fetchMock, NQ100).length).toBeGreaterThan(0))
    // Spec app-shell, « Changement d'indice » : le premier groupe de la barre latérale nomme l'indice.
    expect(within(nav()).getByRole('list', { name: 'Indice · Nasdaq 100' })).toBeInTheDocument()
    await check('Consensus', 'Buy')
    await userEvent.click(tab('Structuration'))
    await screen.findByRole('heading', { name: 'Mécanisme' })
    await userEvent.click(tab('Dashboard'))
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    expect(screen.getByRole('combobox', { name: 'Indice' })).toHaveValue('nasdaq100')
    expect(lastParams(fetchMock, NQ100).getAll('consensus')).toEqual(['buy'])
  })

  it('ordre des zones : barre latérale, barre supérieure, en-tête d’écran, synthèse, filtres, contenu', async () => {
    openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    const summary = screen.getByRole('region', { name: 'Synthèse de l’indice' })
    const header = screen.getByRole('heading', { level: 1, name: 'Dashboard · S&P 100' })
    const order = [nav(), document.querySelector('header.topbar')!, header, summary, filterBar(), stocksTable()!]
    for (let i = 1; i < order.length; i++) {
      expect(order[i - 1].compareDocumentPosition(order[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    }
  })

  it('changement d’onglet : le tableau des secteurs remplace celui des valeurs', async () => {
    openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    await userEvent.click(tab('Secteurs'))
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    expect(stocksTable()).toBeNull()
    expect(window.location.pathname).toBe('/secteurs')
    expect(tab('Secteurs')).toHaveAttribute('aria-current', 'page')
  })

  it('rechargement : /secteurs affiche l’onglet Secteurs', async () => {
    openAt('/secteurs')
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    expect(tab('Secteurs')).toHaveAttribute('aria-current', 'page')
  })

  it('ouverture directe du calendrier : onglet Calendrier corporate du S&P 100', async () => {
    openAt('/calendrier')
    await waitFor(() => expect(tab('Calendrier corporate')).toHaveAttribute('aria-current', 'page'))
    expect(screen.getByRole('combobox', { name: 'Indice' })).toHaveValue('sp100')
  })

  it('bouton retour du navigateur : retour au Dashboard', async () => {
    openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    await userEvent.click(tab('Secteurs'))
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    act(() => {
      window.history.replaceState(null, '', '/')
      window.dispatchEvent(new PopStateEvent('popstate'))
    })
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    expect(tab('Dashboard')).toHaveAttribute('aria-current', 'page')
  })

  it('passage d’un onglet à l’autre : la synthèse ne change pas', async () => {
    openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    const before = screen.getByRole('region', { name: 'Synthèse de l’indice' }).textContent
    await userEvent.click(tab('Secteurs'))
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    expect(screen.getByRole('region', { name: 'Synthèse de l’indice' }).textContent).toBe(before)
  })

  it('aller-retour entre onglets : tri, lignes chargées et filtres conservés', async () => {
    const fetchMock = openAt('/')
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    // Filtrer ramène à 20 lignes (spec screener-table) : on filtre d'abord, puis on charge 20 lignes de plus.
    await check('Consensus', 'Buy')
    await userEvent.click(within(stocksTable() as HTMLElement).getByRole('button', { name: /^PER/ }))
    await waitFor(() => expect(screen.getByText('20 sur 30')).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: 'Afficher 20 de plus' }))
    await waitFor(() => expect(screen.getByText('30 sur 30')).toBeInTheDocument())
    await userEvent.click(tab('Secteurs'))
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    await userEvent.click(tab('Dashboard'))
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    expect(within(stocksTable() as HTMLElement).getByRole('button', { name: /^PER/ }).closest('th'))
      .toHaveAttribute('aria-sort', 'ascending')
    expect(trigger('Consensus')).toHaveTextContent('Consensus : Buy')
    const last = lastParams(fetchMock, SP100)
    expect(last.get('sort')).toBe('pe')
    expect(last.get('limit')).toBe('40')
    expect(last.getAll('consensus')).toEqual(['buy'])
  })

  it('indice changé depuis Secteurs : l’onglet Secteurs du nouvel indice', async () => {
    const fetchMock = openAt('/secteurs')
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'nasdaq100')
    await waitFor(() => expect(calls(fetchMock, NQ100_SECTORS).length).toBeGreaterThan(0))
    expect(window.location.pathname).toBe('/secteurs')
    expect(tab('Secteurs')).toHaveAttribute('aria-current', 'page')
  })
})

describe('retour depuis la page d’une valeur', () => {
  it('vers un autre onglet : le lien ramène à Secteurs', async () => {
    openAt('/secteurs')
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    act(() => navigate('/valeur/AAPL'))
    const back = await screen.findByRole('link', { name: '← S&P 100' })
    expect(back).toHaveAttribute('href', '/secteurs')
    await userEvent.click(back)
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    expect(window.location.pathname).toBe('/secteurs')
  })

  it('changement d’indice depuis la page : le dernier onglet consulté', async () => {
    const fetchMock = openAt('/secteurs')
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    act(() => navigate('/valeur/AAPL'))
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'nasdaq100')
    await waitFor(() => expect(window.location.pathname).toBe('/secteurs'))
    await waitFor(() => expect(calls(fetchMock, NQ100_SECTORS).length).toBeGreaterThan(0))
  })
})

describe('onglet Secteurs dans l’écran', () => {
  it('clic sur un secteur : Dashboard filtré sur ce secteur, consensus conservé', async () => {
    const fetchMock = openAt('/secteurs')
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    await check('Consensus', 'Buy')
    await userEvent.click(within(sectorsTable() as HTMLElement).getByRole('link', { name: 'Energy' }))
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    expect(window.location.pathname).toBe('/')
    expect(trigger('Secteur')).toHaveTextContent('Secteur : Energy')
    expect(trigger('Consensus')).toHaveTextContent('Consensus : Buy')
    await waitFor(() => {
      const last = lastParams(fetchMock, SP100)
      expect(last.getAll('sector')).toEqual(['Energy'])
      expect(last.getAll('consensus')).toEqual(['buy'])
    })
  })

  it('filtre dans l’onglet Secteurs : la requête des secteurs porte le consensus', async () => {
    const fetchMock = openAt('/secteurs')
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    await check('Consensus', 'Buy')
    await waitFor(() => expect(lastParams(fetchMock, SP100_SECTORS).getAll('consensus')).toEqual(['buy']))
  })

  it('quitter l’onglet arrête la requête des secteurs', async () => {
    const fetchMock = openAt('/secteurs')
    await waitFor(() => expect(sectorsTable()).not.toBeNull())
    await userEvent.click(tab('Dashboard'))
    await waitFor(() => expect(stocksTable()).not.toBeNull())
    const count = calls(fetchMock, SP100_SECTORS).length
    await check('Consensus', 'Hold')
    await waitFor(() => expect(lastParams(fetchMock, SP100).getAll('consensus')).toEqual(['hold']))
    expect(calls(fetchMock, SP100_SECTORS).length).toBe(count)
  })
})
