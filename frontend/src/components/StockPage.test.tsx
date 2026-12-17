import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { StockPageData } from '../api'
import App from '../App'
import { POLL_INTERVAL_MS } from '../config'
import { MARKETS, mockApi, serveIndex, stock, stockPage } from '../test-utils'
import { loadProduct, STORAGE_KEY } from '../product'

const SP100 = '/api/markets/us/indices/sp100/stocks'
const NQ100 = '/api/markets/us/indices/nasdaq100/stocks'
const AAPL = '/api/stocks/AAPL'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
  document.title = ''
})

const many = (n: number) => Array.from({ length: n }, (_, i) =>
  // AAPL : plus forte capitalisation et plus faible PER, donc en tête dans les deux tris.
  stock({ ticker: i === 0 ? 'AAPL' : `T${i}`, name: i === 0 ? 'Apple Inc.' : `Société ${i}`, marketCap: 1e12 - i, pe: i === 0 ? 1 : 100 - i }))

function openAt(path: string, handlers: Record<string, unknown>) {
  window.history.replaceState(null, '', path)
  const fetchMock = mockApi({ '/api/markets': MARKETS, [SP100]: serveIndex('us', 'sp100', many(60)), ...handlers })
  render(<App />)
  return fetchMock
}

const page = (overrides: Partial<StockPageData> = {}) => stockPage(overrides)
const fact = (key: string) => document.querySelector(`[data-column="${key}"] dd, [data-key="${key}"] dd`) as HTMLElement

describe('ouverture depuis le tableau', () => {
  it('clic sur le ticker : page de la valeur, URL /valeur/AAPL', async () => {
    openAt('/', { [AAPL]: page() })
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('link', { name: /AAPL/ }))
    expect(await screen.findByRole('heading', { name: /Apple Inc\./ })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/valeur/AAPL')
    expect(document.querySelector('table.stocks')).toBeNull()
  })

  it('clic avec Ctrl : pas de navigation dans l’onglet courant', async () => {
    openAt('/', { [AAPL]: page() })
    await screen.findByRole('table')
    const link = screen.getByRole('link', { name: /Apple Inc\./ })
    expect(link).toHaveAttribute('href', '/valeur/AAPL')
    fireEvent.click(link, { button: 0, ctrlKey: true })
    expect(window.location.pathname).toBe('/')
    expect(screen.getByRole('table')).toBeInTheDocument()
  })
})

describe('retour au tableau', () => {
  it('après consultation : même indice, même tri, 40 lignes, sans requête de liste pendant la page', async () => {
    const fetchMock = openAt('/', { [AAPL]: page() })
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Afficher 20 de plus' }))
    await userEvent.click(screen.getByRole('button', { name: /^PER/ }))
    await waitFor(() => expect(screen.getByText('40 sur 60')).toBeInTheDocument())
    await userEvent.click(screen.getAllByRole('link', { name: /AAPL/ })[0])
    await screen.findByRole('heading', { name: /Apple Inc\./ })

    const listCalls = () => fetchMock.mock.calls.filter((c) => (c[0] as string).startsWith(SP100)).length
    const before = listCalls()
    await userEvent.click(screen.getByRole('link', { name: '← S&P 100' }))
    await screen.findByRole('table')
    expect(screen.getByText('40 sur 60')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^PER/ }).closest('th')).toHaveAttribute('aria-sort', 'ascending')
    const last = fetchMock.mock.calls.filter((c) => (c[0] as string).startsWith(SP100)).at(-1)![0] as string
    expect(last).toContain('sort=pe&order=asc')
    expect(last).toContain('limit=40')
    expect(listCalls()).toBe(before + 1) // une seule requête, au retour
  }, 15_000) // deux rendus du tableau de 60 lignes : dépasse 5 s quand toute la suite tourne en parallèle

  it('bouton retour du navigateur', async () => {
    openAt('/', { [AAPL]: page() })
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('link', { name: /AAPL/ }))
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    act(() => {
      window.history.back()
    })
    await waitFor(() => expect(window.location.pathname).toBe('/'))
    act(() => { window.dispatchEvent(new PopStateEvent('popstate')) })
    expect(await screen.findByRole('table')).toBeInTheDocument()
  })

  it('après ouverture directe : premier indice de la valeur, tri par défaut', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    await userEvent.click(await screen.findByRole('link', { name: '← S&P 100' }))
    await screen.findByRole('table')
    expect(screen.getByRole('button', { name: /^Cap\./ }).closest('th')).toHaveAttribute('aria-sort', 'descending')
  })

  it('ouverture directe d’une valeur européenne : retour vers le FTSE 100', async () => {
    openAt('/valeur/HSBA.L', {
      '/api/stocks/HSBA.L': page({
        market: 'europe', indices: ['ftse100'],
        stock: stock({ ticker: 'HSBA.L', name: 'HSBC Holdings plc', currency: 'GBp', financialCurrency: 'USD' }),
      }),
    })
    expect(await screen.findByRole('heading', { name: /HSBC Holdings/ })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: '← FTSE 100' })).toHaveAttribute('href', '/')
  })

  it('changement d’indice depuis la page : tableau de cet indice', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page(), [NQ100]: serveIndex('us', 'nasdaq100', [stock({ ticker: 'ASML' })]) })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    await waitFor(() => expect((screen.getByRole('combobox', { name: 'Indice' }) as HTMLSelectElement).value).toBe('sp100'))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'nasdaq100')
    await screen.findByRole('table')
    expect(window.location.pathname).toBe('/')
    expect(screen.getByRole('link', { name: /ASML/ })).toBeInTheDocument()
  })
})

describe('page de la valeur', () => {
  it('valeur introuvable', async () => {
    openAt('/valeur/ZZZZ', {})
    expect(await screen.findByText('Valeur introuvable')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^←/ })).toHaveAttribute('href', '/')
  })

  it('en-tête d’Apple et titre de l’onglet', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    const header = (await screen.findByRole('heading', { name: /Apple Inc\./ })).closest('header')!
    expect(header).toHaveTextContent('AAPL')
    expect(header).toHaveTextContent('Technology')
    expect(header).toHaveTextContent('355,58 USD')
    expect(header).toHaveTextContent('▲ +0,4')
    expect(header).toHaveTextContent('Clôture du 25 nov 26')
    expect(document.title).toBe('Apple Inc. (AAPL) · Fundamentals')
  })

  it('indicateurs colorés, montants suivis de leur devise', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    expect(fact('peg')).toHaveTextContent('0,8')
    expect(fact('peg')).toHaveClass('tone-very-good')
    expect(fact('targetPrice')).toHaveTextContent('120,00 USD')
    expect(fact('marketCap')).toHaveTextContent('100,0 Md USD')
    const indicators = screen.getByRole('region', { name: 'Indicateurs' })
    expect([...indicators.querySelectorAll('.group-title')].map((h) => h.textContent))
      .toEqual(['Marché', 'Valorisation', 'Analystes', 'Volatilité'])
  })

  it('dividende et agenda dans la famille Marché : Cap., DIV%, EX-DIV puis Résultats', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    const market = screen.getByRole('heading', { name: 'Marché' }).closest('.indicator-group')!
    expect([...market.querySelectorAll('.fact')].map((f) => f.getAttribute('data-column')))
      .toEqual(['marketCap', 'dividendYield', 'exDividendDate', 'nextEarningsDate'])
  })

  it('données approfondies affichées et colorées', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    expect(fact('totalRevenue')).toHaveTextContent('478,8 Md USD')
    expect(fact('operatingMargin')).toHaveClass('tone-very-good')
    expect(fact('debtToEquity')).toHaveTextContent('0,84')
    expect(fact('debtToEquity')).toHaveClass('tone-neutral')
    expect(fact('grossMargin').className).not.toMatch(/tone-/)
    const groups = screen.getByRole('heading', { name: 'Données approfondies' }).closest('section')!
    expect([...groups.querySelectorAll('.group-title')].map((h) => h.textContent))
      .toEqual(['Bilan', 'Rentabilité', 'Croissance', 'Risque'])
  })

  it('chiffre d’affaires en recul et fonds propres négatifs', async () => {
    const base = page()
    openAt('/valeur/AAPL', { [AAPL]: page({ details: { ...base.details!, revenueGrowth: -4, debtToEquity: -2.1 } }) })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    expect(fact('revenueGrowth')).toHaveClass('tone-bad')
    expect(fact('debtToEquity')).toHaveClass('tone-very-bad')
  })

  it('données indisponibles avant le prochain rafraîchissement', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page({ history: [], details: null, consensusTrend: null, targetRange: null }) })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    expect(screen.getByText('Données indisponibles jusqu’au prochain rafraîchissement du marché')).toBeInTheDocument()
    expect(screen.getByText('Historique indisponible jusqu’au prochain rafraîchissement du marché')).toBeInTheDocument()
  })

  it('consensus : quatre mois, sans fourchette des objectifs', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    const section = screen.getByRole('heading', { name: 'Consensus' }).closest('section')!
    expect([...section.querySelectorAll('.trend-period')].map((p) => p.textContent))
      .toEqual(['−3 mois', '−2 mois', '−1 mois', 'Mois en cours'])
    expect(section.querySelectorAll('.consensus-bar')).toHaveLength(4)
    expect(section).not.toHaveTextContent('Objectifs de cours')
    expect(section).not.toHaveTextContent('Objectif moyen')
  })
})

describe('révisions des analystes', () => {
  it('ordre des sections : sous le graphique et le consensus, au-dessus des données approfondies', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    const revisions = await screen.findByRole('heading', { name: 'Révisions des analystes' })
    const order = [...document.querySelectorAll('.stock-page > *')]
    const index = (el: Element) => order.findIndex((n) => n.contains(el))
    expect(index(revisions)).toBe(index(document.querySelector('.stock-columns')!) + 1)
    expect(index(screen.getByRole('heading', { name: 'Données approfondies' }))).toBe(index(revisions) + 1)
  })
})

describe('actualités', () => {
  const ITEM = {
    title: 'Apple gains smartphone share', publisher: 'Yahoo Finance', publishedAt: '2026-11-27T13:41:00Z',
    url: 'https://finance.yahoo.com/a', summary: 'Résumé',
  }

  it('article : lien en nouvel onglet, source, heure locale', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page({ news: { items: [ITEM], fetchedAt: '2026-11-27T14:00:00Z', refreshing: false } }) })
    const link = await screen.findByRole('link', { name: ITEM.title })
    expect(link).toHaveAttribute('href', ITEM.url)
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    const li = link.closest('li')!
    expect(li).toHaveTextContent('Yahoo Finance')
    const local = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(ITEM.publishedAt))
    expect(li).toHaveTextContent(`27 nov 26 ${local}`)
  })

  it('plus de cinq articles : seuls les cinq premiers', async () => {
    const items = Array.from({ length: 8 }, (_, i) => ({ ...ITEM, title: `Article ${i + 1}`, url: `https://x/${i}` }))
    openAt('/valeur/AAPL', { [AAPL]: page({ news: { items, fetchedAt: '2026-11-27T14:00:00Z', refreshing: false } }) })
    await screen.findByRole('link', { name: 'Article 1' })
    const list = document.querySelector('.news-list')!
    expect([...list.querySelectorAll('.news-title')].map((a) => a.textContent))
      .toEqual(['Article 1', 'Article 2', 'Article 3', 'Article 4', 'Article 5'])
  })

  it('liste vide', async () => {
    openAt('/valeur/AAPL', { [AAPL]: page() })
    expect(await screen.findByText('Aucune actualité récente')).toBeInTheDocument()
  })

  it('actualités qui arrivent : interrogation jusqu’à la fin, puis plus de requête', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    let calls = 0
    const fetchMock = openAt('/valeur/AAPL', {
      [AAPL]: () => (++calls < 3
        ? page({ news: { items: [], fetchedAt: null, refreshing: true } })
        : page({ news: { items: [ITEM], fetchedAt: '2026-11-27T14:00:00Z', refreshing: false } })),
    })
    expect(await screen.findByText('Chargement des actualités…')).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 2))
    expect(await screen.findByRole('link', { name: ITEM.title })).toBeInTheDocument()
    const stockCalls = () => fetchMock.mock.calls.filter((c) => c[0] === AAPL).length
    const done = stockCalls()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3))
    expect(stockCalls()).toBe(done)
  })

  it('départ de la page : plus de requête pour la valeur', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetchMock = openAt('/valeur/AAPL', { [AAPL]: page({ news: { items: [], fetchedAt: null, refreshing: true } }) })
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await user.click(screen.getByRole('link', { name: /^←/ }))
    await screen.findByRole('table')
    const stockCalls = () => fetchMock.mock.calls.filter((c) => c[0] === AAPL).length
    const after = stockCalls()
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3))
    expect(stockCalls()).toBe(after)
    expect(within(document.body).queryByText('Chargement des actualités…')).not.toBeInTheDocument()
  })
})

describe('« Ajouter au produit »', () => {
  // Produit enregistré dans le navigateur, sur ces sous-jacents (spec product-builder).
  const saveProduct = (tickers: string[]) => localStorage.setItem(STORAGE_KEY, JSON.stringify({
    underlyings: tickers.map((t) => ({ ticker: t, name: t, exchange: null })),
    draft: {
      archetype: 'athena', basketMode: 'worst_of', observationFrequency: 'annual', autocallStepDownFrequency: 'observation',
      memoryCoupon: true, barrierObservation: 'european',
      values: { maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70', protectionBarrierPct: '60', couponRateAnnualPct: '' },
    },
  }))
  const openStock = (ticker: string, name: string) => {
    openAt(`/valeur/${ticker}`, { [`/api/stocks/${ticker}`]: page({ stock: stock({ ticker, name }) }) })
    return screen.findByRole('heading', { name: new RegExp(name) })
  }
  afterEach(() => localStorage.clear())

  it('ajout en fin de liste, confirmation avec lien vers le produit', async () => {
    // Scénario « Ajout d'une valeur ».
    saveProduct(['ASML.AS', 'SAP.DE'])
    await openStock('MC.PA', 'LVMH')
    await userEvent.click(screen.getByRole('button', { name: 'Ajouter au produit' }))
    expect(loadProduct()!.underlyings.map((u) => u.ticker)).toEqual(['ASML.AS', 'SAP.DE', 'MC.PA'])
    expect(screen.getByRole('status')).toHaveTextContent('Ajoutée au produit · Ouvrir le produit')
    expect(screen.getByRole('link', { name: 'Ouvrir le produit' })).toHaveAttribute('href', '/structuration')
    expect(screen.getByRole('button', { name: 'Dans le produit' })).toHaveAttribute('aria-disabled', 'true')
  })

  it('valeur déjà dans le produit : « Dans le produit », rien n’est ajouté', async () => {
    saveProduct(['ASML.AS', 'SAP.DE'])
    await openStock('SAP.DE', 'SAP SE')
    await userEvent.click(screen.getByRole('button', { name: 'Dans le produit' }))
    expect(loadProduct()!.underlyings.map((u) => u.ticker)).toEqual(['ASML.AS', 'SAP.DE'])
    expect(screen.queryByText(/Ajoutée au produit/)).toBeNull()
  })

  it('dix sous-jacents : inactif, avec l’infobulle', async () => {
    saveProduct(Array.from({ length: 10 }, (_, i) => `T${i}`))
    await openStock('MC.PA', 'LVMH')
    const button = screen.getByRole('button', { name: 'Ajouter au produit' })
    expect(button).toHaveAttribute('aria-disabled', 'true')
    expect(button).toHaveAttribute('title', 'Dix sous-jacents au plus')
    await userEvent.click(button)
    expect(loadProduct()!.underlyings).toHaveLength(10)
  })

  it('sans produit enregistré : la valeur est retenue pour le produit', async () => {
    await openStock('MC.PA', 'LVMH')
    await userEvent.click(screen.getByRole('button', { name: 'Ajouter au produit' }))
    expect(screen.getByRole('button', { name: 'Dans le produit' })).toBeInTheDocument()
  })
})
