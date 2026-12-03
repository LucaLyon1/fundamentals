/** Ordre du canvas (spec ai-terminal, « Tableau des valeurs en tête du canvas »). */
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { dropScreenCard, fundamentalsCard, kpiCard, thesisCard, visualCard } from '../../terminal-test-utils'
import { TerminalCanvas } from './TerminalCanvas'

const noop = () => {}

describe('canvas du Terminal', () => {
  it('les tableaux de valeurs passent au-dessus des opinions et des faits, le screening en premier', () => {
    const cards = [thesisCard(), kpiCard(), fundamentalsCard(), dropScreenCard()]
    render(<TerminalCanvas cards={cards} currentIds={cards.map((c) => c.id)} pruning={[]} skeletons={0}
      onTogglePin={noop} onRemove={noop} />)
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent))
      .toEqual(['Valeurs 2', 'Synthèse IA 1', 'Données vérifiées 1'])
    const titles = screen.getAllByRole('article').map((a) => a.querySelector('h3')?.textContent)
    expect(titles.slice(0, 2)).toEqual([dropScreenCard().title, fundamentalsCard().title])
  })

  it('un visuel en construction occupe la tête de « Données vérifiées », avant les faits du tour', () => {
    const cards = [thesisCard(), kpiCard()]
    render(<TerminalCanvas cards={cards} currentIds={cards.map((c) => c.id)} pruning={[]} skeletons={0}
      building={[{ buildId: 'visual-ms-new', agent: 'market_strategist', label: 'Market Strategist' }]}
      onTogglePin={noop} onRemove={noop} />)
    const facts = screen.getByRole('region', { name: /Données vérifiées/ })
    const loading = screen.getByRole('status', { name: 'Construction du visuel du Market Strategist' })
    expect(facts.querySelector('.term-grid')!.firstElementChild).toBe(loading)
    expect(loading).toHaveTextContent('Construction du visuel…')
    expect(loading).toHaveTextContent('Visuel du Market Strategist')
  })

  it('les visuels de faits vont dans « Données vérifiées », le DCF dans « Synthèse IA »', () => {
    const cards = [visualCard(), visualCard({ id: 'visual-dcf', title: 'Pont de valorisation DCF · SAP', epistemicKind: 'opinion', agent: 'financial_analyst' })]
    render(<TerminalCanvas cards={cards} currentIds={cards.map((c) => c.id)} pruning={[]} skeletons={0}
      onTogglePin={noop} onRemove={noop} />)
    expect(screen.getByRole('region', { name: /Synthèse IA/ })).toHaveTextContent('Opinion IA · Financial Analyst')
    expect(screen.getByRole('region', { name: /Données vérifiées/ })).toHaveTextContent('Faits vérifiés · Visuel du Market Strategist')
  })
})
