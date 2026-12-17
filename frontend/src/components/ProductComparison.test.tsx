/** Variantes gardées et sous-onglet Comparaison de l'onglet Structuration (spec product-comparison). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ProductParams } from '../api'
import App from '../App'
import { EMPTY_VALUES, STORAGE_KEY, VARIANTS_KEY, type ProductState, type Variant } from '../product'
import { MARKETS, mockApi, PRODUCT_CONFIG, productDiagnosis, productPrice, productStats } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const pick = (ticker: string) => ({ ticker, name: `${ticker} SA`, exchange: 'Paris' })
const product = (protection = '60', tickers = ['ASML.AS', 'SAP.DE']): ProductState => ({
  underlyings: tickers.map(pick),
  draft: {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      ...EMPTY_VALUES, maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: protection, couponRateAnnualPct: '',
    },
  },
})

/** Ouvre une page de Structuration : produit en cours et variantes enregistrés ; le coupon au pair suit la protection. */
function open(path: string, variants: Variant[] = []) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(product()))
  localStorage.setItem(VARIANTS_KEY, JSON.stringify(variants))
  window.history.replaceState(null, '', path)
  mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': (_: string, init?: RequestInit) => productPrice(JSON.parse(String(init!.body)).tickers),
    '/api/products/diagnosis': (_: string, init?: RequestInit) => {
      const b = JSON.parse(String(init!.body)) as { tickers: string[]; params: ProductParams }
      if (b.tickers.includes('BAD.PA')) return productDiagnosis(b.tickers, { error: 'données manquantes pour BAD.PA', stats: null })
      if (b.params.archetype === 'shark_fin') {
        const d = productDiagnosis(b.tickers)
        return { ...d, terms: { ...d.terms, archetype: 'shark_fin' as const, autocallBarrierPct: null, protectionBarrierPct: null },
          stats: productStats({ fairCouponPct: null, fairParticipationPct: 62, earlyRecallProbability: null, couponRatio: null }) }
      }
      const low = b.params.protectionBarrierPct === 55
      return productDiagnosis(b.tickers, {
        stats: productStats({ fairCouponPct: low ? 8.4 : 9.21 }),
        ...(low ? { profile: { label: 'prudent' as const, score: 1, factors: [{ id: 'volatility' as const, value: 22.5, level: 0 as const }, { id: 'loss' as const, value: 7.1, level: 1 as const }] } } : {}),
      })
    },
  })
  return render(<App />)
}

const keepButton = () => screen.findByRole('button', { name: 'Garder comme variante' })
/** Espaces typographiques de format.ts ramenées à des espaces simples. */
const plain = (text: string | null) => (text ?? '').replace(/[\u00a0\u2009\u202f]/g, ' ')
const stored = () => JSON.parse(localStorage.getItem(VARIANTS_KEY) ?? '[]') as Variant[]

describe('garder une variante', () => {
  it('première variante B, confirmation avec lien ; conservée au rechargement et après « Nouveau produit »', async () => {
    // Scénarios « Première variante » et « Rechargement ».
    const { unmount } = open('/structuration')
    await userEvent.click(await keepButton())
    const status = await screen.findByText(/^Variante B gardée/)
    expect(within(status).getByRole('link', { name: 'Comparer' })).toHaveAttribute('href', '/structuration/comparaison')
    expect(stored().map((v) => v.letter)).toEqual(['B'])
    await userEvent.click(screen.getByRole('button', { name: 'Nouveau produit' }))
    expect(stored().map((v) => v.letter)).toEqual(['B'])
    unmount()
    window.history.replaceState(null, '', '/structuration/comparaison')
    render(<App />)
    expect(await screen.findByRole('columnheader', { name: /Variante B/ })).toBeInTheDocument()
  })

  it('trois variantes : bouton inactif, infobulle', async () => {
    // Scénario « Limite de trois ».
    open('/structuration', (['B', 'C', 'D'] as const).map((letter) => ({ letter, state: product() })))
    const button = await keepButton()
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('title', 'Trois variantes au plus : retirez-en une dans la Comparaison')
  })
})

describe('comparaison', () => {
  it('sans variante : dit comment en garder une', async () => {
    // Scénario « Aucune variante ».
    open('/structuration/comparaison')
    expect(await screen.findByText('Gardez une variante depuis le sous-onglet Produit pour la comparer au produit en cours.'))
      .toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('colonnes A et variantes, valeur différente marquée, coupons comparés, colonne incalculable', async () => {
    // Scénarios « Valeur différente du produit en cours », « Coupons comparés » et « Colonne incalculable ».
    open('/structuration/comparaison', [
      { letter: 'B', state: product('55') },
      { letter: 'C', state: product('60', ['ASML.AS', 'BAD.PA']) },
    ])
    const table = await screen.findByRole('table')
    expect(within(table).getAllByRole('columnheader').slice(1).map((h) => h.textContent?.replace(/Reprendre×|Indisponible.*$/g, '')))
      .toEqual(['A En cours', 'B Variante B', 'C Variante C'])
    const protection = within(table).getByRole('row', { name: /^Barrière de protection/ })
    const cells = within(protection).getAllByRole('cell')
    expect(cells.map((c) => c.textContent)).toEqual(['60 % à maturité', '55 % à maturité', '60 % à maturité'])
    expect(cells.map((c) => c.classList.contains('is-different'))).toEqual([true, true, false])
    expect(cells[0]).toHaveAccessibleName('60 % à maturité, différent d’une variante')
    expect(cells[1]).toHaveAccessibleName('55 % à maturité, différent du produit en cours')
    const maturity = within(table).getByRole('row', { name: /^Maturité/ })
    expect(within(maturity).getAllByRole('cell').some((c) => c.classList.contains('is-different'))).toBe(false)
    const coupon = within(table).getByRole('row', { name: /^Au pair/ })
    await within(coupon).findByText(/^8,40.%.par an$/)
    expect(within(coupon).getAllByRole('cell').map((c) => plain(c.textContent))).toEqual(['9,21 % par an', '8,40 % par an', '—'])
    expect(await within(table).findByText('Indisponible : données manquantes pour BAD.PA')).toBeInTheDocument()
    expect(screen.getAllByRole('img', { name: /Probabilités de rappel et de coupon/ })).toHaveLength(2)
    // Profil du produit de chaque colonne, sur les mêmes cartes que le Diagnostic.
    expect(within(screen.getByRole('group', { name: 'Profil · En cours' })).getByText('Équilibré')).toHaveClass('tone-neutral')
    const profileB = screen.getByRole('group', { name: 'Profil · Variante B' })
    expect(within(profileB).getByText('Prudent')).toHaveClass('tone-good')
    expect(within(profileB).getByText('1 point sur 4')).toBeInTheDocument()
    expect(within(screen.getByRole('group', { name: 'Profil · Variante C' })).queryByText('Équilibré')).toBeNull()
  })

  it('Phoenix face à un shark fin : coupon sous A, participation sous B, rappel « — », paramètres de chacun', async () => {
    // Scénario « Mécanismes différents ».
    const shark = product()
    shark.draft = { ...shark.draft, archetype: 'shark_fin', values: { ...shark.draft.values, maturityMonths: '36',
      capitalProtectionFloorPct: '100', knockOutBarrierPct: '130', rebatePct: '5' } }
    open('/structuration/comparaison', [{ letter: 'B', state: shark }])
    const table = await screen.findByRole('table')
    const row = (name: string) => within(within(table).getByRole('row', { name: new RegExp(`^${name}`) })).getAllByRole('cell')
      .map((c) => plain(c.textContent))
    await within(table).findByText(/^participation 62,00/)
    expect(row('Au pair')).toEqual(['9,21 % par an', 'participation 62,00 %'])
    expect(row('Rappel anticipé')).toEqual(['72,0 %', '—'])
    expect(row('Mécanisme')).toEqual(['Autocall Phoenix', 'Shark fin'])
    expect(row('Barrière désactivante')).toEqual(['—', '130 % à maturité'])
    expect(row('Barrière de protection')).toEqual(['60 % à maturité', '—'])
    expect(within(table).queryByRole('row', { name: /^Cap/ })).toBeNull()  // sans objet pour les deux
    expect(screen.getByText('À l’échéance seulement')).toBeInTheDocument()
  })

  it('valeur seule : corrélation non notée à sa place ; après « Retirer », pas de résultat de B sous C', async () => {
    // Scénarios « Profils de deux produits » (rangées alignées) et « Retirer ».
    open('/structuration/comparaison', [{ letter: 'B', state: product('55') }, { letter: 'C', state: product('60', ['ASML.AS']) }])
    await screen.findByRole('table')
    const coupon = () => within(screen.getByRole('table')).getByRole('row', { name: /^Au pair/ })
    await within(coupon()).findByText(/^8,40.%.par an$/)
    const profileC = await screen.findByRole('group', { name: 'Profil · Variante C' })
    await within(profileC).findByText('Équilibré')
    expect(within(profileC).getAllByRole('listitem').map((li) => li.querySelector('.product-factor-name')?.textContent))
      .toEqual(['Volatilité 1 an moyenne', 'Corrélation moyenne', 'Perte en capital'])
    expect(within(profileC).getByText('non notée : valeur seule')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Retirer la variante B' }))
    expect(plain(within(coupon()).getAllByRole('cell')[1].textContent)).not.toContain('8,40')
    await vi.waitFor(() => expect(within(coupon()).getAllByText(/^9,21.%.par an$/)).toHaveLength(2))
  })

  it('« Reprendre » ouvre le Produit sur la variante ; « Retirer » la supprime', async () => {
    // Scénarios « Reprendre » et « Retirer ».
    open('/structuration/comparaison', [{ letter: 'B', state: product('55') }, { letter: 'C', state: product('50') }])
    await userEvent.click(await screen.findByRole('button', { name: 'Retirer la variante B' }))
    expect(stored().map((v) => v.letter)).toEqual(['C'])
    expect(screen.queryByRole('columnheader', { name: /Variante B/ })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Reprendre la variante C' }))
    expect(window.location.pathname).toBe('/structuration')
    expect(await screen.findByLabelText('Barrière de protection')).toHaveValue('50')
    expect(stored().map((v) => v.letter)).toEqual(['C'])
  })
})
