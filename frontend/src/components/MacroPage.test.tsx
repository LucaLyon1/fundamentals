import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Macro } from '../api'
import fixture from '../__fixtures__/macro.json'
import { ABSENT } from '../format'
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
const SHOWN = ['cape', 'tobin-q', 'hy-spread']

describe('onglet Macro : tableau de bord', () => {
  it('ouverture : les quatre cartes demandées, dans l’ordre, et rien d’autre', () => {
    // Scénario « Ouverture de l'onglet ».
    render(<MacroPage data={MACRO} />)
    const board = document.querySelector<HTMLElement>('.macro-board')!
    const cards = [...board.children].map((c) => c.getAttribute('data-series') ?? c.querySelector('h4')!.textContent)
    expect(cards).toEqual(['cape', 'tobin-q', 'Courbe des taux américains', 'hy-spread'])
    expect(document.querySelectorAll('article[data-series]')).toHaveLength(3)
    expect(screen.queryAllByRole('heading', { level: 2 })).toHaveLength(0)
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('séries retirées de l’onglet : ni Buffett, ni S&P 500 / M2, ni VIX, toujours servies par l’API', () => {
    // Scénario « Séries retirées de l'onglet ».
    render(<MacroPage data={MACRO} />)
    const removed = ['buffett', 'sp500-m2', 'vix']
    for (const id of removed) expect(document.querySelector(`[data-series="${id}"]`)).toBeNull()
    const served = [...MACRO.valuation, ...MACRO.markets].flatMap((g) => g.series.map((s) => s.id))
    expect(served).toEqual(expect.arrayContaining(removed))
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

  it('premier chargement : courbe des taux sans le 2 ans (FRED), CAPE et écart high yield en chargement', async () => {
    // Scénario « Premier chargement ».
    const data = withSeries((s) => (s.source === 'yahoo' ? s : { ...s, dataStatus: 'unavailable', last: null, history: [] }),
      { refreshing: true })
    render(<MacroPage data={data} />)
    const curve = screen.getByRole('region', { name: 'Courbe des taux américains' })
    await userEvent.click(within(curve).getByRole('button', { name: 'Voir les données' }))
    const today = within(curve).getAllByRole('row').slice(1).map((r) => [r.children[0].textContent, r.children[1].textContent])
    expect(today.map(([m]) => m)).toEqual(['3 mois', '2 ans', '5 ans', '10 ans', '30 ans'])
    expect(today.filter(([, v]) => v === ABSENT).map(([m]) => m)).toEqual(['2 ans'])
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
    expect(tip).toHaveTextContent(/quartiles .* déciles D1 et D9/)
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

  it('échelle de temps sous les courbes de valorisation : années au pas qui en garde sept au plus', () => {
    // Scénario « Échelle de temps ».
    render(<MacroPage data={MACRO} />)
    for (const id of ['cape', 'tobin-q']) {
      const years = [...tile(id).querySelectorAll('.tile-axis span')].map((s) => Number(s.textContent))
      expect(years.length).toBeGreaterThan(0)
      expect(years.length).toBeLessThanOrEqual(7)
      expect(years).toEqual([...years].sort((a, b) => a - b))
    }
  })
})
