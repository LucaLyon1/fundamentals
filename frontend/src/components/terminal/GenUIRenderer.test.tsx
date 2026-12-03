/** Rendu des cartes GenUI « Option A » (spec ai-terminal) : badge Faits / Opinion, formats et provenance. */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import {
  dropScreenCard, fundamentalsCard, kpiCard, macroCard, mentorCard, technicalOpinionCard, thesisCard,
} from '../../terminal-test-utils'
import type { MarketBreadthCard, TechnicalRow, TechnicalSnapshotCard } from '../../terminalTypes'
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

  it('ancienne carte du Trader Mentor (vue sauvegardée) : badge « Opinion IA · Trader Mentor », distinct des faits', () => {
    render(<GenUIRenderer card={mentorCard()} />)
    expect(within(card()).getByText('Opinion IA · Trader Mentor')).toBeInTheDocument()
    expect(within(card()).queryByText('Faits vérifiés')).not.toBeInTheDocument()
    expect(card()).toHaveClass('is-opinion')
    expect(screen.getByText('Critères d’invalidation')).toBeInTheDocument()
    expect(screen.getByText('Clôture sous la moyenne 200 jours')).toBeInTheDocument()
    expect(screen.getByText(/^Source :/)).toHaveTextContent('IA · Trader Mentor')
  })

  it('synthèse du Financial Analyst : position haussière fléchée, arguments et risques', () => {
    render(<GenUIRenderer card={thesisCard()} />)
    expect(within(card()).getByText('Opinion IA · Financial Analyst')).toBeInTheDocument()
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

  it('screening des baisses : la capitalisation de chaque valeur recommandée, après le secteur', () => {
    const card = dropScreenCard()
    render(<GenUIRenderer card={dropScreenCard({ columns: ['sector', 'marketCapEur', 'perf'],
      rows: card.rows.map((r) => ({ ...r, marketCapEur: 245.3e9 })) })} />)
    expect(screen.getAllByRole('columnheader').map((h) => h.textContent).slice(1, 3)).toEqual(['Secteur', 'Cap.'])
    for (const row of screen.getAllByRole('rowheader')) expect(row.closest('tr')).toHaveTextContent(/245\s?Md€/)
  })

  it('screening des baisses : « 5 retenues sur 82 candidates » quand la carte porte le nombre retenu', () => {
    render(<GenUIRenderer card={dropScreenCard({ selectedCount: 2 })} />)
    expect(screen.getByText('2 retenues sur 82 candidates')).toBeInTheDocument()
    expect(screen.getAllByRole('rowheader')).toHaveLength(2)
  })

  it('synthèse du Technical Analyst : badge expérimental et rubriques Tendance, Niveaux clés, Invalidation', () => {
    render(<GenUIRenderer card={technicalOpinionCard()} />)
    expect(within(card()).getByText('Opinion IA · Technical Analyst · Expérimental')).toBeInTheDocument()
    const titles = screen.getAllByRole('heading', { level: 4 }).map((h) => h.textContent)
    expect(titles).toEqual(['Tendance', 'Niveaux clés', 'Invalidation', 'Arguments', 'Risques'])
    expect(screen.getByText('NVDA : clôture sous 112,00 USD')).toBeInTheDocument()
    expect(screen.getByText(/^Source :/)).toHaveTextContent('IA · Technical Analyst')
  })

  it('ancienne synthèse de l’Economist (vue sauvegardée) : sans rubriques, badge d’origine', () => {
    render(<GenUIRenderer card={thesisCard({ agent: 'economist', sections: undefined })} />)
    expect(within(card()).getByText('Opinion IA · Economist')).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 4 }).map((h) => h.textContent)).toEqual(['Arguments', 'Risques'])
  })

  it('largeur de marché : marchés puis secteurs, performances connotées, « — » pour une valeur absente', () => {
    const breadth: MarketBreadthCard = {
      type: 'MarketBreadthCard', id: 'market-breadth', title: 'Largeur de marché', priority: 0.7, density: 'standard',
      pinned: false, epistemicKind: 'facts', subjects: ['macro'],
      provenance: { sources: ['yahoo:cotation'], asOf: '2026-12-02T09:31:00Z', stale: false },
      markets: [{ group: 'market', key: 'us', label: 'États-Unis', count: 167, perf1m: 2.4, perf3m: -1.5, aboveMa200: 61,
        forwardPe: 21.3, vol30: 24.1 }],
      sectors: [{ group: 'sector', key: 'Energy', label: 'Energy', count: 20, perf1m: null, perf3m: 3, aboveMa200: null,
        forwardPe: null, vol30: null }],
    }
    render(<GenUIRenderer card={breadth} />)
    expect(within(card()).getByText('Faits vérifiés')).toBeInTheDocument()
    const groups = screen.getAllByRole('columnheader').filter((h) => h.getAttribute('scope') === 'colgroup')
    expect(groups.map((g) => g.textContent)).toEqual(['Marchés', 'Secteurs'])
    const us = screen.getByRole('rowheader', { name: 'États-Unis' }).closest('tr')!
    expect(us).toHaveTextContent('▲ +2,4 %')
    expect(us).toHaveTextContent('61 %')
    expect(screen.getByRole('rowheader', { name: 'Energy' }).closest('tr')!).toHaveTextContent('—')
  })

  it('indicateurs techniques : une ligne par valeur, tendance en pastille, RSI connoté au-delà de 70', () => {
    const row: TechnicalRow = {
      ticker: 'NVDA', currency: 'USD', sessions: 500, lastClose: 131.2, sma20: 128, sma50: 125, sma200: 110,
      vsSma20: 2.5, vsSma50: 5, vsSma200: 19.3, cross50200: 'golden', cross50200Date: '2026-05-04', rsi14: 74.6,
      macd: 2.1, macdSignal: 1.6, macdHist: 0.5, macdCross: 'bullish', macdCrossDate: '2026-11-20', trend: 'up',
      supports: [120.5, 112], resistances: [], range52w: 92, windowHigh: 135, windowHighDate: '2026-11-25',
      fromWindowHigh: -2.8,
    }
    const tech: TechnicalSnapshotCard = {
      type: 'TechnicalSnapshotCard', id: 'technicals-nvda-amd', title: 'Indicateurs techniques', priority: 0.7,
      density: 'standard', pinned: false, epistemicKind: 'facts', subjects: ['NVDA', 'AMD'], period: '1y',
      provenance: { sources: ['yahoo:history'], asOf: '2026-12-02T09:31:00Z', stale: false },
      rows: [row, { ...row, ticker: 'AMD', trend: 'down', rsi14: 28, supports: [], macdHist: null }],
    }
    render(<GenUIRenderer card={tech} />)
    const rows = screen.getAllByRole('rowheader')
    expect(rows.map((r) => r.querySelector('.term-company')!.textContent)).toEqual(['NVDA', 'AMD'])
    const nvda = rows[0].closest('tr')!
    expect(within(nvda).getByText('▲ Haussière')).toHaveClass('sentiment-pill', 'bullish')
    expect(within(nvda).getByText('75')).toHaveClass('tone-bad')
    expect(nvda).toHaveTextContent('120,50 · 112,00 USD')
    expect(nvda).toHaveTextContent('Au-dessus du signal depuis le 20 nov 26')
    const amd = rows[1].closest('tr')!
    expect(within(amd).getByText('▼ Baissière')).toHaveClass('bearish')
    expect(within(amd).getByText('28')).toHaveClass('tone-good')
    // Panier d'un screening : 1 an de clôtures.
    expect(screen.getByText(/^Clôtures quotidiennes sur 1 an/)).toBeInTheDocument()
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
