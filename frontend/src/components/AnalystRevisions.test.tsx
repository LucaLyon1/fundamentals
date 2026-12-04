import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ConsensusMonth, VoteChange } from '../api'
import { AnalystRevisions } from './AnalystRevisions'

const vote: VoteChange = { since: '-1m', buy: 2, hold: -2, sell: 0, scoreFrom: 2.1, scoreTo: 2.0, scoreChange: -0.1 }
// Mois en cours : 25 Buy (10 strong buy + 15 buy), 10 Hold, 1 Sell.
const now: ConsensusMonth = { period: '0m', strongBuy: 10, buy: 15, hold: 10, sell: 1, strongSell: 0 }

const show = (votes: VoteChange[], trend: ConsensusMonth[] | null = [now]) =>
  render(<AnalystRevisions votes={votes} trend={trend} />)
const cells = (since: string) => [...document.querySelector(`[data-since="${since}"]`)!.querySelectorAll('td')]

describe('révisions des analystes', () => {
  it('titre et seulement les colonnes Buy, Hold, Sell', () => {
    show([vote])
    expect(screen.getByRole('heading', { name: 'Révisions des analystes' })).toBeInTheDocument()
    expect(screen.getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['', 'Buy', 'Hold', 'Sell'])
  })

  it('amélioration du consensus : total actuel et écart signé, seul l’écart coloré', () => {
    show([vote])
    expect(document.querySelector('[data-since="-1m"] th')).toHaveTextContent('Depuis −1 mois')
    const [buy, hold, sell] = cells('-1m')
    expect(buy).toHaveTextContent('25 (+2)')
    expect(buy.className).not.toMatch(/tone-/)
    expect(buy.querySelector('span')).toHaveClass('tone-good')
    expect(hold).toHaveTextContent('10 (−2)')
    expect(hold.querySelector('span')!.className).toBe('')
    expect(sell).toHaveTextContent('1 (0)')
    expect(sell.querySelector('span')!.className).toBe('')
  })

  it('trois horizons, dans l’ordre du consensus', () => {
    show([vote, { ...vote, since: '-2m' }, { ...vote, since: '-3m' }])
    expect([...document.querySelectorAll('tbody th')].map((th) => th.textContent))
      .toEqual(['Depuis −1 mois', 'Depuis −2 mois', 'Depuis −3 mois'])
  })

  it('dégradation : moins de Buy, plus de Sell', () => {
    show([{ ...vote, since: '-3m', buy: -1, sell: 3 }])
    const [buy, , sell] = cells('-3m')
    expect(buy.querySelector('span')).toHaveClass('tone-bad')
    expect(sell).toHaveTextContent('1 (+3)')
    expect(sell.querySelector('span')).toHaveClass('tone-bad')
  })

  it('votes indisponibles', () => {
    show([])
    expect(screen.getByText('Votes indisponibles')).toBeInTheDocument()
  })
})
