import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Macro } from '../api'
import fixture from '../__fixtures__/macro.json'
import { MACRO_HELP } from '../help'
import { MacroPage } from './MacroPage'

const MACRO = fixture as Macro

/** Copie de la fixture où `patch` modifie chaque série. */
function withSeries(patch: (s: Record<string, unknown>) => Record<string, unknown>, extra: Partial<Macro> = {}): Macro {
  const groups = <G extends { series: object[] }>(gs: G[]) =>
    gs.map((g) => ({ ...g, series: g.series.map((s) => patch(s as Record<string, unknown>)) }))
  return {
    ...MACRO, valuation: groups(MACRO.valuation), markets: groups(MACRO.markets), economy: groups(MACRO.economy), ...extra,
  } as Macro
}

const tile = (id: string) => document.querySelector<HTMLElement>(`article[data-series="${id}"]`)!
const SHOWN = ['cape', 'buffett', 'tobin-q', 'sp500-m2', 'vix', 'hy-spread']

describe('onglet Macro : tableau de bord', () => {
  it('ouverture : les sept cartes demandées, dans l’ordre, et rien d’autre', () => {
    // Scénario « Ouverture de l'onglet ».
    render(<MacroPage data={MACRO} />)
    const board = document.querySelector<HTMLElement>('.macro-board')!
    const cards = [...board.children].map((c) => c.getAttribute('data-series') ?? c.querySelector('h4')!.textContent)
    expect(cards).toEqual(['cape', 'buffett', 'tobin-q', 'sp500-m2', 'Courbe des taux américains', 'vix', 'hy-spread'])
    expect(document.querySelectorAll('article[data-series]')).toHaveLength(6)
    expect(screen.queryAllByRole('heading', { level: 2 })).toHaveLength(0)
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('courbe des taux : aujourd’hui, il y a 1 mois et il y a 1 an, une ligne par maturité', async () => {
    // Scénario « Données de la courbe des taux ».
    render(<MacroPage data={MACRO} />)
    const curve = screen.getByRole('region', { name: 'Courbe des taux américains' })
    await userEvent.click(within(curve).getByRole('button', { name: 'Voir les données' }))
    const table = within(curve).getByRole('table')
    expect(within(table).getAllByRole('columnheader').map((th) => th.textContent))
      .toEqual(['Maturité', 'Aujourd’hui', 'Il y a 1 mois', 'Il y a 1 an'])
    expect(within(table).getAllByRole('rowheader').map((th) => th.textContent)).toEqual(['3 mois', '2 ans', '5 ans', '10 ans', '30 ans'])
  })

  it('premier chargement : VIX rempli, cartes FRED et Shiller en chargement', () => {
    // Scénario « Premier chargement ».
    const data = withSeries((s) => (s.source === 'yahoo' ? s : { ...s, dataStatus: 'unavailable', last: null, history: [] }),
      { refreshing: true })
    render(<MacroPage data={data} />)
    expect(tile('vix').querySelector('.tile-value')).not.toHaveTextContent('—')
    expect(within(tile('hy-spread')).getAllByLabelText('Chargement').length).toBeGreaterThan(0)
    expect(within(tile('cape')).getAllByLabelText('Chargement').length).toBeGreaterThan(0)
  })

  it('infobulle du CAPE, au clavier', async () => {
    render(<MacroPage data={MACRO} />)
    const label = within(tile('cape')).getByText('CAPE de Shiller')
    while (document.activeElement !== label) await userEvent.tab()
    const tip = document.getElementById(label.getAttribute('aria-describedby')!)!
    expect(tip).toHaveAttribute('role', 'tooltip')
    expect(tip).toBeVisible()
    expect(tip).toHaveTextContent(/Shiller/)
    await userEvent.keyboard('{Escape}')
    expect(tip).not.toBeVisible()
  })

  it('pied de l’onglet : mention des sources sous les cartes', () => {
    // Scénario « Pied de l'onglet ».
    render(<MacroPage data={MACRO} />)
    const sources = screen.getByText(/^Sources : Yahoo Finance, FRED \(Réserve fédérale de Saint-Louis\) et Robert Shiller \(shillerdata\.com\)\. Données de clôture, rafraîchies une fois par jour\.$/)
    const board = document.querySelector('.macro-board')!
    expect(board.compareDocumentPosition(sources) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('chaque carte a son aide, et l’aide ne couvre que les cartes', () => {
    expect(Object.keys(MACRO_HELP).sort()).toEqual([...SHOWN].sort())
  })
})
