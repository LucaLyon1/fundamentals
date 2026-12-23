/** Variantes gardées du produit (spec product-comparison) : conservation dans le navigateur, lettres. */
import { afterEach, describe, expect, it } from 'vitest'
import { freeLetter, loadVariants, saveVariants, VARIANTS_KEY, type Variant } from './product'
import {
  defaultDraft, dividendError, draftErrors, EMPTY_VALUES, familyOf, loadProduct, productRequest, STORAGE_KEY,
  switchArchetype, toParams, type ProductDraft, type ProductState,
} from './product'
import { PRODUCT_CONFIG } from './test-utils'

afterEach(() => localStorage.clear())

const state = (protection: string): ProductState => ({
  underlyings: [{ ticker: 'ASML.AS', name: 'ASML', exchange: 'Amsterdam' }],
  draft: {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      ...EMPTY_VALUES, maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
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

describe('mécanismes et familles (spec product-mechanisms)', () => {
  const values = (d: ProductDraft) => d.values

  it('changer de famille prend les défauts du nouveau mécanisme, mode de panier gardé', () => {
    const phoenix = { ...defaultDraft(PRODUCT_CONFIG), basketMode: 'equally_weighted' as const }
    phoenix.values.maturityMonths = '48'
    const note = switchArchetype(phoenix, PRODUCT_CONFIG, 'capital_protected_note')
    expect(familyOf(note.archetype)).toBe('protection')
    expect([values(note).maturityMonths, values(note).capitalProtectionFloorPct, note.basketMode])
      .toEqual(['60', '100', 'equally_weighted'])
  })

  it('dans la famille : paramètres communs saisis gardés, les autres à leur défaut', () => {
    const phoenix = defaultDraft(PRODUCT_CONFIG)
    phoenix.values.maturityMonths = '48'
    phoenix.values.protectionBarrierPct = '55'
    const brc = switchArchetype(phoenix, PRODUCT_CONFIG, 'barrier_reverse_convertible')
    expect([values(brc).maturityMonths, values(brc).protectionBarrierPct]).toEqual(['48', '55'])
    const discount = switchArchetype(phoenix, PRODUCT_CONFIG, 'discount_certificate')
    expect([values(discount).maturityMonths, values(discount).capPct]).toEqual(['48', '100'])
    expect(toParams(discount, 3)).toEqual({ archetype: 'discount_certificate', basketMode: 'worst_of',
      maturityMonths: 48, capPct: 100 })
    const shark = switchArchetype(defaultDraft(PRODUCT_CONFIG, 'capital_protected_note'), PRODUCT_CONFIG, 'shark_fin')
    expect([values(shark).maturityMonths, values(shark).knockOutBarrierPct, shark.barrierObservation])
      .toEqual(['24', '140', 'european'])  // 60 mois, défaut du capital protégé, non saisi
    const typed = defaultDraft(PRODUCT_CONFIG, 'capital_protected_note')
    typed.values.maturityMonths = '36'
    expect(values(switchArchetype(typed, PRODUCT_CONFIG, 'shark_fin')).maturityMonths).toBe('36')
  })

  it('validation : maturité libre sans fréquence, cap sous le bonus refusé', () => {
    const discount = defaultDraft(PRODUCT_CONFIG, 'discount_certificate')
    discount.values.maturityMonths = '20'
    expect(draftErrors(discount, PRODUCT_CONFIG)).toEqual({})
    const bonus = defaultDraft(PRODUCT_CONFIG, 'bonus_certificate')
    bonus.values.capPct = '110'
    expect(draftErrors(bonus, PRODUCT_CONFIG)).toEqual({ capPct: 'Ne peut être sous le bonus' })
    const shark = defaultDraft(PRODUCT_CONFIG, 'shark_fin')
    shark.values.knockOutBarrierPct = '100'
    expect(draftErrors(shark, PRODUCT_CONFIG).knockOutBarrierPct).toBe('De 101 à 200 %')
  })

  it('brouillon Phoenix enregistré avant les nouveaux champs : toujours valide', () => {
    const old = state('60')
    const legacy = { ...old, draft: { ...old.draft, values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '' } } }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(legacy))
    const loaded = loadProduct()!
    expect(loaded.draft.values.protectionBarrierPct).toBe('60')
    expect(loaded.draft.values.capPct).toBe('')
    expect(draftErrors(loaded.draft, PRODUCT_CONFIG)).toEqual({})
  })
})

describe('dividende saisi (spec product-builder)', () => {
  const withIndex = (dividendPct?: string): ProductState => {
    const s = state('60')
    return { ...s, underlyings: [{ ticker: '^STOXX50E', name: 'EURO STOXX 50', exchange: 'Zurich', kind: 'index', dividendPct },
      ...s.underlyings] }
  }
  const params = (s: ProductState) => JSON.parse(productRequest(s, PRODUCT_CONFIG)!).params

  it('une saisie de 5 % entre dans la requête ; vide, l\'estimation reste', () => {
    // Scénarios « Décrément saisi » et « Retour à l'estimation ».
    expect(params(withIndex('5')).dividends).toEqual({ '^STOXX50E': 5 })
    expect(params(withIndex('0')).dividends).toEqual({ '^STOXX50E': 0 })
    expect(params(withIndex('')).dividends).toBeUndefined()
    expect(params(withIndex()).dividends).toBeUndefined()
  })

  it('20 % : requête nulle et erreur « dividende : de 0 à 15 % »', () => {
    // Scénario « Dividende saisi trop haut ».
    expect(productRequest(withIndex('20'), PRODUCT_CONFIG)).toBeNull()
    expect(dividendError('20')).toBe('dividende : de 0 à 15 %')
    expect(dividendError('abc')).toBe('Nombre attendu')
    expect(dividendError('2,5')).toBeNull()
  })

  it('un sous-jacent retiré emporte son dividende saisi', () => {
    const s = withIndex('5')
    const removed = { ...s, underlyings: s.underlyings.filter((u) => u.ticker !== '^STOXX50E') }
    expect(params(removed).dividends).toBeUndefined()
  })

  it('produit stocké sans type ni dividende : relu ; avec un dividende saisi : gardé', () => {
    // Scénario « Dividende saisi gardé ».
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state('60')))
    expect(loadProduct()!.underlyings[0]).toEqual({ ticker: 'ASML.AS', name: 'ASML', exchange: 'Amsterdam' })
    localStorage.setItem(STORAGE_KEY, JSON.stringify(withIndex('5')))
    expect(loadProduct()!.underlyings[0]).toMatchObject({ kind: 'index', dividendPct: '5' })
  })
})
