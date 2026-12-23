/** Paramètres simulés et notes des chiffres du Monte Carlo (spec product-monte-carlo). */
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { MonteCarloResult } from '../api'
import { EMPTY_VALUES, type ProductState } from '../product'
import { monteCarloResult, PRODUCT_CONFIG, productStats } from '../test-utils'
import type { MonteCarloState } from '../useProduct'
import { MonteCarloPanel } from './MonteCarloPanel'

const pick = (ticker: string) => ({ ticker, name: `${ticker} SA`, exchange: 'Paris' })
const TICKERS = ['ASML.AS', 'SAP.DE', 'SIE.DE']
const plain = (text: string | null | undefined) => (text ?? '').replace(/[\u202f\u00a0]/g, ' ')

const phoenix = (protection = '60'): ProductState => ({
  underlyings: TICKERS.map(pick),
  draft: {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: { ...EMPTY_VALUES, maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: protection, couponRateAnnualPct: '' },
  },
})

/** Panneau rendu sur un résultat déjà simulé ; `current` est le produit en cours, `stale` s'il a changé depuis. */
function show(simulated: ProductState, result: MonteCarloResult, current = simulated, stale = false) {
  const mc: MonteCarloState = {
    paths: 20000, setPaths: vi.fn(), run: vi.fn(), running: null, error: null, ready: true, result, simulated, stale,
  }
  render(<MonteCarloPanel state={current} config={PRODUCT_CONFIG} mc={mc} />)
}

/** Paires libellé → valeur de la liste des paramètres simulés. */
function parameters(): Record<string, string> {
  const list = screen.getByRole('region', { name: 'Paramètres simulés' })
  return Object.fromEntries(within(list).getAllByRole('term').map((dt) => [dt.textContent, plain(dt.nextElementSibling!.textContent)]))
}

const note = (label: string) => plain(screen.getByText(label).parentElement!.querySelector('.product-kpi-note')?.textContent)

describe('paramètres simulés', () => {
  it('Phoenix worst-of : les lignes de la Comparaison, sans plancher, cap ni bonus', () => {
    show(phoenix(), monteCarloResult(TICKERS))
    expect(parameters()).toEqual({
      'Sous-jacents': 'ASML.AS, SAP.DE, SIE.DE', 'Mécanisme': 'Autocall Phoenix', 'Panier': 'Worst-of', 'Maturité': '3 ans',
      'Observations': 'Trimestrielle', 'Barrière de rappel': '100 %', 'Dégressivité': '0 pts par constat',
      'Barrière de coupon': '70 %, mémoire', 'Barrière de protection': '60 % à maturité', 'Coupon saisi': 'au pair',
    })
  })

  it('discount : observé à l’échéance, avec son cap', () => {
    const state: ProductState = {
      underlyings: [pick('ASML.AS')],
      draft: { ...phoenix().draft, archetype: 'discount_certificate', values: { ...EMPTY_VALUES, maturityMonths: '12', capPct: '100' } },
    }
    const r = monteCarloResult(['ASML.AS'])
    show(state, { ...r, terms: { ...r.terms, archetype: 'discount_certificate', maturityMonths: 12, observationFrequency: null,
      autocallBarrierPct: null, couponBarrierPct: null, protectionBarrierPct: null, capPct: 100 },
    stats: productStats({ fairCouponPct: null, fairPricePct: 94.2, earlyRecallProbability: null, expectedLifeYears: 1 }) })
    const shown = parameters()
    expect(shown).toMatchObject({ 'Sous-jacents': 'ASML.AS', 'Mécanisme': 'Discount', 'Maturité': '1 an',
      'Observations': 'À l’échéance', 'Cap': '100 %' })
    expect(Object.keys(shown)).not.toContain('Barrière de protection')
    expect(note('Prix juste')).toBe('cap 100 %')
  })
})

describe('paramètre de chaque indicateur', () => {
  it('notes d’un Phoenix, perte moyenne gardée', () => {
    show(phoenix(), monteCarloResult(TICKERS, 20000, { stats: productStats({ meanLossPct: 31 }) }))
    expect(note('Rappel anticipé')).toBe('barrière de rappel 100 %')
    expect(note('Perte en capital')).toBe('protection 60 % à maturité · perte moyenne 31,0 %')
    expect(note('Durée de vie espérée')).toBe('17 mois, sur 36 au plus')
    expect(note('Coupon au pair')).toBe('barrière de coupon 70 %, trimestriel')
  })
})

describe('résultat périmé', () => {
  it('paramètre changé marqué, avec sa valeur en cours ; les autres non', () => {
    show(phoenix('60'), monteCarloResult(TICKERS), phoenix('65'), true)
    const list = screen.getByRole('region', { name: 'Paramètres simulés' })
    const changed = list.querySelectorAll('.is-changed')
    expect(changed).toHaveLength(1)
    expect(plain(changed[0].textContent)).toBe('Barrière de protection60 % à maturitéen cours : 65 % à maturité')
  })
})
