/** Screens prédéfinis et enregistrés (spec screener-presets). */
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Criterion } from './api'
import { toCriteria } from './criteria'
import { METRIC_BY_ID } from './screenerCatalog'
import { fromCriteria, loadScreens, PRESETS, saveScreens, STORAGE_KEY, type SavedScreen } from './screens'

afterEach(() => {
  localStorage.clear()
  vi.restoreAllMocks()
})

const r = (metric: string, min?: number, max?: number) =>
  ({ kind: 'range', metric, ...(min !== undefined && { min }), ...(max !== undefined && { max }) }) as Criterion

describe('screens prédéfinis', () => {
  it('six screens, tous en « Toutes les conditions », par capitalisation décroissante', () => {
    expect(PRESETS.map((p) => p.name)).toEqual(
      ['Value', 'Rendement', 'Croissance raisonnable (GARP)', 'Momentum', 'Qualité', 'Plébiscitées'])
    for (const p of PRESETS) expect([p.match, p.sort, p.order, Boolean(p.description)]).toEqual(['all', 'marketCapEur', 'desc', true])
  })

  it('critères des screens de valorisation', () => {
    const by = Object.fromEntries(PRESETS.map((p) => [p.name, p.criteria]))
    expect(by['Value']).toEqual([r('pe', 0, 15), r('priceToBook', undefined, 2), r('dividendYield', 2)])
    expect(by['Rendement']).toEqual([r('dividendYield', 4), r('debtToEquity', undefined, 1.5), r('beta', undefined, 1)])
    expect(by['Croissance raisonnable (GARP)']).toEqual([r('peg', 0, 1.5), r('earningsGrowth', 10), r('pe', undefined, 25)])
  })

  it('critères des screens de tendance et de qualité', () => {
    const by = Object.fromEntries(PRESETS.map((p) => [p.name, p.criteria]))
    expect(by['Momentum']).toEqual([r('perf3m', 10), r('fromMa200', 0), r('fromHigh52w', -10)])
    expect(by['Qualité']).toEqual([r('returnOnEquity', 15), r('operatingMargin', 15), r('debtToEquity', undefined, 1)])
    expect(by['Plébiscitées']).toEqual([
      { kind: 'list', field: 'consensus', values: ['buy', 'strong_buy'] }, r('upsidePct', 15), r('analystCount', 10)])
  })

  it('identifiants du catalogue, et aller-retour exact par le constructeur', () => {
    for (const p of PRESETS) {
      for (const c of p.criteria) if (c.kind === 'range') expect(METRIC_BY_ID[c.metric], c.metric).toBeDefined()
      const { criteria, errors } = toCriteria(fromCriteria(p.criteria))
      expect(errors, p.name).toEqual({})
      expect(criteria, p.name).toEqual(p.criteria)
    }
  })
})

describe('fromCriteria', () => {
  it('saisie dans l’unité affichée', () => {
    const [cap, gap] = fromCriteria([r('marketCapEur', 50.5e9, 1.2e12), r('fromHigh52w', -10, 2.5)])
    expect(cap).toMatchObject({ kind: 'range', metric: 'marketCapEur', min: '50,5', max: '1200' })
    expect(gap).toMatchObject({ min: '−10', max: '2,5' })
  })
})

const screen = (overrides: Partial<SavedScreen> = {}): SavedScreen => ({
  id: 'id-1', name: 'Banques européennes', match: 'all', sort: 'pe', order: 'asc', savedAt: '2026-12-01T10:00:00Z',
  criteria: [r('pe', undefined, 12), { kind: 'list', field: 'market', values: ['europe'] }],
  ...overrides,
})

describe('screens enregistrés', () => {
  it('aller-retour d’enregistrement et de relecture, du plus récent au plus ancien', () => {
    const older = screen({ id: 'a', name: 'Ancien', savedAt: '2026-11-01T00:00:00Z' })
    expect(saveScreens([older, screen()])).toBe(true)
    expect(loadScreens().map((s) => s.name)).toEqual(['Banques européennes', 'Ancien'])
    expect(loadScreens()[0]).toEqual(screen())
  })

  it('données corrompues : liste vide, sans erreur', () => {
    localStorage.setItem(STORAGE_KEY, '{pas du json')
    expect(loadScreens()).toEqual([])
  })

  it('format de version inconnue : liste vide', () => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: 2, screens: [screen()] }))
    expect(loadScreens()).toEqual([])
  })

  it('screen mal formé ignoré, les autres gardés', () => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: 1, screens: [{ id: 'x', name: 3 }, screen()] }))
    expect(loadScreens().map((s) => s.id)).toEqual(['id-1'])
  })

  it('indicateur disparu : critère retiré et compté, les autres gardés', () => {
    const raw = { ...screen(), criteria: [r('pe', undefined, 12), { kind: 'range', metric: 'ebitdaMargin', min: 10 }], sort: 'ebitdaMargin' }
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: 1, screens: [raw] }))
    const [s] = loadScreens()
    expect(s.criteria).toEqual([r('pe', undefined, 12)])
    expect(s.ignored).toBe(1)
    expect(s.sort).toBe('marketCapEur') // tri sur l'indicateur disparu : tri par défaut
  })

  it('le décompte des critères ignorés n’est pas enregistré', () => {
    saveScreens([screen({ ignored: 2 })])
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).screens[0]).not.toHaveProperty('ignored')
  })

  it('stockage indisponible : l’écriture échoue sans erreur, la lecture donne une liste vide', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new DOMException('quota', 'QuotaExceededError') })
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new DOMException('denied', 'SecurityError') })
    expect(saveScreens([screen()])).toBe(false)
    expect(loadScreens()).toEqual([])
  })
})
