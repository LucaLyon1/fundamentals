import { describe, expect, it } from 'vitest'
import type { MarketSeries } from './api'
import {
  formatEconomyChange, formatEconomyValue, formatMarketChange, formatMarketLevel, formatPercentile, formatPeriod,
  formatQuartilePosition, formatValuation, pastCurve,
} from './macroFormat'

/** Espaces typographiques de format.ts : fine entre deux chiffres, insécable avant l'unité. */
const fr = (text: string) => text.replace(/(?<=\d) (?=\d)/g, ' ').replace(/ /g, ' ')

const monthly = { frequency: 'monthly', unit: 'percent' } as const
const policy = { frequency: 'policy', unit: 'percent' } as const
const payrolls = { frequency: 'monthly', unit: 'thousands' } as const
const sentiment = { frequency: 'monthly', unit: 'points' } as const
const liquidity = { frequency: 'weekly', unit: 'billions' } as const
const nfci = { frequency: 'weekly', unit: 'index' } as const

describe('niveaux des séries de marché', () => {
  it('cours : 4 décimales sous 10, 2 au-delà', () => {
    expect(formatMarketLevel('price', 1.0920607)).toBe('1,0921')
    expect(formatMarketLevel('price', 7344.73)).toBe(fr('7 344,73'))
    expect(formatMarketLevel('index', 21.96)).toBe('21,96')
  })

  it('taux en %, écart en pb', () => {
    expect(formatMarketLevel('rate', 4.923)).toBe(fr('4,92 %'))
    expect(formatMarketLevel('spread', 3.68)).toBe(fr('368 pb'))
    expect(formatMarketLevel('spread', 0.19)).toBe(fr('19 pb'))
  })

  it('absent', () => {
    expect(formatMarketLevel('price', null)).toBe('—')
  })
})

describe('variations non colorées', () => {
  it('taux en pb signés', () => {
    expect(formatMarketChange('rate', -2.9999)).toBe(fr('−3 pb'))
    expect(formatMarketChange('spread', 50)).toBe(fr('+50 pb'))
    expect(formatMarketChange('rate', -0.4)).toBe(fr('0 pb'))
  })

  it('VIX en % à 1 décimale', () => {
    expect(formatMarketChange('index', 7)).toBe(fr('+7,0 %'))
  })

  it('absent', () => {
    expect(formatMarketChange('rate', null)).toBe('—')
  })
})

describe('indicateurs économiques', () => {
  it('valeurs', () => {
    expect(formatEconomyValue(monthly, 4.1)).toBe(fr('4,1 %'))
    expect(formatEconomyValue(policy, 4)).toBe(fr('4,00 %'))
    expect(formatEconomyValue(payrolls, 165)).toBe(fr('+165 k'))
    expect(formatEconomyValue(payrolls, -140)).toBe(fr('−140 k'))
    expect(formatEconomyValue(sentiment, 48)).toBe('48,0')
    expect(formatEconomyValue(monthly, null)).toBe('—')
  })

  it('écarts', () => {
    expect(formatEconomyChange(monthly, -0.10000000000000053)).toBe(fr('−0,1 pt'))
    expect(formatEconomyChange(policy, -25)).toBe(fr('−25 pb'))
    expect(formatEconomyChange(payrolls, 105)).toBe(fr('+105 k'))
    expect(formatEconomyChange(sentiment, -0.1)).toBe(fr('−0,1 pt'))
    expect(formatEconomyChange(monthly, null)).toBe('—')
  })

  it('périodes', () => {
    expect(formatPeriod(monthly, '2026-10-01')).toBe('oct 26')
    expect(formatPeriod({ frequency: 'quarterly' }, '2026-07-01')).toBe('T3 26')
    expect(formatPeriod({ frequency: 'quarterly' }, '2026-10-01')).toBe('T4 26')
    expect(formatPeriod(policy, '2026-10-29')).toBe('depuis le 29 oct 26')
    expect(formatPeriod(policy, '2026-09-01')).toBe('depuis le 1 sep 26')
    expect(formatPeriod(monthly, null)).toBe('—')
  })
})

describe('nouveaux indicateurs', () => {
  it('liquidité nette en milliards de dollars', () => {
    // Scénario « Tuile de la liquidité nette ».
    expect(formatEconomyValue(liquidity, 5774.1)).toBe(fr('5 774 Md$'))
    expect(formatEconomyChange(liquidity, 24.1)).toBe(fr('+24 Md$'))
  })

  it('NFCI : indice à 2 décimales, écart signé sans unité', () => {
    // Scénario « NFCI ».
    expect(formatEconomyValue(nfci, -0.407)).toBe('−0,41')
    expect(formatEconomyChange(nfci, 0.014)).toBe('+0,01')
  })

  it('règle de Sahm : 2 décimales sous 10', () => {
    expect(formatEconomyValue(sentiment, 0.37)).toBe('0,37')
    expect(formatEconomyChange({ ...sentiment, last: 0.37 }, 0.07)).toBe(fr('+0,07 pt'))
  })

  it('période hebdomadaire : la date de l’observation', () => {
    expect(formatPeriod(nfci, '2026-11-27')).toBe('27 nov 26')
  })
})

describe('valorisation', () => {
  it('décimales de l’API et unité', () => {
    // Scénario « Formats ».
    expect(formatValuation({ unit: 'ratio', decimals: 1 }, 39.374)).toBe('39,4')
    expect(formatValuation({ unit: 'ratio', decimals: 2 }, 2.124)).toBe('2,12')
    expect(formatValuation({ unit: 'percent', decimals: 1 }, 1.128)).toBe(fr('1,1 %'))
    expect(formatValuation({ unit: 'percent', decimals: 1 }, 252.43)).toBe(fr('252,4 %'))
    expect(formatValuation({ unit: 'ratio', decimals: 3 }, 0.3241)).toBe('0,324')
    expect(formatValuation({ unit: 'ratio', decimals: 1 }, null)).toBe('—')
  })

  it('centile', () => {
    expect(formatPercentile(97)).toBe('97e centile')
    expect(formatPercentile(1)).toBe('1er centile')
    expect(formatPercentile(null)).toBe('—')
  })

  it('position dans les quartiles, aux bornes', () => {
    // Scénario « Position dans les quartiles » : Q1, la médiane et Q3 ouvrent leur quartile ; D1 et D9 sont extrêmes.
    const t = { decile1: 9.6, quartile1: 11.8, median: 16, quartile3: 20.4, decile9: 27 }
    expect(formatQuartilePosition(39.4, t)).toBe('4e quartile · décile supérieur')
    expect(formatQuartilePosition(27, t)).toBe('4e quartile · décile supérieur')
    expect(formatQuartilePosition(20.4, t)).toBe('4e quartile')
    expect(formatQuartilePosition(16, t)).toBe('3e quartile')
    expect(formatQuartilePosition(11.8, t)).toBe('2e quartile')
    expect(formatQuartilePosition(11, t)).toBe('1er quartile')
    expect(formatQuartilePosition(9.6, t)).toBe('1er quartile · décile inférieur')
    expect(formatQuartilePosition(null, t)).toBeNull()
    expect(formatQuartilePosition(20, { ...t, decile9: null })).toBeNull()
  })
})

describe('courbe des taux passée', () => {
  const rate = (id: string, last: number | null, change1m: number | null, change1y: number | null) =>
    ({ id, last, change1m, change1y }) as MarketSeries

  it('niveau actuel moins la variation, convertie de pb en %', () => {
    // Scénario « Taux à 10 ans il y a un an » : 4,92 % et +91 pb → 4,01 %.
    const series = [rate('us3m', 3.9, -10, -40), rate('us2y', 3.5, 5, -20), rate('us5y', 3.8, 2, 30),
      rate('us10y', 4.92, -3, 91), rate('us30y', 5.1, null, 70)]
    const year = pastCurve(series, 'change1y')
    expect(year[3]).toBeCloseTo(4.01, 10)
    expect(year[0]).toBeCloseTo(4.3, 10)
    // Scénario « Variation inconnue » : pas de point à 30 ans il y a 1 mois.
    const month = pastCurve(series, 'change1m')
    expect(month[4]).toBeNull()
    expect(month[3]).toBeCloseTo(4.95, 10)
  })

  it('maturité absente ou sans niveau : pas de point', () => {
    expect(pastCurve([rate('us10y', null, 1, 1)], 'change1y')).toEqual([null, null, null, null, null])
  })
})
