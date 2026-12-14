/** Variantes gardées du produit (spec product-comparison) : conservation dans le navigateur, lettres. */
import { afterEach, describe, expect, it } from 'vitest'
import { freeLetter, loadVariants, saveVariants, VARIANTS_KEY, type Variant } from './product'
import type { ProductState } from './product'

afterEach(() => localStorage.clear())

const state = (protection: string): ProductState => ({
  underlyings: [{ ticker: 'ASML.AS', name: 'ASML', exchange: 'Amsterdam' }],
  draft: {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: protection, couponRateAnnualPct: '',
    },
  },
})

describe('variantes', () => {
  it('aller-retour, dans l’ordre des lettres', () => {
    const variants: Variant[] = [{ letter: 'C', state: state('50') }, { letter: 'B', state: state('55') }]
    saveVariants(variants)
    expect(loadVariants().map((v) => [v.letter, v.state.draft.values.protectionBarrierPct])).toEqual([['B', '55'], ['C', '50']])
  })

  it('entrée illisible ignorée, les autres gardées ; stockage absent ou corrompu', () => {
    localStorage.setItem(VARIANTS_KEY, JSON.stringify([{ letter: 'B', state: { underlyings: 'x' } }, { letter: 'C', state: state('60') }, { letter: 'Z', state: state('60') }]))
    expect(loadVariants().map((v) => v.letter)).toEqual(['C'])
    localStorage.setItem(VARIANTS_KEY, '{oops')
    expect(loadVariants()).toEqual([])
    localStorage.clear()
    expect(loadVariants()).toEqual([])
  })

  it('première lettre libre ; aucune à trois', () => {
    expect(freeLetter([])).toBe('B')
    expect(freeLetter([{ letter: 'C', state: state('60') }])).toBe('B')
    expect(freeLetter([{ letter: 'B', state: state('60') }, { letter: 'C', state: state('60') }])).toBe('D')
    expect(freeLetter(['B', 'C', 'D'].map((l) => ({ letter: l as Variant['letter'], state: state('60') })))).toBeNull()
  })
})
