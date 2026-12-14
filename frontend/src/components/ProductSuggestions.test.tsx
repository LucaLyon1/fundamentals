/** Panneau « Suggestions » du sous-onglet Produit (spec underlying-suggestions). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Suggestion } from '../api'
import App from '../App'
import { STORAGE_KEY, type ProductState } from '../product'
import { MARKETS, mockApi, PRODUCT_CONFIG, productPrice } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const product = (tickers: string[]): ProductState => ({
  underlyings: tickers.map((ticker) => ({ ticker, name: `${ticker} SA`, exchange: 'Paris' })),
  draft: {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '',
    },
  },
})

const suggestion = (ticker: string, overrides: Partial<Suggestion> = {}): Suggestion => ({
  ticker, name: `${ticker} SA`, sector: 'Industrials', currency: 'EUR', correlation: 0.31, volPct: 27.4, peg: 1.4,
  upsidePct: 12.5, ...overrides,
})

/** Ouvre le sous-onglet Produit ; le coupon au pair vaut 9,21 % pour le panier, 11,02 % avec une valeur en plus. */
function open(tickers: string[], extra = 0) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(product(tickers)))
  window.history.replaceState(null, '', '/structuration')
  const sent: Record<string, unknown>[] = []
  mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': (_: string, init?: RequestInit) => {
      const t = JSON.parse(String(init!.body)).tickers as string[]
      return productPrice(t, { fairCouponPct: t.length > tickers.length ? 11.02 : 9.21 })
    },
    '/api/products/diagnosis': { error: 'non demandé ici' },
    '/api/products/suggestions': (_: string, init?: RequestInit) => {
      const body = JSON.parse(String(init!.body))
      sent.push(body)
      const more = Array.from({ length: extra }, (_, i) => suggestion(`S${i}.PA`))
      return { suggestions: [suggestion('HO.PA', { name: 'Thales' }), suggestion('AIR.PA', { volPct: null, peg: 3.1 }), ...more] }
    },
  })
  render(<App />)
  return sent
}

const panel = () => screen.findByRole('region', { name: 'Suggestions' })
const plain = (text: string | null) => (text ?? '').replace(/[   ]/g, ' ')

describe('suggestions', () => {
  it('panier vide : dit d’ajouter une valeur', async () => {
    // Scénario « Panier vide ».
    open([])
    expect(await within(await panel()).findByText('Ajoutez une valeur pour recevoir des suggestions.')).toBeInTheDocument()
  })

  it('mesures, tri et filtre envoyés, ajout en dernière ligne des sous-jacents', async () => {
    // Scénarios « Panier de deux valeurs », « Fenêtre de la volatilité », « Filtre actif », « Ajout ».
    const sent = open(['ASML.AS', 'SAP.DE'])
    const region = await panel()
    const thales = await within(region).findByRole('row', { name: /^Thales/ })
    expect(sent.at(-1)).toEqual({ tickers: ['ASML.AS', 'SAP.DE'], maturityMonths: 36, sort: 'correlation', solid: true, large: true })
    expect(within(region).getByRole('columnheader', { name: 'Vol. 3 ans' })).toBeInTheDocument()
    expect(within(thales).getAllByRole('cell').slice(0, 6).map((c) => plain(c.textContent)))
      .toEqual(['EUR', 'Industrials', '0,31', '27,4 %', '1,4', '+12,5 %'])
    expect(within(within(region).getByRole('row', { name: /^AIR\.PA/ })).getAllByRole('cell')[3]).toHaveTextContent('—')

    const user = userEvent.setup()
    const sorts = within(region).getByRole('combobox', { name: 'Tri des suggestions' })
    expect([...(sorts as HTMLSelectElement).options].map((o) => o.text))
      .toEqual(['Corrélation la plus faible', 'Corrélation la plus élevée', 'PEG le plus bas', 'Potentiel le plus haut'])
    await user.selectOptions(sorts, 'correlation_high')
    await vi.waitFor(() => expect(sent.at(-1)).toMatchObject({ sort: 'correlation_high' }))
    await user.selectOptions(sorts, 'upside')
    await vi.waitFor(() => expect(sent.at(-1)).toMatchObject({ sort: 'upside', solid: true }))
    await user.click(within(region).getByRole('checkbox', { name: 'Fondamentaux solides' }))
    await vi.waitFor(() => expect(sent.at(-1)).toMatchObject({ sort: 'upside', solid: false }))
    await user.click(within(region).getByRole('checkbox', { name: 'Grandes capitalisations' }))
    await vi.waitFor(() => expect(sent.at(-1)).toMatchObject({ solid: false, large: false }))

    await user.click(within(region).getByRole('button', { name: 'Ajouter HO.PA' }))
    const underlyings = screen.getByRole('region', { name: 'Sous-jacents' })
    expect(within(underlyings).getAllByRole('row').at(-1)).toHaveTextContent('HO.PA')
    await vi.waitFor(() => expect(sent.at(-1)).toMatchObject({ tickers: ['ASML.AS', 'SAP.DE', 'HO.PA'] }))
  })

  it('trois par trois : « Voir plus » en ajoute trois, une nouvelle liste repart de trois', async () => {
    // Scénario « Trois par trois ».
    open(['ASML.AS', 'SAP.DE'], 3) // cinq suggestions
    const region = await panel()
    const rows = () => within(region).getAllByRole('row').slice(1)
    await within(region).findByRole('row', { name: /^Thales/ })
    expect(rows()).toHaveLength(3)
    const user = userEvent.setup()
    await user.click(within(region).getByRole('button', { name: 'Voir plus (2 de plus)' }))
    expect(rows()).toHaveLength(5)
    expect(within(region).queryByRole('button', { name: /^Voir plus/ })).toBeNull()
    await user.selectOptions(within(region).getByRole('combobox', { name: 'Tri des suggestions' }), 'peg')
    await vi.waitFor(() => expect(rows()).toHaveLength(3))
  })

  it('« Coupon si ajoutée » : coupon et écart, effacé quand le produit change', async () => {
    // Scénario « Effet sur le coupon ».
    open(['ASML.AS', 'SAP.DE'])
    const region = await panel()
    const user = userEvent.setup()
    await user.click(await within(region).findByRole('button', { name: 'Coupon si HO.PA est ajoutée' }))
    const row = within(region).getByRole('row', { name: /^Thales/ })
    await vi.waitFor(() => expect(plain(row.textContent)).toContain('11,02 % (+1,81 pt)'))

    const protection = screen.getByLabelText('Barrière de protection')
    await user.clear(protection)
    await user.type(protection, '55')
    expect(await within(region).findByRole('button', { name: 'Coupon si HO.PA est ajoutée' })).toBeInTheDocument()
  })
})
