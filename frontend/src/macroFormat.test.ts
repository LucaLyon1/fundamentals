import { describe, expect, it } from 'vitest'
import { formatEconomyChange, formatEconomyValue, formatMarketChange, formatMarketLevel, formatPeriod } from './macroFormat'

/** Espaces typographiques de format.ts : fine entre deux chiffres, insécable avant l'unité. */
const fr = (text: string) => text.replace(/(?<=\d) (?=\d)/g, ' ').replace(/ /g, ' ')

const monthly = { frequency: 'monthly', unit: 'percent' } as const
const policy = { frequency: 'policy', unit: 'percent' } as const
const payrolls = { frequency: 'monthly', unit: 'thousands' } as const
const sentiment = { frequency: 'monthly', unit: 'points' } as const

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
