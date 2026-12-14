import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Stock } from '../api'
import App from '../App'
import { POLL_INTERVAL_MS } from '../config'
import { MARKETS, mockApi, serveIndex, stock } from '../test-utils'

const SP100 = '/api/markets/us/indices/sp100/stocks'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

async function renderWith(stocks: Stock[], overrides = {}) {
  const fetchMock = mockApi({ '/api/markets': MARKETS, [SP100]: serveIndex('us', 'sp100', stocks, overrides) })
  render(<App />)
  await screen.findByRole('table')
  return fetchMock
}

const many = (n: number) => Array.from({ length: n }, (_, i) => stock({ ticker: `T${i}`, name: `Société ${i}`, marketCap: 1e12 - i }))

const bodyRows = () => within(screen.getByRole('table')).getAllByRole('row').slice(2) // 2 lignes d'en-tête
// Cellules de données : sans la case à cocher de la sélection.
const dataCells = (row: HTMLElement) => [...row.querySelectorAll<HTMLElement>('td:not(.pick)')]
const tickers = () => bodyRows().map((r) => dataCells(r)[0].querySelector('.micro')!.textContent)
// Dans le tableau : la barre de filtres a aussi des boutons « Secteur » et « Consensus ».
const header = (name: RegExp | string) => within(screen.getByRole('table')).getByRole('button', { name })

function cell(ticker: string, columnIndex: number) {
  const row = bodyRows().find((r) => r.textContent!.includes(ticker))!
  return dataCells(row)[columnIndex]
}
const COL = { dayChange: 3, marketCap: 4, pe: 5, eps: 6, peg: 7, evToEbitda: 8, priceToCf: 9, consensus: 10, upside: 12, vol10: 13, vol252: 16, dividendYield: 17 }
const NBSP = ' ' // avant le signe %

describe('tableau', () => {
  it('indice complet : 20 premières lignes, 20 colonnes, 7 surtitres', async () => {
    await renderWith(many(101))
    expect(bodyRows()).toHaveLength(20)
    const [families, columns] = within(screen.getByRole('table')).getAllByRole('row')
    expect(within(columns).getAllByRole('columnheader').filter((h) => !h.classList.contains('pick'))).toHaveLength(20)
    expect(within(families).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(
      ['Identité', 'Marché', 'Valorisation', 'Analystes', 'Volatilité', 'Dividende', 'Agenda']) // la continuation d'Identité est masquée
  })

  it('valeurs absentes et rendement nul', async () => {
    await renderWith([stock({ ticker: 'NOPEG', peg: null, dividendYield: 0 })])
    const peg = cell('NOPEG', COL.peg)
    expect(peg).toHaveTextContent('—')
    expect(peg.querySelector('.absent')).not.toBeNull()
    expect(cell('NOPEG', COL.dividendYield).textContent).toBe('0,0 %')
  })

  it('données anciennes : « au JJ mmm AA »', async () => {
    await renderWith([stock({ ticker: 'OLD', dataStatus: 'stale', asOf: '2026-11-26T10:00:00Z' })])
    expect(cell('OLD', 0)).toHaveTextContent('au 26 nov 26')
  })

  it('tri par défaut : capitalisation décroissante', async () => {
    await renderWith([
      stock({ ticker: 'SMALL', marketCap: 1e10 }),
      stock({ ticker: 'BIG', marketCap: 3e12 }),
      stock({ ticker: 'MID', marketCap: 2e11 }),
    ])
    expect(tickers()).toEqual(['BIG', 'MID', 'SMALL'])
    expect(header(/^Cap\./).closest('th')).toHaveAttribute('aria-sort', 'descending')
  })

  it('tri avec valeurs absentes : toujours en fin de tableau', async () => {
    await renderWith([
      stock({ ticker: 'N1', peg: null }),
      stock({ ticker: 'P2', peg: 2 }),
      stock({ ticker: 'P1', peg: 1 }),
    ])
    await userEvent.click(header(/^PEG/))
    expect(tickers()).toEqual(['P1', 'P2', 'N1'])
    await userEvent.click(header(/^PEG/))
    expect(tickers()).toEqual(['P2', 'P1', 'N1'])
    expect(header(/^PEG/).closest('th')).toHaveAttribute('aria-sort', 'descending')
  })

  it('tri du consensus croissant : Strong Buy en premier', async () => {
    await renderWith([
      stock({ ticker: 'HOLD', recommendationScore: 3.0, recommendationLabel: 'hold' }),
      stock({ ticker: 'SBUY', recommendationScore: 1.3, recommendationLabel: 'strong_buy' }),
      stock({ ticker: 'BUY', recommendationScore: 2.0, recommendationLabel: 'buy' }),
    ])
    await userEvent.click(header(/^Consensus/))
    expect(tickers()).toEqual(['SBUY', 'BUY', 'HOLD'])
  })

  it('le tri est conservé après une mise à jour des données', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const first = [stock({ ticker: 'A', peg: 3 }), stock({ ticker: 'B', peg: 1 })]
    const second = [...first, stock({ ticker: 'C', peg: 2 })]
    let calls = 0
    const firstServer = serveIndex('us', 'sp100', first, { refreshing: true })
    const secondServer = serveIndex('us', 'sp100', second)
    mockApi({
      '/api/markets': MARKETS,
      [SP100]: (url: string) => (++calls <= 2 ? firstServer(url) : secondServer(url)),
    })
    render(<App />)
    await screen.findByRole('table')
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await user.click(header(/^PEG/))
    expect(tickers()).toEqual(['B', 'A'])
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS))
    await waitFor(() => expect(tickers()).toEqual(['B', 'C', 'A']))
  })
})

describe('pages de 20 lignes', () => {
  it('ajout de lignes : 40 lignes et « 40 sur 101 »', async () => {
    await renderWith(many(101))
    expect(screen.getByText('20 sur 101')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Afficher 20 de plus' }))
    await waitFor(() => expect(bodyRows()).toHaveLength(40))
    expect(screen.getByText('40 sur 101')).toBeInTheDocument()
  })

  it('fin de l’indice : 101 lignes et plus de bouton', async () => {
    await renderWith(many(101))
    for (let shown = 20; shown < 101; shown += 20) {
      await userEvent.click(screen.getByRole('button', { name: 'Afficher 20 de plus' }))
      await waitFor(() => expect(bodyRows()).toHaveLength(Math.min(shown + 20, 101)))
    }
    expect(screen.queryByRole('button', { name: 'Afficher 20 de plus' })).not.toBeInTheDocument()
    expect(screen.getByText('101 sur 101')).toBeInTheDocument()
  }, 15_000) // cinq rendus de 20 lignes : environ 3 s seul, plus de 5 s quand toute la suite tourne en parallèle

  it('tri sur tout l’indice : l’API reçoit le tri et le nombre de lignes chargées', async () => {
    const stocks = many(60).map((s, i) => ({ ...s, pe: 100 - i })) // les plus faibles PER sont en fin d'indice
    const fetchMock = await renderWith(stocks)
    await userEvent.click(screen.getByRole('button', { name: 'Afficher 20 de plus' }))
    await waitFor(() => expect(bodyRows()).toHaveLength(40))
    await userEvent.click(header(/^PER/))
    await waitFor(() => expect(tickers()[0]).toBe('T59'))
    const url = fetchMock.mock.calls.at(-1)![0] as string
    expect(url).toContain('sort=pe&order=asc')
    expect(url).toContain('limit=40')
    expect(bodyRows()).toHaveLength(40)
  })
})

describe('cellule de consensus', () => {
  it('consensus à l’achat : barre 26 / 13 / 6, libellé « Buy », score 2,2', async () => {
    await renderWith([stock({
      ticker: 'AAPL', recommendationLabel: 'buy', recommendationScore: 2.17778, analystCount: 39,
      recommendationBreakdown: { strongBuy: 6, buy: 20, hold: 13, sell: 3, strongSell: 3 },
    })])
    const c = cell('AAPL', COL.consensus)
    expect([...c.querySelectorAll('.consensus-bar > span')].map((s) => s.getAttribute('data-votes'))).toEqual(['26', '13', '6'])
    const label = within(c).getByText('Buy')
    expect(label).toHaveClass('cons-buy')
    expect(c).toHaveTextContent('2,2')
    expect(c).not.toHaveTextContent('39')
  })

  it('pas de répartition : libellé et score, sans barre', async () => {
    await renderWith([stock({ ticker: 'NB', recommendationLabel: 'strong_buy', recommendationScore: 1.46429, analystCount: 4, recommendationBreakdown: null })])
    const c = cell('NB', COL.consensus)
    expect(c.querySelector('.consensus-bar')).toBeNull()
    expect(c).toHaveTextContent('Strong Buy')
    expect(c).toHaveTextContent('1,5')
  })

  it('variation du score sur un mois après le score : baisse en vert, hausse en rouge, absente sans donnée', async () => {
    await renderWith([
      stock({ ticker: 'UP', recommendationScoreChangePct: -5.26 }),
      stock({ ticker: 'DOWN', recommendationScoreChangePct: 3.1 }),
      stock({ ticker: 'FLAT', recommendationScoreChangePct: 0 }),
      stock({ ticker: 'NONE', recommendationScoreChangePct: null }),
    ])
    const change = (t: string) => cell(t, COL.consensus).querySelector('.score-change')
    expect(change('UP')!.textContent).toBe(`−5,3${NBSP}%`)
    expect(change('UP')).toHaveClass('tone-good')
    expect(change('DOWN')!.textContent).toBe(`+3,1${NBSP}%`)
    expect(change('DOWN')).toHaveClass('tone-bad')
    expect(change('FLAT')!.className).toBe('num score-change')
    expect(change('NONE')).toBeNull()
  })
})

describe('multiples', () => {
  it('EV/EBITDA et P/CF à 1 décimale suivis de « x », colorés comme le PER ; tiret sans donnée', async () => {
    await renderWith([
      stock({ ticker: 'MUL', evToEbitda: 8.04, priceToCf: 45.6 }),
      stock({ ticker: 'BNK', evToEbitda: null, priceToCf: -12.3 }),
    ])
    expect(cell('MUL', COL.evToEbitda).textContent).toBe('8,0x')
    expect(cell('MUL', COL.evToEbitda)).toHaveClass('tone-good')
    expect(cell('MUL', COL.priceToCf).textContent).toBe('45,6x')
    expect(cell('MUL', COL.priceToCf)).toHaveClass('tone-very-bad')
    expect(cell('BNK', COL.evToEbitda).querySelector('.absent')).not.toBeNull()
    expect(cell('BNK', COL.priceToCf).textContent).toBe('−12,3x')
    expect(cell('BNK', COL.priceToCf)).toHaveClass('tone-very-bad')
  })
})

describe('cellule de potentiel', () => {
  it('objectif sous le cours : « −2,8 % » en couleur neutre, en gras, sans écart absolu', async () => {
    await renderWith([stock({ ticker: 'NEG', upsidePct: -2.8, upside: -9.95 })])
    const c = cell('NEG', COL.upside)
    expect(c).toHaveClass('tone-neutral')
    expect(c.querySelector('.potential')!.textContent).toBe(`−2,8${NBSP}%`)
    expect(c).not.toHaveTextContent('9,95')
  })

  it('fort potentiel : « +24,0 % » très favorable', async () => {
    await renderWith([stock({ ticker: 'UP', upsidePct: 24, upside: 24 })])
    const c = cell('UP', COL.upside)
    expect(c).toHaveClass('tone-very-good')
    expect(c.querySelector('.potential')!.textContent).toBe(`+24,0${NBSP}%`)
  })
})

describe('échelle de couleur', () => {
  it('PEG raisonnable : très favorable', async () => {
    await renderWith([stock({ ticker: 'PEG', peg: 0.8 })])
    expect(cell('PEG', COL.peg)).toHaveClass('tone-very-good')
  })

  it('PER et EPS : défavorables pour un PER de 25 et une perte', async () => {
    await renderWith([stock({ ticker: 'X', pe: 25, eps: -0.42 })])
    expect(cell('X', COL.pe)).toHaveClass('tone-bad')
    expect(cell('X', COL.eps)).toHaveClass('tone-bad')
  })

  it('DIV% non coloré, même élevé', async () => {
    await renderWith([stock({ ticker: 'ZERO', dividendYield: 0 }), stock({ ticker: 'HIGH', dividendYield: 6.2 })])
    const c = cell('ZERO', COL.dividendYield)
    expect(c.textContent).toBe(`0,0${NBSP}%`)
    expect(c.className).not.toMatch(/tone-/)
    expect(cell('HIGH', COL.dividendYield).className).not.toMatch(/tone-/)
  })

  it('colonne sans connotation et valeur absente : pas de cran', async () => {
    await renderWith([stock({ ticker: 'BIG', marketCap: 3e12, peg: null })])
    expect(cell('BIG', COL.marketCap).className).not.toMatch(/tone-/)
    expect(cell('BIG', COL.peg).className).not.toMatch(/tone-/)
    expect(cell('BIG', COL.peg).querySelector('.absent')).not.toBeNull()
  })
})

describe('variation du jour', () => {
  it('hausse : « ▲ +1,8 % » en vert, sans pastille', async () => {
    await renderWith([stock({ ticker: 'UP', dayChangePct: 1.84 })])
    const change = cell('UP', COL.dayChange).querySelector('.change')!
    expect(change.textContent).toBe(`▲ +1,8${NBSP}%`)
    expect(change).toHaveClass('up')
    expect(change).not.toHaveClass('strong')
  })

  it('forte baisse : « ▼ −4,2 % » en rouge, sur pastille', async () => {
    await renderWith([stock({ ticker: 'DOWN', dayChangePct: -4.2 })])
    const change = cell('DOWN', COL.dayChange).querySelector('.change')!
    expect(change.textContent).toBe(`▼ −4,2${NBSP}%`)
    expect(change).toHaveClass('down', 'strong')
  })

  it('stable : « 0,0 % » en Texte 2, sans flèche', async () => {
    await renderWith([stock({ ticker: 'FLAT', dayChangePct: 0.04 })])
    const change = cell('FLAT', COL.dayChange).querySelector('.change')!
    expect(change.textContent).toBe(`0,0${NBSP}%`)
    expect(change).toHaveClass('flat')
  })

  it('variation inconnue : « — »', async () => {
    await renderWith([stock({ ticker: 'NONE', dayChange: null, dayChangePct: null })])
    expect(cell('NONE', COL.dayChange)).toHaveTextContent('—')
  })
})

describe('pied de tableau', () => {
  it('mentionne la source', async () => {
    await renderWith([stock()])
    expect(screen.getByText('Source : Yahoo Finance')).toBeInTheDocument()
  })
})

describe('skeleton', () => {
  it('ligne en attente pendant un chargement : skeleton et nom', async () => {
    await renderWith([stock({ ticker: 'WAIT', name: 'En attente SA', dataStatus: 'unavailable', pe: null, peg: null })], { refreshing: true })
    const row = bodyRows()[0]
    expect(row).toHaveTextContent('En attente SA')
    expect(dataCells(row)[COL.peg].querySelector('.skeleton')).not.toBeNull()
  })

  it('hors chargement : « — »', async () => {
    await renderWith([stock({ ticker: 'GONE', dataStatus: 'unavailable', peg: null })], { refreshing: false })
    const c = cell('GONE', COL.peg)
    expect(c.querySelector('.skeleton')).toBeNull()
    expect(c).toHaveTextContent('—')
  })
})
