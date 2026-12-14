import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Stock } from './api'
import ftse100 from './__fixtures__/ftse100.json'
import { COLUMNS, currencyContext, headerText, type ColumnId } from './columns'
import { stock } from './test-utils'

const FTSE = ftse100.stocks as Stock[]
const byTicker = (t: string) => FTSE.find((s) => s.ticker === t)!
const col = (id: ColumnId) => COLUMNS.find((c) => c.id === id)!

function cellText(id: ColumnId, s: Stock, indexCurrency: string): string | null {
  const node = col(id).render(s, currencyContext(indexCurrency))
  if (node == null) return null
  return render(<>{node}</>).container.textContent
}

const headers = (indexCurrency: string) => {
  const ctx = currencyContext(indexCurrency)
  return Object.fromEntries(COLUMNS.map((c) => [c.id, headerText(c, ctx)]))
}

describe('colonnes', () => {
  it('20 colonnes dans l’ordre des familles, Var. j après Clôture', () => {
    expect(COLUMNS).toHaveLength(20)
    expect(COLUMNS.slice(2, 5).map((c) => c.header)).toEqual(['Clôture', 'Var. j', 'Cap.'])
    expect([...new Set(COLUMNS.map((c) => c.family))]).toEqual(
      ['Identité', 'Marché', 'Valorisation', 'Analystes', 'Volatilité', 'Dividende', 'Agenda'])
    expect(COLUMNS.filter((c) => c.family === 'Valorisation').map((c) => c.header)).toEqual(['PER', 'EPS', 'PEG', 'EV/EBITDA', 'P/CF'])
    expect(COLUMNS.filter((c) => c.family === 'Volatilité').map((c) => c.header)).toEqual(['10 j', '30 j', '50 j', '1 an'])
    expect(COLUMNS.filter((c) => c.family === 'Volatilité').every((c) => c.tone == null)).toBe(true)
  })

  it('indice en pence : en-têtes GBp et £', () => {
    const h = headers('GBp')
    expect([h.lastClose, h.marketCap, h.eps, h.targetPrice]).toEqual(['Clôture GBp', 'Cap.', 'EPS £', 'Objectif GBp'])
  })

  it('indice en dollars : en-têtes $', () => {
    const h = headers('USD')
    expect([h.lastClose, h.marketCap, h.eps, h.targetPrice]).toEqual(['Clôture $', 'Cap.', 'EPS $', 'Objectif $'])
  })

  it('valeur du FTSE cotée en dollars : code USD dans Clôture et Objectif, symbole $ dans Cap.', () => {
    const cpg = byTicker('CPG.L')
    expect(cellText('lastClose', cpg, 'GBp')).toMatch(/ USD$/)
    expect(cellText('targetPrice', cpg, 'GBp')).toMatch(/ USD$/)
    expect(cellText('marketCap', cpg, 'GBp')).toMatch(/^\d+(,\d+)? Md\$$/) // compacte, sans code supplémentaire
    expect(cellText('lastClose', byTicker('MTLN.L'), 'GBp')).toMatch(/ EUR$/)
  })

  it('EPS en devise de reporting : HSBA.L', () => {
    const hsba = byTicker('HSBA.L')
    expect(cellText('lastClose', hsba, 'GBp')).not.toMatch(/[A-Z]{3}$/)
    expect(cellText('marketCap', hsba, 'GBp')).toMatch(/Md£$/) // pence ramenés aux livres
    expect(cellText('eps', hsba, 'GBp')).toBe('1,14 USD')
  })

  it('devise des comptes inconnue : EPS sans code', () => {
    expect(cellText('eps', stock({ eps: 5, financialCurrency: null }), 'USD')).toBe('5,00')
  })

  it('capitalisation compacte : 5,17 T$, unité dans la cellule', () => {
    expect(cellText('marketCap', stock({ marketCap: 5167353167872, currency: 'USD' }), 'USD')).toBe('5,17 T$')
  })

  it('valeur sans exception : nombre seul', () => {
    expect(cellText('lastClose', stock({ lastClose: 1234.5 }), 'USD')).toBe('1 234,50')
  })
})

describe('unité hors capitales', () => {
  it('l’unité est rendue à part, pour que « GBp » ne devienne pas « GBP »', async () => {
    const { render: r, screen } = await import('@testing-library/react')
    const { HeaderCell } = await import('./components/HeaderCell')
    const { HELP } = await import('./help')
    const ctx = currencyContext('GBp')
    r(<table><thead><tr><HeaderCell help={HELP.lastClose} align="right" label="Clôture" unit={col('lastClose').unit!(ctx)} sorted={null} onSort={() => {}} /></tr></thead></table>)
    const unit = screen.getByRole('button', { name: 'Clôture GBp' }).querySelector('.unit')!
    expect(unit.textContent).toBe('GBp')
  })
})
