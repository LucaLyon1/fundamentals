import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ActionWindow, BrokerAction, EpsRevision, StockRevisions, VoteChange } from '../api'
import { AnalystRevisions } from './AnalystRevisions'

const window30: ActionWindow = {
  days: 30, upgrades: 2, downgrades: 0, initiations: 0, maintained: 1, targetRaised: 1, targetLowered: 0,
}
const vote: VoteChange = { since: '-1m', buy: 2, hold: -2, sell: 0, scoreFrom: 2.1, scoreTo: 2.0, scoreChange: -0.1 }
const upgrade: BrokerAction = {
  date: '2026-11-12', firm: 'Morgan Stanley', action: 'upgrade', fromGrade: 'Equal-Weight', toGrade: 'Overweight',
  priorTarget: 140, target: 165,
}
const eps0y: EpsRevision = {
  period: '0y', current: 6.2, change7d: 0.4, change30d: 3.33, change90d: -7.2, upLast30d: 5, downLast30d: 1,
  currency: 'USD',
}

function revisions(overrides: Partial<StockRevisions> = {}): StockRevisions {
  return {
    votes: [vote],
    actions: { windows: [window30, { ...window30, days: 90 }], recent: [upgrade] },
    eps: [eps0y],
    fetchedAt: '2026-12-03T10:00:00Z',
    refreshing: false,
    ...overrides,
  }
}

const show = (r: StockRevisions) => render(<AnalystRevisions revisions={r} currency="USD" />)
const group = (name: string) => document.querySelector(`[data-group="${name}"]`) as HTMLElement
const cells = (row: Element) => [...row.querySelectorAll('td')]

describe('révisions des analystes', () => {
  it('titre, ligne de présentation et trois groupes dans l’ordre', () => {
    show(revisions())
    expect(screen.getByRole('heading', { name: 'Révisions des analystes' })).toBeInTheDocument()
    expect(screen.getByText('Dérivée seconde : comment évolue le jugement des analystes')).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent))
      .toEqual(['Votes', 'Actions des courtiers', 'Révisions de BPA'])
  })

  it('amélioration du consensus : écarts signés et score', () => {
    show(revisions())
    const row = group('votes').querySelector('[data-since="-1m"]')!
    expect(row.querySelector('th')).toHaveTextContent('Depuis −1 mois')
    const [buy, hold, sell, score] = cells(row)
    expect(buy).toHaveTextContent('+2')
    expect(buy).toHaveClass('tone-good')
    expect(hold).toHaveTextContent('−2')
    expect(hold.className).not.toMatch(/tone-/)
    expect(sell).toHaveTextContent('0')
    expect(sell.className).not.toMatch(/tone-/)
    expect(score).toHaveTextContent('2,10 → 2,00')
    expect(score).toHaveClass('tone-good')
  })

  it('score inconnu : « — »', () => {
    show(revisions({ votes: [{ ...vote, since: '-3m', scoreFrom: null, scoreChange: null }] }))
    const [, , , score] = cells(group('votes').querySelector('[data-since="-3m"]')!)
    expect(score).toHaveTextContent('—')
  })

  it('votes indisponibles', () => {
    show(revisions({ votes: [] }))
    expect(within(group('votes')).getByText('Votes indisponibles')).toBeInTheDocument()
  })

  it('décompte des actions : relèvements favorables, zéros sans couleur', () => {
    show(revisions())
    const [upgrades, downgrades, , , raised] = cells(group('actions').querySelector('[data-days="30"]')!)
    expect(upgrades).toHaveTextContent('2')
    expect(upgrades).toHaveClass('tone-good')
    expect(downgrades).toHaveTextContent('0')
    expect(downgrades.className).not.toMatch(/tone-/)
    expect(raised).toHaveClass('tone-good')
  })

  it('relèvement listé : date, courtier, type, opinions et objectifs', () => {
    show(revisions())
    const row = within(group('actions')).getByText('Morgan Stanley').closest('tr')!
    const [date, firm, action, grades, target] = cells(row)
    expect(date).toHaveTextContent('12 nov 26')
    expect(firm).toHaveTextContent('Morgan Stanley')
    expect(action).toHaveTextContent('Relèvement')
    expect(action).toHaveClass('tone-good')
    expect(grades).toHaveTextContent('Equal-Weight → Overweight')
    expect(target).toHaveTextContent('140,00 → 165,00 USD')
  })

  it('initiation sans opinion ni objectif d’avant', () => {
    const init: BrokerAction = { ...upgrade, action: 'init', fromGrade: null, priorTarget: null }
    show(revisions({ actions: { windows: [window30], recent: [init] } }))
    const [, , action, grades, target] = cells(within(group('actions')).getByText('Morgan Stanley').closest('tr')!)
    expect(action).toHaveTextContent('Initiation')
    expect(action.className).not.toMatch(/tone-/)
    expect(grades.textContent).toBe('Overweight')
    expect(target).toHaveTextContent(/^165,00 USD$/)
  })

  it('aucune action : décompte à zéro, puis message', () => {
    const zero = { ...window30, upgrades: 0, maintained: 0, targetRaised: 0 }
    show(revisions({ actions: { windows: [zero, { ...zero, days: 90 }], recent: [] } }))
    expect(cells(group('actions').querySelector('[data-days="30"]')!).map((c) => c.textContent)).toEqual(Array(6).fill('0'))
    expect(within(group('actions')).getByText('Aucune action de courtier sur 90 jours')).toBeInTheDocument()
  })

  it('ligne de l’exercice en cours : BPA, variations et nombre de révisions', () => {
    show(revisions())
    const row = group('eps').querySelector('[data-period="0y"]')!
    expect(row.querySelector('th')).toHaveTextContent('Exercice en cours')
    const [current, d7, d30, d90, counts] = cells(row)
    expect(current).toHaveTextContent('6,20 USD')
    expect(d30).toHaveTextContent('+3,3 %')
    expect(d30).toHaveClass('tone-good')
    expect(d7).toHaveTextContent('+0,4 %')
    expect(d7).toHaveClass('tone-neutral')
    expect(d90).toHaveTextContent('−7,2 %')
    expect(d90).toHaveClass('tone-very-bad')
    expect(counts).toHaveTextContent('↑ 5 · ↓ 1')
  })

  it('variation inconnue : « — »', () => {
    show(revisions({ eps: [{ ...eps0y, change7d: null }] }))
    expect(cells(group('eps').querySelector('[data-period="0y"]')!)[1]).toHaveTextContent('—')
  })

  it('estimations de BPA indisponibles', () => {
    show(revisions({ eps: [] }))
    expect(within(group('eps')).getByText('Estimations de BPA indisponibles')).toBeInTheDocument()
  })

  it('première ouverture : votes affichés, deux groupes en chargement', () => {
    show(revisions({ actions: null, eps: null, fetchedAt: null, refreshing: true }))
    expect(group('votes').querySelector('[data-since="-1m"]')).not.toBeNull()
    expect(within(group('actions')).getByRole('status')).toHaveTextContent('Chargement des révisions…')
    expect(within(group('eps')).getByRole('status')).toHaveTextContent('Chargement des révisions…')
  })

  it('récupération échouée : révisions indisponibles', () => {
    show(revisions({ actions: null, eps: null, fetchedAt: null, refreshing: false }))
    expect(within(group('actions')).getByText('Révisions indisponibles')).toBeInTheDocument()
    expect(within(group('eps')).getByText('Révisions indisponibles')).toBeInTheDocument()
  })
})
