/** Analyses d'un produit structuré (spec product-analytics). Fixture produite par le backend (`dump_card`). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import fixture from '../../__fixtures__/product_analytics.json'
import type { BacktestCard, PricingGridCard, SensitivityCard } from '../../terminalTypes'
import { GenUIRenderer } from './GenUIRenderer'

const [BACKTEST, GRID, SENSITIVITY] = fixture.phoenix as unknown as [BacktestCard, PricingGridCard, SensitivityCard]
const [, BRC_SENSITIVITY] = fixture.brc as unknown as [PricingGridCard, SensitivityCard]
const [NOTE_GRID] = fixture.note as unknown as [PricingGridCard, SensitivityCard]
const text = (el: Element | null) => el?.textContent?.replace(/[   ]/g, ' ')
const kpi = (label: string) => text(screen.getByText(label, { selector: 'dt' }).nextElementSibling)

describe('BacktestCard', () => {
  it('badge, période, indicateurs et les quatre mises en garde', () => {
    render(<GenUIRenderer card={BACKTEST} />)
    expect(screen.getByText('Backtest historique', { selector: '.term-badge' })).toBeInTheDocument()
    expect(text(screen.getByText(/lancements hebdomadaires/))).toMatch(/^79 lancements hebdomadaires, du .+ au coupon de/)
    expect(kpi('Perte en capital')).toBe('81,0 %')
    expect(kpi('Pire cas')).toMatch(/^47,7 % · /)
    expect(kpi('Rendement annualisé moyen')).toMatch(/^[+−]\d+,\d %$/)
    const disclaimer = screen.getByText(/^Performances passées/)
    expect(disclaimer).toHaveClass('term-disclaimer')
    for (const warning of ['biais du survivant', 'se chevauchent', "Coupon d'aujourd'hui appliqué au passé"]) {
      expect(disclaimer.textContent).toContain(warning)
    }
  })

  it('tableau « Simulé · Historique » : rappel anticipé, perte en capital, durée de vie', () => {
    render(<GenUIRenderer card={BACKTEST} />)
    const table = screen.getByText('Simulé').closest('table')!
    expect(within(table).getAllByRole('columnheader').map(text)).toEqual(['Indicateur', 'Simulé', 'Historique'])
    expect(within(table).getAllByRole('rowheader').map(text))
      .toEqual(['Rappel anticipé', 'Perte en capital', 'Durée de vie moyenne'])
    const loss = within(table).getByText('Perte en capital').closest('tr')!
    expect(within(loss).getAllByRole('cell').map(text)).toEqual(['39,2 %', '81,0 %'])
  })

  it('frise : un point par lancement, dans l’ordre des dates, coloré selon l’issue', () => {
    const { container } = render(<GenUIRenderer card={BACKTEST} />)
    const dots = [...container.querySelectorAll('.strip-dot')]
    expect(dots).toHaveLength(BACKTEST.backtest.points.length)
    const xs = dots.map((d) => Number(d.getAttribute('cx')))
    expect(xs).toEqual([...xs].sort((a, b) => a - b))
    BACKTEST.backtest.points.forEach((p, i) => expect(dots[i]).toHaveClass(`outcome-${p.outcome}`))
    expect(screen.getByRole('img').getAttribute('aria-label')).toMatch(/^Total remboursé par date de lancement, 79 lancements/)
  })

  it('« Voir les données » déplie une ligne par lancement', async () => {
    render(<GenUIRenderer card={BACKTEST} />)
    const toggle = screen.getByRole('button', { name: 'Voir les données' })
    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    const table = document.getElementById(`${BACKTEST.id}-data`)!
    expect(within(table).getAllByRole('row')).toHaveLength(BACKTEST.backtest.points.length + 1)
  })
})

describe('PricingGridCard', () => {
  it('axes, cellule du produit mise en évidence au coupon de la term sheet, perte en second', () => {
    render(<GenUIRenderer card={GRID} />)
    expect(screen.getByText('Simulation indicative', { selector: '.term-badge' })).toBeInTheDocument()
    const table = screen.getByRole('table')
    expect(within(table).getAllByRole('columnheader').map(text))
      .toEqual(['Protection', '1 an', '2 ans', '3 ans', '4 ans', '5 ans'])
    expect(within(table).getAllByRole('rowheader').map(text)).toEqual(['50 %', '55 %', '60 %', '65 %', '70 %'])
    const product = table.querySelector('td.is-product')!
    expect(product).toHaveAttribute('aria-current', 'true')
    expect(text(product)).toBe('19,1 %perte 39 %')
    expect(product.getAttribute('title')?.replace(/[   ]/g, ' ')).toBe('Protection 60 % · 3 ans : coupon au pair 19,1 % par an, perte en capital 39,2 %')
    expect(table.querySelectorAll('td.is-product')).toHaveLength(1)
    expect(screen.getByText(/^Simulation indicative sur/)).toHaveClass('term-disclaimer')
  })

  it('cellule sans valeur positive : tiret, sans teinte', () => {
    const cells = GRID.grid.cells.map((row, i) => (i === 0 ? [{ fairPct: null, lossProbability: 12 }, ...row.slice(1)] : row))
    render(<GenUIRenderer card={{ ...GRID, grid: { ...GRID.grid, cells } }} />)
    const first = screen.getByRole('table').querySelector('td')!
    expect(text(first.querySelector('.term-heat-value'))).toBe('—')
    expect(first.style.background).toBe('')
  })

  it('note protégée : plancher en lignes, participation au pair', () => {
    render(<GenUIRenderer card={NOTE_GRID} />)
    expect(screen.getByText(/^Participation au pair et probabilité de perte en capital, par plancher/)).toBeInTheDocument()
    expect(within(screen.getByRole('table')).getAllByRole('rowheader').map(text))
      .toEqual(['80 %', '85 %', '90 %', '95 %', '100 %'])
  })
})

describe('SensitivityCard', () => {
  it('central puis six chocs, écart de valeur coloré, coupon sans couleur', () => {
    render(<GenUIRenderer card={SENSITIVITY} />)
    const table = screen.getAllByRole('table')[0]
    const rows = within(table).getAllByRole('rowheader').map(text)
    expect(rows).toEqual(['Central', ...SENSITIVITY.sensitivities.rows.map((r) => r.label)])
    expect(rows).toHaveLength(7)
    const row = within(table).getByText('Corrélations − 10 points').closest('tr')!
    const [fair, fairChange, , valueChange] = within(row).getAllByRole('cell')
    expect(text(fair)).toBe('19,3 %')
    expect(text(fairChange)).toBe('+0,2 pt')
    expect(fairChange.querySelector('.change')).toBeNull()
    expect(text(valueChange)).toBe('−0,3 pt')
    expect(valueChange.querySelector('.change')).toHaveClass('down')
  })

  it('par sous-jacent : trié par écart, le premier « fait le prix »', () => {
    render(<GenUIRenderer card={SENSITIVITY} />)
    const table = screen.getAllByRole('table')[1]
    expect(within(table).getAllByRole('rowheader').map(text)).toEqual(['MSFTfait le prix', 'NVDA', 'AMD'])
  })

  it('valeur seule : pas de section par sous-jacent', () => {
    render(<GenUIRenderer card={BRC_SENSITIVITY} />)
    expect(screen.getAllByRole('table')).toHaveLength(1)
    expect(screen.queryByText('fait le prix')).toBeNull()
  })
})
