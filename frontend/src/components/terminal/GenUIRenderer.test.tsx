/** Rendu des cartes GenUI « Option A » (spec ai-terminal) : badge Faits / Opinion, formats et provenance. */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { dropScreenCard, fundamentalsCard, kpiCard, macroCard, mentorCard, thesisCard } from '../../terminal-test-utils'
import { GenUIRenderer } from './GenUIRenderer'

const card = () => screen.getByRole('article')

describe('cartes GenUI', () => {
  it('carte de faits : badge « Faits vérifiés », P/E de l’outil formaté en fr-FR, provenance et date', () => {
    render(<GenUIRenderer card={kpiCard()} />)
    expect(within(card()).getByText('Faits vérifiés')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Microsoft Corporation (MSFT)' })).toBeInTheDocument()
    const pe = screen.getByText('P/E').nextElementSibling!
    expect(pe).toHaveTextContent('28,4')
    expect(pe).toHaveClass('num')
    expect(screen.getByText('P/E').closest('div')!.querySelector('.tone-very-bad, .tone-bad')).not.toBeNull()
    // Valeur absente : tiret en Texte 3 ; variation : vrai signe moins et flèche.
    expect(screen.getByText('PEG').nextElementSibling).toHaveTextContent('—')
    expect(screen.getByText('Jour').nextElementSibling).toHaveTextContent('▼ −1,2 %')
    expect(screen.getByText('Cours').nextElementSibling).toHaveTextContent('512,40 USD')
    expect(screen.getByText(/^Source :/)).toHaveTextContent(
      'Source : Yahoo Finance (fiche), Yahoo Finance (cotation) · au 02 dec 26 10:30')
  })

  it('provenance périmée signalée', () => {
    render(<GenUIRenderer card={kpiCard({ provenance: { sources: ['yahoo:fiche'], asOf: null, stale: true } })} />)
    expect(screen.getByText(/^Source :/)).toHaveTextContent('Source : Yahoo Finance (fiche) · périmé')
  })

  it('carte d’opinion : badge « Opinion IA · Trader Mentor », distinct des faits', () => {
    render(<GenUIRenderer card={mentorCard()} />)
    expect(within(card()).getByText('Opinion IA · Trader Mentor')).toBeInTheDocument()
    expect(within(card()).queryByText('Faits vérifiés')).not.toBeInTheDocument()
    expect(card()).toHaveClass('is-opinion')
    expect(screen.getByText('Critères d’invalidation')).toBeInTheDocument()
    expect(screen.getByText('Clôture sous la moyenne 200 jours')).toBeInTheDocument()
    expect(screen.getByText(/^Source :/)).toHaveTextContent('IA · Trader Mentor')
  })

  it('synthèse de l’Analyst : position haussière fléchée, arguments et risques', () => {
    render(<GenUIRenderer card={thesisCard()} />)
    expect(within(card()).getByText('Opinion IA · Analyst')).toBeInTheDocument()
    expect(screen.getByText('▲ Haussier')).toHaveClass('sentiment-pill', 'bullish')
    expect(screen.getByText('Restrictions export Chine')).toBeInTheDocument()
  })

  it('tableau de fondamentaux : colonnes réduites en densité compacte, connotation des valeurs', () => {
    const { rerender } = render(<GenUIRenderer card={fundamentalsCard()} />)
    const headers = () => screen.getAllByRole('columnheader').map((h) => h.textContent)
    expect(headers()).toContain('Marge nette')
    expect(screen.getByRole('rowheader')).toHaveTextContent('Apple Inc.AAPL')
    expect(screen.getByText('34,2')).toHaveClass('tone-bad')
    expect(screen.getByText('BUY', { exact: false })).toHaveClass('cons-pill', 'cons-buy')
    rerender(<GenUIRenderer card={fundamentalsCard({ density: 'compact' })} />)
    // Compact : les cinq premières colonnes de la carte.
    expect(headers()).toEqual(['Valeur', 'Cap.', 'PER', 'PER prév.', 'PEG', 'Cours / VC'])
  })

  it('screening des baisses : critères en clair, panier IA en tête, colonnes réduites en compact', () => {
    const { rerender } = render(<GenUIRenderer card={dropScreenCard()} />)
    expect(screen.getByText('Faits vérifiés')).toBeInTheDocument()
    expect(screen.getByText('82 valeurs sur 542 répondent aux critères · 2 affichées')).toBeInTheDocument()
    expect(screen.getByText('Marge opérationnelle positive')).toBeInTheDocument()
    const rows = screen.getAllByRole('rowheader')
    expect(rows[0]).toHaveTextContent('Advanced Micro DevicesAMDPanier IA')
    expect(rows[1]).not.toHaveTextContent('Panier IA')
    expect(within(rows[0].closest('tr')!).getByText('−31,4 %', { exact: false })).toBeInTheDocument()
    const headers = () => screen.getAllByRole('columnheader').map((h) => h.textContent)
    expect(headers()).toContain('Perf. 3 m')
    expect(headers()).toContain('Croiss. bénéf.')
    rerender(<GenUIRenderer card={dropScreenCard({ density: 'compact', period: '1m' })} />)
    expect(headers()).toContain('Perf. 1 m')
    expect(headers()).not.toContain('Croiss. bénéf.')
  })

  it('tableau : les colonnes de la carte, dans son ordre, rendues d’après le catalogue du Screener', () => {
    render(<GenUIRenderer card={fundamentalsCard({ columns: ['beta', 'pe', 'sector'], rows: [
      { ...fundamentalsCard().rows[0], beta: 1.92, sector: 'Technology' }] })} />)
    expect(screen.getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Valeur', 'Bêta', 'PER', 'Secteur'])
    expect(screen.getByText('1,92')).toHaveClass('tone-very-bad')
    expect(screen.getByText('Technology')).toBeInTheDocument()
  })

  it('contexte macro : taux en %, variations en pb, taux directeur depuis sa date de changement', () => {
    render(<GenUIRenderer card={macroCard()} />)
    const row = (name: string) => screen.getByRole('rowheader', { name }).closest('tr')!
    expect(row('Taux US 10 ans')).toHaveTextContent('4,12 %')
    expect(row('Taux US 10 ans')).toHaveTextContent('−18 pb')
    expect(row('Taux Fed')).toHaveTextContent('3,75 %')
    expect(row('Taux Fed')).toHaveTextContent('−25 pb')
    expect(row('Taux Fed')).toHaveTextContent('depuis le 29 oct 26')
  })

  it('densité : la carte occupe 4, 6 ou 12 colonnes', () => {
    const { rerender } = render(<GenUIRenderer card={kpiCard({ density: 'compact' })} />)
    expect(card()).toHaveClass('density-compact')
    rerender(<GenUIRenderer card={kpiCard({ density: 'expanded' })} />)
    expect(card()).toHaveClass('density-expanded')
  })

  it('épingler et retirer', async () => {
    const onTogglePin = vi.fn()
    const onRemove = vi.fn()
    render(<GenUIRenderer card={kpiCard()} onTogglePin={onTogglePin} onRemove={onRemove} />)
    const pin = screen.getByRole('button', { name: 'Épingler « Microsoft Corporation (MSFT) »' })
    expect(pin).toHaveAttribute('aria-pressed', 'false')
    await userEvent.click(pin)
    expect(onTogglePin).toHaveBeenCalledWith('kpi-msft')
    await userEvent.click(screen.getByRole('button', { name: 'Retirer « Microsoft Corporation (MSFT) »' }))
    expect(onRemove).toHaveBeenCalledWith('kpi-msft')
  })
})
