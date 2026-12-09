/** Phrases de la carte « Le produit en clair » (spec product-structurer), sur les chiffres des scénarios. */
import { describe, expect, it } from 'vitest'
import { keyFigures, lossSentences, pastSentence, priceSentence, productLine, receiveSentences } from './productSummary'
import type { ProductStats, ProductSummaryCard, ProductTerms, Underlying } from './terminalTypes'

const plain = (text: string) => text.replace(/[  ]/g, ' ')

function stock(ticker: string, name: string): Underlying {
  return { ticker, name, currency: 'EUR', initialLevel: 100, initialDate: '2026-12-08', vol252: 25, dividendYield: 2 }
}

const STATS: ProductStats = {
  fairCouponPct: 8.2, fairParticipationPct: null, noFairValue: false, referenceCouponPct: 8.2, valueAtCouponPct: 100,
  earlyRecallProbability: 64, expectedLifeYears: 1.4, lossProbability: 18, meanLossPct: 31,
  protectionBreachProbability: 18, couponRatio: 80, repaymentP10: 55, repaymentP50: 100, repaymentP90: 100,
  observations: [],
}

const PHOENIX: ProductTerms = {
  archetype: 'autocall_phoenix', basketMode: 'worst_of', maturityMonths: 36, observationFrequency: 'quarterly',
  autocallBarrierPct: 100, autocallStepDownPct: 0, couponBarrierPct: 70, memoryCoupon: false,
  protectionBarrierPct: 60, barrierObservation: 'european', couponRateAnnualPct: null,
  capitalProtectionFloorPct: null, defaults: [],
}

function card(params: Partial<ProductTerms> = {}, more: Partial<ProductSummaryCard> = {}): ProductSummaryCard {
  return {
    id: 'product-x-summary', type: 'ProductSummaryCard', title: 'Le produit en clair', subjects: ['ASML.AS', 'SAP.DE', 'MC.PA'],
    epistemicKind: 'facts', productId: 'product-x', basketId: 'basket-x', disclaimer: 'Simulation indicative',
    params: { ...PHOENIX, ...params },
    underlyings: [stock('ASML.AS', 'ASML'), stock('SAP.DE', 'SAP'), stock('MC.PA', 'LVMH')],
    stats: STATS, lossExample: { performance: -50, redemption: 50, american: false },
    backtest: null, backtestNote: 'historique commun trop court pour le backtest',
    ...more,
  } as ProductSummaryCard
}

describe('Ce que l’on reçoit', () => {
  it('Phoenix worst-of : coupon, condition, remboursement anticipé et durée', () => {
    const text = receiveSentences(card()).map(plain)
    expect(text).toEqual([
      'Vous recevez 8,2 % par an, versé chaque trimestre tant que la moins performante des 3 valeurs reste au-dessus '
        + 'de 70 % de son niveau de départ.',
      'Le produit s’arrête avec le coupon dès qu’elle revient à 100 % de son niveau de départ à une date '
        + 'd’observation : c’est le remboursement anticipé.',
      'Il dure au plus 3 ans.',
    ])
    expect(plain(productLine(card()))).toBe('Autocall Phoenix worst-of · 3 ans · ASML.AS, SAP.DE, MC.PA')
  })

  it('Effet mémoire : le coupon manqué est rattrapé', () => {
    expect(receiveSentences(card({ memoryCoupon: true }))[1])
      .toBe('Un coupon manqué est rattrapé à la date suivante où la condition est remplie (effet mémoire).')
  })

  it('Note à capital protégé : plancher et participation à la hausse du panier', () => {
    const note = card({ archetype: 'capital_protected_note', basketMode: 'equally_weighted', maturityMonths: 60,
      capitalProtectionFloorPct: 95, protectionBarrierPct: null, couponBarrierPct: null, autocallBarrierPct: null },
    { stats: { ...STATS, fairCouponPct: null, referenceCouponPct: null, fairParticipationPct: 62,
      earlyRecallProbability: null }, lossExample: null })
    expect(receiveSentences(note).map(plain))
      .toEqual(['Dans 5 ans, vous récupérez au moins 95 % du nominal, plus 62 % de la hausse du panier.'])
    expect(lossSentences(note).map(plain)).toEqual(['Au pire, vous récupérez 95 % du nominal à l’échéance.'])
  })

  it('Athena : coupons cumulés versés quand le produit s’arrête', () => {
    const [first] = receiveSentences(card({ archetype: 'athena', couponBarrierPct: null })).map(plain)
    expect(first).toBe('Vous recevez 8,2 % par année écoulée, cumulés et versés en une fois quand le produit '
      + 's’arrête : dès que la moins performante des 3 valeurs revient à 100 % de son niveau de départ à une date '
      + 'd’observation (remboursement anticipé), ou à l’échéance si elle finit au-dessus de son seuil de rappel.')
  })

  it('Reverse convertible sur une valeur : la valeur nommée, jamais « la moins performante »', () => {
    const brc = card({ archetype: 'barrier_reverse_convertible', basketMode: 'single', maturityMonths: 12,
      autocallBarrierPct: null, couponBarrierPct: null },
    { underlyings: [stock('TTE.PA', 'TotalEnergies')], subjects: ['TTE.PA'], basketId: null })
    const text = [...receiveSentences(brc), ...lossSentences(brc)].map(plain).join(' ')
    expect(text).toContain('Vous recevez 8,2 % par an quoi qu’il arrive, versé chaque trimestre, pendant 1 an.')
    expect(text).toContain('tant que TotalEnergies finit au-dessus de 60 %')
    expect(text).toContain('Si TotalEnergies finit à −50 %, vous récupérez 50 % du nominal, dernier coupon compris.')
    expect(text).not.toContain('la moins performante')
    expect(plain(productLine(brc))).toBe('Reverse convertible à barrière · 1 an · TTE.PA')
  })
})

describe('Ce que l’on peut perdre', () => {
  it('Protection à 60 % : la barrière, puis l’exemple à −50 %', () => {
    expect(lossSentences(card()).map(plain)).toEqual([
      'Le capital est protégé tant que la moins performante des 3 valeurs finit au-dessus de 60 % de son niveau de '
        + 'départ (la barrière de protection) ; en dessous, vous perdez autant qu’elle.',
      'Si la moins performante des 3 valeurs finit à −50 %, vous récupérez 50 % du nominal.',
    ])
  })

  it('Barrière américaine : la perte s’applique si la barrière a été touchée', () => {
    const text = lossSentences(card({ barrierObservation: 'american' },
      { lossExample: { performance: -50, redemption: 50, american: true } })).map(plain)
    expect(text[0]).toContain('ne passe jamais sous 60 %')
    expect(text[1]).toBe('Si la barrière a été touchée et que la moins performante des 3 valeurs finit à −50 %, vous '
      + 'récupérez 50 % du nominal.')
  })

  it('Chiffres clés : risque de perte, perte moyenne signée, durée de vie probable', () => {
    expect(keyFigures(card()).map(([label, value]) => [label, plain(value)])).toEqual([
      ['Risque de perte en capital', '18 %'], ['Perte moyenne dans ce cas', '−31 %'], ['Durée de vie probable', '1,4 an'],
    ])
  })
})

describe('Prix du coupon', () => {
  it('sans coupon demandé : le coupon juste, hors marge', () => {
    expect(plain(priceSentence(card())))
      .toBe('8,2 % est le coupon juste, sans marge de la banque : une offre réelle paiera en général moins.')
  })

  it('Coupon demandé trop élevé : au-dessus du coupon juste, valeur sous le pair', () => {
    const asked = card({ couponRateAnnualPct: 10 }, { stats: { ...STATS, referenceCouponPct: 10, valueAtCouponPct: 96.4 } })
    expect(plain(priceSentence(asked))).toBe('10,0 % est au-dessus du coupon juste de 8,2 % : à ce coupon, le produit '
      + 'vaut 96,4 % du nominal, moins que les 100 % payés.')
  })

  it('sans coupon positif au pair, la carte le dit', () => {
    expect(priceSentence(card({}, { stats: { ...STATS, noFairValue: true, fairCouponPct: null } })))
      .toBe('Aucun coupon positif n’équilibre ce produit sur ces valeurs.')
  })
})

describe('Le produit dans le passé', () => {
  it('Backtest disponible : lancements, période et fréquences sur 100', () => {
    const past = card({}, { backtest: { launches: 900, firstLaunch: '2008-01-07', lastLaunch: '2023-12-04',
      lossFrequency: 12.2, earlyRecallFrequency: 70.6 }, backtestNote: null })
    expect(plain(pastSentence(past))).toBe('Lancé chaque semaine de 2008 à 2023 (900 lancements), le produit aurait '
      + 'fait perdre du capital 12 fois sur 100 et se serait arrêté par anticipation 71 fois sur 100.')
  })

  it('Historique trop court : la raison à la place des fréquences', () => {
    expect(pastSentence(card())).toBe('Pas de backtest : historique commun trop court pour le backtest.')
  })
})
