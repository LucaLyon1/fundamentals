import { describe, expect, it } from 'vitest'
import {
  betaTone, debtToEquityTone, epsTone, evToEbitdaTone, fcfTone, growthTone, operatingMarginTone, peTone, pegTone, priceToCfTone,
  profitMarginTone, roeTone, upsideTone,
} from './colorScale'

describe('échelle de couleur', () => {
  it.each([
    [5, 'very-good'], [11.99, 'very-good'], [12, 'good'], [17.9, 'good'], [18, 'neutral'],
    [25, 'bad'], [39.9, 'bad'], [40, 'very-bad'], [0, 'very-bad'], [-3, 'very-bad'], [null, null],
  ])('PER %s → %s', (v, tone) => expect(peTone(v)).toBe(tone))

  it.each([
    [0.8, 'very-good'], [1, 'good'], [1.49, 'good'], [1.5, 'neutral'], [2, 'bad'], [2.99, 'bad'],
    [3, 'very-bad'], [-1.2, 'very-bad'], [null, null],
  ])('PEG %s → %s', (v, tone) => expect(pegTone(v)).toBe(tone))

  it.each([
    [4, 'very-good'], [6, 'good'], [10, 'neutral'], [14, 'bad'], [19.9, 'bad'], [20, 'very-bad'],
    [-2, 'very-bad'], [null, null],
  ])('EV/EBITDA %s → %s', (v, tone) => expect(evToEbitdaTone(v)).toBe(tone))

  it.each([
    [6, 'very-good'], [8, 'good'], [12, 'neutral'], [20, 'bad'], [29.9, 'bad'], [30, 'very-bad'], [-12, 'very-bad'], [null, null],
  ])('P/CF %s → %s', (v, tone) => expect(priceToCfTone(v)).toBe(tone))

  it.each([[-0.42, 'bad'], [0, 'neutral'], [3.5, 'neutral'], [null, null]])(
    'EPS %s → %s', (v, tone) => expect(epsTone(v)).toBe(tone))

  it.each([
    [24, 'very-good'], [20, 'very-good'], [5, 'good'], [19.9, 'good'], [4.9, 'neutral'], [-2.8, 'neutral'],
    [-4.9, 'neutral'], [-5, 'bad'], [-8, 'bad'], [-19.9, 'bad'], [-20, 'very-bad'], [null, null],
  ])('Potentiel %s → %s', (v, tone) => expect(upsideTone(v)).toBe(tone))
})

describe('échelle des données approfondies', () => {
  it.each([[15, 'very-good'], [14.9, 'good'], [5, 'good'], [4.9, 'neutral'], [0, 'neutral'], [-4, 'bad'], [-10, 'bad'], [-10.1, 'very-bad'], [null, null]])(
    'Croissance %s → %s', (v, tone) => expect(growthTone(v)).toBe(tone))

  it.each([[33, 'very-good'], [25, 'very-good'], [15, 'good'], [5, 'neutral'], [0, 'bad'], [-1, 'very-bad']])(
    'Marge opérationnelle %s → %s', (v, tone) => expect(operatingMarginTone(v)).toBe(tone))

  it.each([[20, 'very-good'], [10, 'good'], [3, 'neutral'], [2.9, 'bad'], [0, 'bad'], [-0.1, 'very-bad']])(
    'Marge nette %s → %s', (v, tone) => expect(profitMarginTone(v)).toBe(tone))

  it.each([[20, 'very-good'], [12, 'good'], [5, 'neutral'], [0, 'bad'], [-3, 'very-bad']])(
    'ROE %s → %s', (v, tone) => expect(roeTone(v)).toBe(tone))

  it.each([[0, 'good'], [0.5, 'good'], [0.84, 'neutral'], [1.5, 'neutral'], [3, 'bad'], [3.1, 'very-bad'], [-2.1, 'very-bad'], [null, null]])(
    'Dette / fonds propres %s → %s', (v, tone) => expect(debtToEquityTone(v)).toBe(tone))

  it.each([[-1e9, 'bad'], [0, 'neutral'], [1e9, 'neutral'], [null, null]])(
    'FCF %s → %s', (v, tone) => expect(fcfTone(v)).toBe(tone))

  it.each([[0.79, 'good'], [0.8, 'neutral'], [1.29, 'neutral'], [1.3, 'bad'], [1.79, 'bad'], [1.8, 'very-bad']])(
    'Bêta %s → %s', (v, tone) => expect(betaTone(v)).toBe(tone))
})
