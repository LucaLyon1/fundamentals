/** Cartes d'un produit structuré (spec product-structurer). Fixture produite par le backend (`dump_card`). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import fixture from '../../__fixtures__/product.json'
import type {
  PayoffDiagramCard, ProductSummaryCard, ScenarioStressCard, TermSheetCard, TerminalCard, ThesisSynthesisCard,
} from '../../terminalTypes'
import { basketCard, productSummaryCard } from '../../terminal-test-utils'
import { GenUIRenderer } from './GenUIRenderer'
import { TerminalActionsContext } from './structuring'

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

describe('ProductSummaryCard', () => {
  const stats = { ...productSummaryCard().stats, lossProbability: 18, meanLossPct: 31, expectedLifeYears: 1.4 }

  it('Ce que l’on peut perdre et durée de vie probable : chiffres clés, puis l’exemple de perte', () => {
    render(<GenUIRenderer card={productSummaryCard({ stats })} />)
    expect(kpi('Risque de perte en capital')).toBe('18 %')
    expect(kpi('Perte moyenne dans ce cas')).toBe('−31 %')
    expect(kpi('Durée de vie probable')).toBe('1,4 an')
    const loss = screen.getByRole('region', { name: 'Ce que vous pouvez perdre' })
    expect(text(loss)).toContain('Si la moins performante des 3 valeurs finit à −50 %, vous récupérez 50 % du nominal.')
    expect(screen.getAllByRole('heading', { level: 4 }).map((h) => h.textContent))
      .toEqual(['Ce que vous recevez', 'Ce que vous pouvez perdre', 'Le prix du coupon', 'Dans le passé'])
  })

  it('Infobulle de la barrière : atteinte au clavier, en langage courant, première occurrence seulement', async () => {
    render(<GenUIRenderer card={productSummaryCard()} />)
    const barrier = screen.getAllByText('barrière', { selector: '.term-explained' })
    expect(barrier).toHaveLength(1)
    for (let i = 0; i < 20 && document.activeElement !== barrier[0]; i++) await userEvent.tab()
    expect(barrier[0]).toHaveFocus()
    const tip = screen.getByRole('tooltip')
    expect(tip).toHaveTextContent('sous lequel un coupon n’est pas versé ou le capital n’est plus protégé')
    expect(barrier[0]).toHaveAttribute('aria-describedby', tip.id)
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('tooltip')).toBeNull()
    expect(screen.getAllByText('worst-of', { selector: '.term-explained' })).toHaveLength(1)
  })

  it('Mention présente : badge et mention de simulation indicative', () => {
    render(<GenUIRenderer card={productSummaryCard()} />)
    expect(screen.getByText('Simulation indicative')).toBeInTheDocument()
    expect(screen.getByText(productSummaryCard().disclaimer)).toHaveClass('term-disclaimer')
  })
})

describe('Boutons de détail', () => {
  function renderWithTerminal(card: ProductSummaryCard, canvas: TerminalCard[] = [card], running = false) {
    const submit = vi.fn()
    render(
      <TerminalActionsContext.Provider value={{ submit, running, cards: canvas }}>
        <GenUIRenderer card={card} />
      </TerminalActionsContext.Provider>,
    )
    return submit
  }
  const buttons = () => within(screen.getByRole('group', { name: 'Détails du produit' }))
    .getAllByRole('button').map((b) => b.textContent)
  const backtest = { launches: 900, firstLaunch: '2008-01-07', lastLaunch: '2023-12-04', lossFrequency: 12,
    earlyRecallFrequency: 71 }

  it('Bouton Stress test : la demande part telle quelle', async () => {
    const submit = renderWithTerminal(productSummaryCard({ backtest }))
    expect(buttons()).toEqual(['Term sheet', 'Panier', 'Stress test', 'Backtest', 'Grille des coupons', 'Sensibilités'])
    await userEvent.click(screen.getByRole('button', { name: 'Stress test' }))
    expect(submit).toHaveBeenCalledWith('Montre le stress test de ce produit')
  })

  it('Détail déjà affiché : son bouton disparaît, pour ce produit seulement', () => {
    const card = productSummaryCard({ backtest })
    const shown = { ...PHOENIX[2], type: 'BacktestCard' } as unknown as TerminalCard
    const other = { ...PHOENIX[0], productId: 'another-product' } as TerminalCard
    const basket = basketCard({ basketId: card.basketId! })
    renderWithTerminal(card, [card, shown, other, basket])
    expect(buttons()).toEqual(['Term sheet', 'Stress test', 'Grille des coupons', 'Sensibilités'])
  })

  it('pas de Panier pour une valeur seule, pas de Backtest sans backtest', () => {
    renderWithTerminal(productSummaryCard({ basketId: null }))
    expect(buttons()).toEqual(['Term sheet', 'Stress test', 'Grille des coupons', 'Sensibilités'])
  })

  it('inactifs pendant un tour, absents hors de l’onglet Terminal', () => {
    const card = productSummaryCard()
    const { unmount } = render(
      <TerminalActionsContext.Provider value={{ submit: vi.fn(), running: true, cards: [card] }}>
        <GenUIRenderer card={card} />
      </TerminalActionsContext.Provider>,
    )
    expect(screen.getByRole('button', { name: 'Stress test' })).toBeDisabled()
    unmount()
    render(<GenUIRenderer card={card} />)
    expect(screen.queryByRole('group', { name: 'Détails du produit' })).toBeNull()
  })
})
