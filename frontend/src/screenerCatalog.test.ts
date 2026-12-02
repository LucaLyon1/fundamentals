/** Le catalogue d'affichage reste le pendant exact du catalogue du serveur (spec stock-screener). */
import { describe, expect, it } from 'vitest'
import fixture from './__fixtures__/screener.json'
import { SCREENER_HELP } from './help'
import { CHOICE_GROUPS, LIST_FIELDS, METRICS } from './screenerCatalog'

// Réponse réelle de POST /api/screener (ROE ≥ 15 %, Europe et Asie), enregistrée le 2026-12-01.
const IDENTITY = ['ticker', 'name', 'market', 'indices', 'sector', 'currency', 'recommendationLabel', 'deepAsOf']

describe('catalogue du Screener', () => {
  it('ses identifiants sont exactement ceux du serveur', () => {
    const served = Object.keys(fixture.stocks[0]).filter((k) => !IDENTITY.includes(k)).sort()
    expect(METRICS.map((m) => m.id).sort()).toEqual(served)
    expect(served).toHaveLength(26)
  })

  it('chaque indicateur a une aide', () => {
    for (const m of METRICS) {
      expect(SCREENER_HELP[m.id]?.why, m.id).toBeTruthy()
      expect(SCREENER_HELP[m.id]?.choices, m.id).toBeTruthy()
    }
  })

  it('le choix propose chaque indicateur et chaque champ de liste une fois', () => {
    const values = CHOICE_GROUPS.flatMap((g) => g.options.map((o) => o.value))
    expect(values.sort()).toEqual([...METRICS.map((m) => m.id), ...LIST_FIELDS.map((f) => f.id)].sort())
  })

  it('libellés de la spec', () => {
    const header = Object.fromEntries(METRICS.map((m) => [m.id, m.header]))
    expect(header.operatingMargin).toBe('Marge op.')
    expect(header.marketCapEur).toBe('Cap.')
    expect(METRICS.find((m) => m.id === 'fromHigh52w')!.label).toBe('Écart au plus haut 52 s')
  })
})
