/** Zone « Suggestions pour ce panier » du panneau Sous-jacents (spec underlying-suggestions). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Suggestion } from '../api'
import App from '../App'
import { EMPTY_VALUES, STORAGE_KEY, type ProductState } from '../product'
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
      ...EMPTY_VALUES, maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '',
    },
  },
})

const suggestion = (ticker: string, overrides: Partial<Suggestion> = {}): Suggestion => ({
  ticker, name: `${ticker} SA`, sector: 'Industrials', currency: 'EUR', correlation: 0.31, volPct: 27.4, peg: 1.4,
  upsidePct: 12.5, kind: 'stock', ...overrides,
})

/** Ouvre le sous-onglet Produit ; le coupon au pair vaut 9,21 % pour le panier, 11,02 % avec une valeur en plus. Un
 * discount a un prix juste de 92 %, 89,50 % avec une valeur en plus. */
function open(tickers: string[], extra = 0, discount = false, suggestionsOpen = true, indices = false) {
  const stored = product(tickers)
  if (indices) stored.underlyings = stored.underlyings.map((u) => ({ ...u, kind: 'index' as const }))
  if (suggestionsOpen) localStorage.setItem('fundamentals.suggestions.open', 'true')
  if (discount) stored.draft = { ...stored.draft, archetype: 'discount_certificate', values: { ...stored.draft.values, maturityMonths: '12', capPct: '100' } }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(stored))
  window.history.replaceState(null, '', '/structuration')
  const sent: Record<string, unknown>[] = []
  mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': (_: string, init?: RequestInit) => {
      const t = JSON.parse(String(init!.body)).tickers as string[]
      const added = t.length > tickers.length
      return productPrice(t, discount ? { fairCouponPct: null, fairPricePct: added ? 89.5 : 92 } : { fairCouponPct: added ? 11.02 : 9.21 })
    },
    '/api/products/diagnosis': { error: 'non demandé ici' },
    '/api/products/suggestions': (_: string, init?: RequestInit) => {
      const body = JSON.parse(String(init!.body))
      sent.push(body)
      const more = Array.from({ length: extra }, (_, i) => suggestion(`S${i}.PA`))
      if (indices) {
        return { suggestions: [suggestion('^N225', { name: 'Nikkei 225', kind: 'index', currency: 'JPY', sector: null, peg: null, upsidePct: null })] }
      }
      return { suggestions: [suggestion('HO.PA', { name: 'Thales' }), suggestion('AIR.PA', { volPct: null, peg: 3.1 }), ...more] }
    },
  })
  render(<App />)
  return sent
}

const panel = () => screen.findByRole('region', { name: 'Suggestions pour ce panier' })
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
    const thales = await within(region).findByRole('row', { name: /Thales/ })
    expect(sent.at(-1)).toEqual({ tickers: ['ASML.AS', 'SAP.DE'], maturityMonths: 36, sort: 'correlation', solid: true, large: true })
    expect(within(region).getByRole('columnheader', { name: 'Vol. 3 ans' })).toBeInTheDocument()
    expect(within(thales).getAllByRole('cell').slice(1, 7).map((c) => plain(c.textContent)))
      .toEqual(['EUR', 'Industrials', '0,31', '27,4 %', '1,4', '+12,5 %'])
    expect(within(within(region).getByRole('row', { name: /AIR\.PA SA/ })).getAllByRole('cell')[4]).toHaveTextContent('—')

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
    expect(within(underlyings).getAllByRole('row').filter((r) => !region.contains(r)).at(-1)).toHaveTextContent('HO.PA')
    await vi.waitFor(() => expect(sent.at(-1)).toMatchObject({ tickers: ['ASML.AS', 'SAP.DE', 'HO.PA'] }))
  })

  it('trois par trois : « Voir plus » en ajoute trois, une nouvelle liste repart de trois', async () => {
    // Scénario « Trois par trois ».
    open(['ASML.AS', 'SAP.DE'], 3) // cinq suggestions
    const region = await panel()
    const rows = () => within(region).getAllByRole('row').slice(1)
    await within(region).findByRole('row', { name: /Thales/ })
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
    const row = within(region).getByRole('row', { name: /Thales/ })
    await vi.waitFor(() => expect(plain(row.textContent)).toContain('11,02 % (+1,81 pt)'))

    const protection = screen.getByLabelText('Barrière de protection')
    await user.clear(protection)
    await user.type(protection, '55')
    expect(await within(region).findByRole('button', { name: 'Coupon si HO.PA est ajoutée' })).toBeInTheDocument()
  })

  it('discount : « Prix si ajoutée » et écart au prix juste en cours', async () => {
    // Scénario « Effet sur le prix d'un discount ».
    open(['ASML.AS', 'SAP.DE'], 0, true)
    const region = await panel()
    await userEvent.click(await within(region).findByRole('button', { name: 'Prix si HO.PA est ajoutée' }))
    expect(within(region).getByRole('columnheader', { name: 'Prix si ajoutée' })).toBeInTheDocument()
    const row = within(region).getByRole('row', { name: /Thales/ })
    await vi.waitFor(() => expect(plain(row.textContent)).toContain('89,50 % (−2,50 pt)'))
  })

  it('repliée par défaut : une ligne « Afficher », aucune suggestion demandée', async () => {
    // Scénario « Première ouverture du sous-onglet ».
    const sent = open(['ASML.AS', 'SAP.DE'], 0, false, false)
    const region = await panel()
    const toggle = within(region).getByRole('button', { name: 'Afficher' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await new Promise((r) => setTimeout(r, 700)) // au-delà du délai de calcul du produit
    expect(within(region).queryByRole('table')).toBeNull()
    expect(sent).toHaveLength(0)
  })

  it('ouverture : suggestions demandées puis affichées, « Masquer », choix gardé', async () => {
    // Scénarios « Ouverture » et « Choix gardé ».
    const sent = open(['ASML.AS', 'SAP.DE'], 0, false, false)
    const region = await panel()
    await userEvent.click(within(region).getByRole('button', { name: 'Afficher' }))
    expect(await within(region).findByRole('row', { name: /Thales/ })).toBeInTheDocument()
    expect(sent).toHaveLength(1)
    expect(within(region).getByRole('button', { name: 'Masquer' })).toHaveAttribute('aria-expanded', 'true')
    expect(localStorage.getItem('fundamentals.suggestions.open')).toBe('true')
  })

  it('pas un second panneau : la zone est dans le panneau Sous-jacents, titrée en libellé de groupe', async () => {
    // Scénario « Pas un second panneau ».
    open(['ASML.AS', 'SAP.DE'])
    const region = await panel()
    expect(screen.getByRole('region', { name: 'Sous-jacents' })).toContainElement(region)
    expect(within(region).getByRole('heading', { level: 3, name: 'Suggestions pour ce panier' })).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 2 }).slice(0, 2).map((h) => h.textContent)).toEqual(['Sous-jacents', 'Mécanisme'])
  })

  it('bouton en tête de ligne, et ligne ajoutée mise en évidence deux secondes', async () => {
    // Scénarios « Bouton en tête de ligne » et « Ajout ».
    open(['ASML.AS', 'SAP.DE'])
    const region = await panel()
    const thales = await within(region).findByRole('row', { name: /Thales/ })
    const first = within(thales).getAllByRole('cell')[0]
    expect(within(first).getByRole('button', { name: 'Ajouter HO.PA' })).toBeInTheDocument()
    expect(first.compareDocumentPosition(within(thales).getByRole('rowheader')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()

    await userEvent.click(within(first).getByRole('button', { name: 'Ajouter HO.PA' }))
    const last = () => within(screen.getByRole('region', { name: 'Sous-jacents' })).getAllByRole('row')
      .filter((r) => !region.contains(r)).at(-1)!
    expect(last()).toHaveTextContent('HO.PA')
    expect(last()).toHaveClass('is-added')
    await vi.waitFor(() => expect(last()).not.toHaveClass('is-added'), { timeout: 3000 })
  })

  it('panier d’indices : tris par corrélation seuls, sans filtres ni PEG ; un indice ajouté porte la marque « Indice »', async () => {
    // Scénarios « Contrôles d'un panier d'indices » et « Indice ajouté ».
    const sent = open(['^STOXX50E', '^GSPC'], 0, false, true, true)
    const region = await panel()
    const nikkei = await within(region).findByRole('row', { name: /Nikkei 225/ })
    expect(sent.at(-1)!.sort).toBe('correlation')
    const sorts = within(region).getByRole('combobox', { name: 'Tri des suggestions' })
    expect(within(sorts).getAllByRole('option').map((o) => o.textContent)).toEqual(['Corrélation la plus faible', 'Corrélation la plus élevée'])
    expect(within(region).queryByRole('checkbox')).toBeNull()
    expect(within(region).getByRole('columnheader', { name: 'Indice' })).toBeInTheDocument()
    expect(within(region).queryByRole('columnheader', { name: 'PEG' })).toBeNull()
    expect(within(nikkei).getAllByRole('cell').map((c) => plain(c.textContent)).slice(1, 4)).toEqual(['JPY', '0,31', '27,4 %'])

    await userEvent.click(within(nikkei).getByRole('button', { name: 'Ajouter ^N225' }))
    const last = within(screen.getByRole('region', { name: 'Sous-jacents' })).getAllByRole('row').filter((r) => !region.contains(r)).at(-1)!
    expect(last).toHaveTextContent('^N225')
    // Entré comme indice : la marque « Indice » de la ligne vient ensuite du calcul, qui lit le type de la fiche.
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).underlyings.at(-1)).toMatchObject({ ticker: '^N225', kind: 'index' })
  })
})
