import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Macro, MarketSeries } from '../api'
import fixture from '../__fixtures__/macro.json'
import { MACRO_HELP } from '../help'
import { MacroPage } from './MacroPage'

const MACRO = fixture as Macro

/** Copie de la fixture où `patch` modifie chaque série de marché ou indicateur. */
function withSeries(patch: (s: Record<string, unknown>) => Record<string, unknown>, extra: Partial<Macro> = {}): Macro {
  const groups = <G extends { series: object[] }>(gs: G[]) =>
    gs.map((g) => ({ ...g, series: g.series.map((s) => patch(s as Record<string, unknown>)) }))
  return { ...MACRO, markets: groups(MACRO.markets), economy: groups(MACRO.economy), ...extra } as Macro
}

const section = (name: string) => screen.getByRole('region', { name })
const headers = (name: string) => within(section(name)).getAllByRole('columnheader').map((th) => th.textContent)
const groupTitles = (name: string) => within(section(name)).getAllByRole('rowheader')
  .filter((th) => th.getAttribute('scope') === 'rowgroup').map((th) => th.textContent)
const row = (id: string) => document.querySelector<HTMLElement>(`tr[data-series="${id}"]`)!
const cells = (id: string) => within(row(id)).getAllByRole('cell')

describe('onglet Macro : tableaux', () => {
  it('ouverture : Marchés puis Économie, groupes et colonnes dans l’ordre', () => {
    render(<MacroPage data={MACRO} />)
    const [markets, economy] = screen.getAllByRole('heading', { level: 2 })
    expect([markets.textContent, economy.textContent]).toEqual(['Marchés', 'Économie'])
    expect(groupTitles('Marchés')).toEqual(['Indices actions', 'Taux américains', 'Devises et crypto', 'Matières premières', 'Risque'])
    expect(groupTitles('Économie')).toEqual(['Croissance et emploi', 'Inflation', 'Politique monétaire'])
    expect(headers('Marchés')).toEqual(['Série', 'Dernier', 'Date', '1 j', '1 sem.', '1 mois', 'YTD', '1 an', 'Tendance 1 an']
      .map((h) => expect.stringContaining(h)))
    expect(headers('Économie')).toEqual(['Indicateur', 'Zone', 'Dernier', 'Période', 'Précédent', 'Écart', 'Il y a 1 an', 'Tendance 2 ans']
      .map((h) => expect.stringContaining(h)))
    // Un seul tableau par section : les colonnes s'alignent d'un groupe à l'autre.
    expect(within(section('Marchés')).getAllByRole('table')).toHaveLength(1)
  })

  it('formats : niveaux, dates, pb, périodes et courbes', () => {
    render(<MacroPage data={MACRO} />)
    expect(within(row('sp500')).getByRole('rowheader')).toHaveTextContent('S&P 500')
    expect(cells('sp500')[0]).toHaveTextContent('7 344,73')
    expect(cells('sp500')[1]).toHaveTextContent('30 nov 26')
    expect(cells('us10y')[0]).toHaveTextContent('4,92 %')
    expect(cells('hy-spread')[0]).toHaveTextContent('368 pb')
    expect(cells('eurusd')[0]).toHaveTextContent(/^1,09\d\d$/)
    expect(cells('fed-funds')[2]).toHaveTextContent(/^depuis le/)
    expect(cells('us-gdp')[2]).toHaveTextContent('T3 26')
    expect(cells('us-payrolls')[1]).toHaveTextContent('+165 k')
    expect(within(row('sp500')).getByRole('img', { name: /^Tendance sur 1 an : de .+ à 7.344,73$/ })).toBeInTheDocument()
    expect(within(row('us-unemployment')).getByRole('img', { name: /^Tendance sur 2 ans : de .+ à 4,1.%$/ })).toBeInTheDocument()
  })

  it('hausse du pétrole : vert, signe + et flèche ▲', () => {
    render(<MacroPage data={withSeries((s) => (s.id === 'wti' ? { ...s, change1d: 1.2 } : s))} />)
    const change = cells('wti')[2].querySelector('.change')!
    expect(change).toHaveClass('up')
    expect(change).toHaveTextContent('▲ +1,2 %')
  })

  it('hausse du VIX : « +7,0 % », sans couleur de hausse ni de baisse', () => {
    render(<MacroPage data={withSeries((s) => (s.id === 'vix' ? { ...s, change1d: 7 } : s))} />)
    expect(cells('vix')[2]).toHaveTextContent('+7,0 %')
    expect(cells('vix')[2].querySelector('.change')).toBeNull()
    // Les taux non plus ne sont pas colorés.
    expect(cells('us10y')[2].querySelector('.change')).toBeNull()
  })

  it('fond de mouvement fort sur 1 j seulement', () => {
    render(<MacroPage data={withSeries((s) => (s.id === 'gold' ? { ...s, change1d: -4, change1m: -6 } : s))} />)
    expect(cells('gold')[2].querySelector('.change')).toHaveClass('strong')
    expect(cells('gold')[4].querySelector('.change')).not.toHaveClass('strong')
  })

  it('infobulle de la pente, au clavier', async () => {
    render(<MacroPage data={MACRO} />)
    const label = within(row('us2s10s')).getByText('Pente 10 ans – 2 ans')
    while (document.activeElement !== label) await userEvent.tab()
    const tip = document.getElementById(label.getAttribute('aria-describedby')!)!
    expect(tip).toHaveAttribute('role', 'tooltip')
    expect(tip).toBeVisible()
    expect(tip).toHaveTextContent(/inversée/)
    expect(tip).toHaveTextContent(/10 ans et à 2 ans/)
    expect(tip).toHaveTextContent(/FRED/)
    await userEvent.keyboard('{Escape}')
    expect(tip).not.toBeVisible()
  })

  it('premier chargement : séries Yahoo remplies, séries FRED en chargement', () => {
    const data = withSeries((s) => (s.source === 'fred' ? { ...s, dataStatus: 'unavailable', last: null } : s), { refreshing: true })
    render(<MacroPage data={data} />)
    expect(cells('sp500')[0]).toHaveTextContent('7 344,73')
    expect(cells('us2y')[0].querySelector('.skeleton')).not.toBeNull()
    expect(cells('us-cpi')[1].querySelector('.skeleton')).not.toBeNull()
  })

  it('série jamais récupérée, hors rafraîchissement : « — »', () => {
    const empty = (s: Record<string, unknown>) => (s.id === 'copper'
      ? { ...s, dataStatus: 'unavailable', last: null, lastDate: null, change1d: null, change1w: null, change1m: null,
        changeYtd: null, change1y: null, history: [] } satisfies Partial<MarketSeries> : s)
    render(<MacroPage data={withSeries(empty)} />)
    cells('copper').forEach((td) => expect(td).toHaveTextContent('—'))
  })

  it('pied de l’onglet : mention des sources', () => {
    render(<MacroPage data={MACRO} />)
    expect(screen.getByText(/^Sources : Yahoo Finance et FRED \(Réserve fédérale de Saint-Louis\)\. Données de clôture, rafraîchies une fois par jour\.$/))
      .toBeInTheDocument()
  })

  it('chaque série de la fixture serveur a son aide', () => {
    const ids = [...MACRO.markets, ...MACRO.economy].flatMap((g) => g.series.map((s) => s.id))
    expect(ids).toHaveLength(36)
    expect(ids.filter((id) => !MACRO_HELP[id])).toEqual([])
    expect(Object.keys(MACRO_HELP).sort()).toEqual([...ids].sort())
  })
})
