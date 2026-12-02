/** Placement des cartes du canvas : chaque ligne de 12 colonnes est remplie. */
import { describe, expect, it } from 'vitest'
import { densityFor, layoutSpans } from './terminalLayout'
import type { CardType, Density } from './terminalTypes'

const cards = (...specs: [CardType, Density][]) => specs.map(([type, density]) => ({ type, density }))
const wide = (...specs: [CardType, Density][]) => layoutSpans(cards(...specs)).map((s) => s.wide)

describe('layoutSpans', () => {
  it('une carte seule occupe toute la largeur', () => {
    expect(wide(['KpiStripCard', 'compact'])).toEqual([12])
    expect(wide(['NewsImpactCard', 'standard'])).toEqual([12])
  })

  it('chaque ligne est complétée, la place restante partagée entre ses cartes', () => {
    expect(wide(['KpiStripCard', 'compact'], ['KpiStripCard', 'compact'])).toEqual([6, 6])
    expect(wide(['MacroContextCard', 'standard'], ['KpiStripCard', 'compact'])).toEqual([7, 5])
    expect(wide(['KpiStripCard', 'compact'], ['KpiStripCard', 'compact'], ['KpiStripCard', 'compact'])).toEqual([4, 4, 4])
  })

  it('une carte qui ne tient plus ouvre une ligne, la ligne précédente est complétée', () => {
    // Le screening (12) puis les actualités compactes : seules sur leur ligne, elles prennent toute la largeur.
    expect(wide(['DropScreenCard', 'expanded'], ['NewsImpactCard', 'compact'])).toEqual([12, 12])
    expect(wide(['MacroContextCard', 'standard'], ['ConsensusCard', 'compact'], ['RiskProfileCard', 'standard']))
      .toEqual([7, 5, 12])
  })

  it('opinions et tableaux larges ne descendent jamais sous la moitié de la largeur', () => {
    expect(wide(['ThesisSynthesisCard', 'compact'], ['MentorCritiqueCard', 'compact'])).toEqual([6, 6])
    expect(wide(['FundamentalsTableCard', 'compact'], ['KpiStripCard', 'compact'])).toEqual([7, 5])
  })

  it('de 800 à 1 400 px, une carte compacte prend la moitié de la ligne', () => {
    const spans = layoutSpans(cards(['KpiStripCard', 'compact'], ['KpiStripCard', 'compact'], ['KpiStripCard', 'compact']))
    expect(spans.map((s) => s.mid)).toEqual([6, 6, 12])
  })
})

describe('densityFor', () => {
  it('la densité de rendu suit la largeur obtenue', () => {
    expect([4, 5, 6, 11, 12].map(densityFor)).toEqual(['compact', 'compact', 'standard', 'standard', 'expanded'])
  })
})
