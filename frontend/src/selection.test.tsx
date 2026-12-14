/** Sélection des valeurs à structurer depuis le Dashboard (specs screener-table et product-builder). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { STORAGE_KEY, loadProduct } from './product'
import { MARKETS, mockApi, PRODUCT_CONFIG, productPrice, serveIndex, stock } from './test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const SP100 = '/api/markets/us/indices/sp100/stocks'
const NQ100 = '/api/markets/us/indices/nasdaq100/stocks'
const many = (n: number) => Array.from({ length: n }, (_, i) => stock({ ticker: `T${i}`, name: `Société ${i}`, marketCap: 1e12 - i }))

function open(stocks = many(12)) {
  mockApi({
    '/api/markets': MARKETS,
    [SP100]: serveIndex('us', 'sp100', stocks),
    [NQ100]: serveIndex('us', 'nasdaq100', [stock({ ticker: 'ASML', name: 'ASML Holding' })]),
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': (_: string, init?: RequestInit) => productPrice(JSON.parse(String(init!.body)).tickers),
  })
  render(<App />)
}

const box = (name: string) => screen.getByRole('checkbox', { name: `Sélectionner ${name}` })
const bar = () => screen.queryByRole('region', { name: 'Sélection à structurer' })

describe('sélection dans le Dashboard', () => {
  it('limite de dix : les autres cases inactives, avec l’infobulle', async () => {
    open()
    await screen.findByRole('table')
    for (let i = 0; i < 10; i++) await userEvent.click(box(`Société ${i}`))
    expect(bar()).toHaveTextContent('10 valeurs sélectionnées')
    expect(box('Société 10')).toBeDisabled()
    expect(box('Société 10').closest('label')).toHaveAttribute('title', 'Dix sous-jacents au plus')
    expect(box('Société 9')).toBeEnabled() // une case cochée reste décochable
  })

  it('survit au tri ; « Effacer la sélection » la vide', async () => {
    open()
    await screen.findByRole('table')
    await userEvent.click(box('Société 3'))
    await userEvent.click(within(screen.getByRole('table')).getByRole('button', { name: /^PER/ }))
    await waitFor(() => expect(box('Société 3')).toBeChecked())
    await userEvent.click(screen.getByRole('button', { name: 'Effacer la sélection' }))
    expect(box('Société 3')).not.toBeChecked()
    expect(bar()).toBeNull()
  })

  it('changement d’indice : plus aucune valeur cochée', async () => {
    // Scénario « Changement d'indice ».
    open()
    await screen.findByRole('table')
    for (const i of [0, 1, 2]) await userEvent.click(box(`Société ${i}`))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'nasdaq100')
    await screen.findByRole('checkbox', { name: 'Sélectionner ASML Holding' })
    expect(bar()).toBeNull()
  })
})

describe('« Structurer »', () => {
  it('remplace les sous-jacents dans l’ordre coché, garde les paramètres ; retour vers le Dashboard', async () => {
    // Scénarios « Structurer trois valeurs », « Remplacement par une sélection » et « Retour en arrière ».
    const draft = {
      archetype: 'athena', basketMode: 'worst_of', observationFrequency: 'annual',
      autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
      values: {
        maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
        protectionBarrierPct: '60', couponRateAnnualPct: '',
      },
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings: [{ ticker: 'AAPL', name: 'Apple', exchange: null }], draft }))
    open([stock({ ticker: 'AAPL', name: 'Apple' }), stock({ ticker: 'MSFT', name: 'Microsoft' }), stock({ ticker: 'NVDA', name: 'Nvidia' })])
    await screen.findByRole('table')
    for (const name of ['Nvidia', 'Apple', 'Microsoft']) await userEvent.click(box(name))
    expect(bar()).toHaveTextContent('3 valeurs sélectionnées · NVDA · AAPL · MSFT')
    await userEvent.click(screen.getByRole('button', { name: 'Structurer' }))

    expect(window.location.pathname).toBe('/structuration')
    const region = await screen.findByRole('region', { name: 'Sous-jacents' })
    await waitFor(() => expect(within(region).queryAllByRole('row').slice(1).map((r) => r.textContent))
      .toEqual([expect.stringContaining('NVDA'), expect.stringContaining('AAPL'), expect.stringContaining('MSFT')]))
    const stored = loadProduct()!
    expect(stored.underlyings.map((u) => u.ticker)).toEqual(['NVDA', 'AAPL', 'MSFT'])
    expect([stored.draft.archetype, stored.draft.observationFrequency]).toEqual(['athena', 'annual'])

    window.history.back()
    await screen.findByRole('table')
    expect(window.location.pathname).toBe('/')
    expect(loadProduct()!.underlyings.map((u) => u.ticker)).toEqual(['NVDA', 'AAPL', 'MSFT'])
  })

  it('sans produit enregistré : le produit par défaut, sur la sélection', async () => {
    open([stock({ ticker: 'AAPL', name: 'Apple' }), stock({ ticker: 'MSFT', name: 'Microsoft' })])
    await screen.findByRole('table')
    await userEvent.click(box('Microsoft'))
    await userEvent.click(screen.getByRole('button', { name: 'Structurer' }))
    await waitFor(() => expect(loadProduct()?.underlyings.map((u) => u.ticker)).toEqual(['MSFT']))
  })
})
