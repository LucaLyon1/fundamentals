import { describe, expect, it } from 'vitest'
import {
  ABSENT, accountsCurrency, dayLabel, formatBillions, formatCap, formatDate, formatDateTime, formatNumber, formatPercent, headerSymbol, orAbsent,
} from './format'

describe('formatNumber', () => {
  it('grand nombre négatif : espace fine et vrai signe moins', () => {
    expect(formatNumber(-1234.567, 2)).toBe('−1 234,57')
  })

  it('précision fixe', () => {
    expect(formatNumber(28.4, 1)).toBe('28,4')
    expect(formatNumber(3, 2)).toBe('3,00')
  })

  it('signe explicite optionnel', () => {
    expect(formatNumber(20, 1, true)).toBe('+20,0')
    expect(formatNumber(-2.8, 1, true)).toBe('−2,8')
    expect(formatNumber(0, 1, true)).toBe('0,0')
  })

  it('null et non fini donnent null', () => {
    expect(formatNumber(null, 2)).toBeNull()
    expect(formatNumber(undefined, 2)).toBeNull()
    expect(formatNumber(Number.NaN, 2)).toBeNull()
  })
})

describe('formatPercent', () => {
  it('0 est une vraie valeur : « 0,0 % »', () => {
    expect(formatPercent(0)).toBe('0,0 %')
  })

  it('pourcentage signé', () => {
    expect(formatPercent(-2.8, 1, true)).toBe('−2,8 %')
  })
})

describe('formatBillions', () => {
  it('capitalisation en milliards', () => {
    expect(formatBillions(5167353167872)).toBe('5 167,4')
  })
})

describe('dates', () => {
  it('date ISO → JJ mmm AA', () => {
    expect(formatDate('2027-01-28')).toBe('28 jan 27')
    expect(formatDate('2027-12-11')).toBe('11 dec 27')
    expect(formatDate('2026-08-03')).toBe('03 aou 26')
    expect(formatDate(null)).toBeNull()
  })

  it('date-heure en heure locale', () => {
    expect(formatDateTime('2026-11-27T11:00:43.55Z', 'Europe/Paris')).toBe('27 nov 26 12:00')
  })
})

describe('absence', () => {
  it('null donne « — »', () => {
    expect(orAbsent(formatNumber(null, 1))).toBe(ABSENT)
    expect(ABSENT).toBe('—')
  })
})

describe('devises', () => {
  it('symboles des 5 devises', () => {
    expect(['USD', 'EUR', 'GBP', 'JPY', 'GBp'].map(headerSymbol)).toEqual(['$', '€', '£', '¥', 'GBp'])
  })

  it('les pence sont ramenés à la livre pour les montants comptables', () => {
    expect(accountsCurrency('GBp')).toBe('GBP')
    expect(accountsCurrency('USD')).toBe('USD')
  })
})

describe('dayLabel', () => {
  it('aujourd’hui', () => {
    expect(dayLabel('2026-11-30', '2026-11-30')).toEqual({ title: 'Aujourd’hui · 30 novembre 2026', relative: null })
  })

  it('demain, premier du mois', () => {
    expect(dayLabel('2026-12-01', '2026-11-30')).toEqual({ title: 'Demain · 1er décembre 2026', relative: null })
  })

  it('jour plus lointain', () => {
    expect(dayLabel('2026-12-03', '2026-11-30')).toEqual({ title: 'Jeudi · 3 décembre 2026', relative: 'dans 3 jours' })
  })

  it('changement de mois et d’année', () => {
    expect(dayLabel('2027-01-01', '2026-12-30')).toEqual({ title: 'Vendredi · 1er janvier 2027', relative: 'dans 2 jours' })
  })
})

describe('formatCap', () => {
  const text = (v: number | null, c: string | null) => {
    const cap = formatCap(v, c)
    return cap && `${cap.number} ${cap.unit}`
  }

  it('milliers de milliards : « 5,17 T$ »', () => {
    expect(text(5167353167872, 'USD')).toBe('5,17 T$')
  })

  it('centaines de milliards : « 843 Md$ »', () => {
    expect(text(843210000000, 'USD')).toBe('843 Md$')
  })

  it('zéro final retiré, pence ramenés aux livres : « 8,4 Md£ »', () => {
    expect(text(8400000000, 'GBp')).toBe('8,4 Md£')
  })

  it('millions : « 950 M¥ »', () => {
    expect(text(950000000, 'JPY')).toBe('950 M¥')
  })

  it('arrondi qui change d’unité : « 1 T€ »', () => {
    expect(text(999600000000, 'EUR')).toBe('1 T€')
    expect(text(999600000, 'EUR')).toBe('1 Md€')
  })

  it('3 chiffres significatifs', () => {
    expect(text(84310000000, 'EUR')).toBe('84,3 Md€')
    expect(text(12345000000000, 'USD')).toBe('12,3 T$')
    expect(text(1234567, 'USD')).toBe('1,23 M$')
  })

  it('devise sans symbole : code ISO ; devise inconnue : unité seule', () => {
    expect(text(84300000000, 'CHF')).toBe('84,3 Md CHF')
    expect(text(84300000000, null)).toBe('84,3 Md')
  })

  it('valeur absente', () => {
    expect(formatCap(null, 'USD')).toBeNull()
  })
})
