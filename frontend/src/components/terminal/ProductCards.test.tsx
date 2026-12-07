/** Cartes d'un produit structuré (spec product-structurer). Fixture produite par le backend (`dump_card`). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import fixture from '../../__fixtures__/product.json'
import type { PayoffDiagramCard, ScenarioStressCard, TermSheetCard, ThesisSynthesisCard } from '../../terminalTypes'
import { GenUIRenderer } from './GenUIRenderer'

type Cards = [TermSheetCard, PayoffDiagramCard, ScenarioStressCard]
const PHOENIX = fixture.phoenix as unknown as Cards
const BRC = fixture.brc as unknown as Cards
const NOTE = fixture.note as unknown as Cards
const text = (el: Element | null) => el?.textContent?.replace(/[  ]/g, ' ')
const kpi = (label: string) => text(screen.getByText(label, { selector: 'dt' }).nextElementSibling)
const term = (label: string) => text(screen.getByText(label, { selector: '.term-term dt' }).nextElementSibling)

describe('TermSheetCard', () => {
  it('coupon au pair en tête, valeur au coupon demandé, probabilités, badge de simulation', () => {
    render(<GenUIRenderer card={PHOENIX[0]} />)
    expect(screen.getByText('Simulation indicative')).toBeInTheDocument()
    expect(kpi('Coupon au pair')).toMatch(/^\d+,\d % par an$/)
    expect(kpi('Valeur à 9,0 %')).toMatch(/^\d+,\d %$/)
    expect(kpi('Rappel anticipé')).toMatch(/%$/)
    expect(kpi('Perte en capital')).toMatch(/%$/)
    expect(kpi('Remboursé P10 · P50 · P90')).toMatch(/^\d+ · \d+ · \d+ %$/)
  })

  it('paramètres, valeurs par défaut nommées, sous-jacents et mention', () => {
    render(<GenUIRenderer card={PHOENIX[0]} />)
    expect(term('Mécanisme')).toBe('Autocall Phoenix')
    expect(term('Sous-jacents')).toBe('Worst-of · ASML.AS, SAP.DE, MC.PA')
    expect(term('Barrière de coupon')).toBe('70 %, avec effet mémoire')
    expect(term('Protection')).toBe('60 %, observée à maturité')
    expect(term('Devise et taux')).toBe('EUR · Taux de dépôt de la BCE 2,00 %')
    expect(screen.getByText(/^Par défaut : mode de panier, maturité, fréquence/)).toBeInTheDocument()
    const table = screen.getAllByRole('table')[0]
    expect(within(table).getAllByRole('rowheader').map(text)).toEqual(['ASML HoldingASML.AS', 'SAPSAP.DE', 'LVMHMC.PA'])
    expect(screen.getByText(/^Simulation indicative sur paramètres historiques/)).toHaveClass('term-disclaimer')
  })

  it('échéancier repliable : douze observations, la dernière à l’échéance', async () => {
    render(<GenUIRenderer card={PHOENIX[0]} />)
    const summary = screen.getByText('Échéancier des observations (12)')
    await userEvent.click(summary)
    const table = summary.closest('details')!.querySelector('table')!
    const rows = within(table).getAllByRole('rowheader').map(text)
    expect(rows).toHaveLength(12)
    expect(rows[0]).toBe('Mois 3')
    expect(rows.at(-1)).toBe('Échéance · 3 ans')
    expect(within(table).getAllByRole('columnheader').map(text))
      .toEqual(['Observation', 'Barrière de rappel', 'Barrière de coupon', 'Rappel', 'Coupon'])
  })

  it('densité compacte : chiffres de tête et mention seulement', () => {
    render(<GenUIRenderer card={{ ...PHOENIX[0], density: 'compact' }} />)
    expect(screen.queryByText('Mécanisme')).toBeNull()
    expect(screen.queryByRole('table')).toBeNull()
    expect(screen.getByText(/^Simulation indicative sur/)).toBeInTheDocument()
  })

  it('note protégée : participation au pair, plancher, sans échéancier', () => {
    render(<GenUIRenderer card={NOTE[0]} />)
    expect(kpi('Participation au pair')).toMatch(/^\d+,\d %$/)
    expect(term('Plancher')).toBe('100 %')
    expect(term('Observations')).toBe('À maturité')
    expect(screen.queryByText(/Échéancier/)).toBeNull()
  })

  it('valeur seule : ni mode de panier ni barrière de rappel', () => {
    render(<GenUIRenderer card={BRC[0]} />)
    expect(term('Sous-jacents')).toBe('ASML.AS')
    expect(term('Protection')).toBe('60 %, observation continue')
    expect(screen.queryByText('Barrière de rappel', { selector: 'dt' })).toBeNull()
  })
})

describe('PayoffDiagramCard', () => {
  it('courbe résumée pour les lecteurs d’écran, repère de protection, coupon de référence', () => {
    render(<GenUIRenderer card={PHOENIX[1]} />)
    const img = screen.getByRole('img')
    expect(img).toHaveAccessibleName(/^Remboursement à maturité selon la performance finale du panier/)
    expect(img.querySelector('.payoff-line')).not.toBeNull()
    expect(img.querySelector('.payoff-touched')).toBeNull()
    expect(within(img).getByText('Protection')).toBeInTheDocument()
    expect(screen.getByText(/^Coupon de référence de 9,0 % par an/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Agrandir/ })).toBeInTheDocument()
  })

  it('barrière américaine : seconde courbe « barrière touchée »', () => {
    render(<GenUIRenderer card={BRC[1]} />)
    expect(screen.getByRole('img').querySelector('.payoff-touched')).not.toBeNull()
    expect(screen.getByText('Si la barrière a été touchée')).toBeInTheDocument()
  })
})

describe('ScenarioStressCard', () => {
  it('cinq scénarios, le central en gras, le choc initial en défavorable', () => {
    render(<GenUIRenderer card={PHOENIX[2]} />)
    const rows = screen.getAllByRole('row').slice(1)
    expect(rows.map((r) => text(within(r).getByRole('rowheader'))))
      .toEqual(['Central', 'Volatilités × 1,5', 'Corrélations − 0,2', 'Choc initial −20 %', 'Taux − 1 point'])
    expect(rows[0]).toHaveClass('is-central')
    const shock = within(rows[3]).getAllByRole('cell')
    expect(shock[0].firstElementChild).toHaveClass('tone-bad')  // valeur du produit plus basse
    expect(shock[2].firstElementChild).toHaveClass('tone-bad')  // perte en capital plus probable
    expect(within(rows[3]).getAllByRole('cell')[1].firstElementChild).not.toHaveClass('tone-bad')  // rappel : sans sens
    expect(screen.getByText(/^Au coupon de référence de 9,0 % par an/)).toBeInTheDocument()
  })

  it('reverse convertible : pas de colonne de rappel anticipé', () => {
    render(<GenUIRenderer card={BRC[2]} />)
    expect(screen.queryByRole('columnheader', { name: 'Rappel anticipé' })).toBeNull()
  })
})

describe('Synthèse du Structureur', () => {
  it('badge « Opinion IA · Structureur »', () => {
    const card: ThesisSynthesisCard = {
      id: 'structurer-asml', type: 'ThesisSynthesisCard', title: 'Synthèse Structureur', priority: 0.8,
      density: 'standard', pinned: false, epistemicKind: 'opinion', subjects: ['ASML.AS'],
      provenance: { sources: ['ia:structurer'], asOf: '2026-12-04T07:00:00Z', stale: false },
      agent: 'structurer', headline: 'Coupon généreux', stance: 'neutral', sections: [], points: ['Équilibre correct'],
      risks: ['Dispersion'],
    }
    render(<GenUIRenderer card={card} />)
    expect(screen.getByText('Opinion IA · Structureur')).toBeInTheDocument()
  })
})
