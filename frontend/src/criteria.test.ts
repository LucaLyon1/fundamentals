/** Saisie des bornes du Screener (spec stock-screener, « Saisie de la capitalisation », « Saisie des pourcentages… »). */
import { describe, expect, it } from 'vitest'
import { CAP_FORMAT_ERROR, INVERTED_ERROR, NUMBER_ERROR, toCriteria, type CriterionDraft } from './criteria'
import { parseBound, parseCap } from './format'

describe('parseCap', () => {
  it('milliers de milliards', () => {
    expect(parseCap('1,2 T')).toBe(1_200_000_000_000)
    expect(parseCap('1.2tn')).toBe(1_200_000_000_000)
  })

  it('milliards avec unité', () => {
    for (const text of ['50,5Md', '50.5 bn', '50,5 Mds', '50,5 mrd', '50,5 B']) expect(parseCap(text)).toBe(50_500_000_000)
  })

  it('millions', () => {
    expect(parseCap('800 M')).toBe(800_000_000)
    expect(parseCap('800 Mio')).toBe(800_000_000)
  })

  it('séparateur de milliers', () => {
    expect(parseCap('2 000 Md €')).toBe(2_000_000_000_000)
    expect(parseCap('2 000 Md')).toBe(2_000_000_000_000) // espaces fine et insécable
  })

  it('nombre sans unité lu en milliards', () => {
    expect(parseCap('50')).toBe(50_000_000_000)
    expect(parseCap('0,5')).toBe(500_000_000)
  })

  it('casse et « € » indifférents', () => {
    expect(parseCap('50 MD€')).toBe(50_000_000_000)
    expect(parseCap('€1,2t')).toBe(1_200_000_000_000)
  })

  it('saisie illisible', () => {
    for (const text of ['12 kg', '', 'Md', '1,2,3', '50 billions']) expect(parseCap(text)).toBeNull()
  })

  it('« billion » en toutes lettres refusé', () => {
    expect(parseCap('2 billion')).toBeNull()
    expect(parseCap('2 milliards')).toBeNull()
  })
})

describe('parseBound', () => {
  it('pourcentage avec signe', () => {
    expect(parseBound('−10 %')).toBe(-10)
    expect(parseBound('-10%')).toBe(-10)
    expect(parseBound('+5')).toBe(5)
  })

  it('virgule ou point décimal', () => {
    expect(parseBound('2,5')).toBe(2.5)
    expect(parseBound(' 2.5 ')).toBe(2.5)
  })

  it('pas d’unité de montant', () => {
    expect(parseBound('15 Md')).toBeNull()
    expect(parseBound('abc')).toBeNull()
  })
})

const range = (id: string, metric: string, min = '', max = ''): CriterionDraft =>
  ({ id, kind: 'range', metric, min, max }) as CriterionDraft

describe('toCriteria', () => {
  it('capitalisation en milliards d’euros', () => {
    expect(toCriteria([range('a', 'marketCapEur', '50')]).criteria).toEqual(
      [{ kind: 'range', metric: 'marketCapEur', min: 50_000_000_000 }])
  })

  it('pourcentage, virgule et vrai signe moins', () => {
    expect(toCriteria([range('a', 'fromHigh52w', '−10 %', '0,5')]).criteria).toEqual(
      [{ kind: 'range', metric: 'fromHigh52w', min: -10, max: 0.5 }])
  })

  it('critère sans borne ni choix : sans effet, sans erreur', () => {
    const drafts: CriterionDraft[] = [range('a', 'pe'), { id: 'b', kind: 'list', field: 'sector', values: [] }]
    expect(toCriteria(drafts)).toEqual({ criteria: [], errors: {} })
  })

  it('bornes inversées signalées et non envoyées', () => {
    const { criteria, errors } = toCriteria([range('a', 'pe', '20', '10'), range('b', 'dividendYield', '4')])
    expect(errors).toEqual({ a: INVERTED_ERROR })
    expect(criteria).toEqual([{ kind: 'range', metric: 'dividendYield', min: 4 }])
  })

  it('saisie illisible : message selon l’unité', () => {
    expect(toCriteria([range('a', 'marketCapEur', '12 kg')]).errors).toEqual({ a: CAP_FORMAT_ERROR })
    expect(toCriteria([range('b', 'pe', 'abc')]).errors).toEqual({ b: NUMBER_ERROR })
  })

  it('critère de liste : choix triés, pour une clé stable', () => {
    expect(toCriteria([{ id: 'a', kind: 'list', field: 'market', values: ['europe', 'asia'] }]).criteria).toEqual(
      [{ kind: 'list', field: 'market', values: ['asia', 'europe'] }])
  })
})
