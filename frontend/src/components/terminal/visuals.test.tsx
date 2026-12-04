/** Rendu des visuels des spécialistes (spec agent-visuals, « Rendu des visuels »). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { resolvedVisual, visualCard, visualSpec } from '../../terminal-test-utils'
import { mockApi } from '../../test-utils'
import type { ResolvedVisual } from '../../terminalTypes'
import { GenUIRenderer } from './GenUIRenderer'

afterEach(() => vi.unstubAllGlobals())

const renderVisual = (visual: Partial<ResolvedVisual>, title = 'Visuel') =>
  render(<GenUIRenderer card={visualCard({ title, visual: resolvedVisual(visual) })} />)

/** Cas de référence du DCF (spec valuation-models) : 100 + 255 = 355, − 50 + 15 = 320. */
const BRIDGE: Partial<ResolvedVisual> = {
  spec: visualSpec({ kind: 'waterfall', title: 'Pont de valorisation DCF', dataset: 'dcf', view: 'bridge', x: null, y: null, quadrants: null }),
  points: [], quadrantX: null, quadrantY: null, columns: [], currency: 'EUR',
  steps: [
    { label: 'Free cash flows actualisés', value: 100, total: false },
    { label: 'Valeur terminale actualisée', value: 255, total: false },
    { label: "Valeur d'entreprise", value: 355, total: true },
    { label: 'Dette', value: -50, total: false },
    { label: 'Trésorerie', value: 15, total: false },
    { label: 'Fonds propres', value: 320, total: true },
  ],
  kpis: [{ label: 'Valeur par action', value: 32, unit: 'EUR' }, { label: 'Potentiel', value: 28, unit: '%' }],
  notes: ['WACC : Bêta proche de 1'],
}

describe('visuels des spécialistes', () => {
  it('nuage : libellé accessible, quatre quadrants et un point par valeur', () => {
    renderVisual({}, 'Croissance et valorisation')
    const chart = screen.getByRole('img', { name: /^Nuage de points « Croissance et valorisation » : 5 valeurs/ })
    for (const label of ['Cher et lent', 'Cher et rapide', 'Bon marché et lent', 'Bon marché et rapide']) {
      expect(within(chart).getByText(label)).toBeInTheDocument()
    }
    expect(chart.querySelectorAll('circle.dot')).toHaveLength(5)
  })

  it('« Voir les données » déplie un tableau d’une ligne par valeur avec ses deux coordonnées', async () => {
    renderVisual({})
    expect(screen.queryByRole('table')).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Voir les données' }))
    const rows = within(screen.getByRole('table')).getAllByRole('row')
    expect(rows).toHaveLength(6)
    expect(rows[0]).toHaveTextContent('ValeurCroissance CAP/E prévisionnel')
    expect(rows[1]).toHaveTextContent('AAPL6,1 %29,4')
    expect(screen.getByRole('button', { name: 'Masquer les données' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('troncature et valeurs omises sont dites en micro', () => {
    renderVisual({ total: 60, omitted: ['NVDA : P/E prévisionnel inconnu'] })
    expect(screen.getByText('5 valeurs sur 60')).toBeInTheDocument()
    expect(screen.getByText('Non représentées : NVDA : P/E prévisionnel inconnu')).toBeInTheDocument()
  })

  it('cascade : six étapes du cas de référence, totaux pleins, indicateurs et justifications', () => {
    render(<GenUIRenderer card={visualCard({ title: 'Pont de valorisation DCF · SAP', epistemicKind: 'opinion',
      agent: 'financial_analyst', templateId: 'fa-dcf-bridge', visual: resolvedVisual(BRIDGE) })} />)
    expect(screen.getByText('Opinion IA · Financial Analyst')).toBeInTheDocument()
    const chart = screen.getByRole('img', { name: /^Cascade/ })
    const bars = chart.querySelectorAll('rect.bar')
    expect(bars).toHaveLength(6)
    expect([...bars].map((b) => b.getAttribute('class'))).toEqual(
      ['bar up', 'bar up', 'bar total', 'bar down', 'bar up', 'bar total'])
    expect([...chart.querySelectorAll('text.value')].map((t) => t.textContent)).toEqual(
      ['100,00', '255,00', '355,00', '−50,00', '15,00', '320,00'])
    expect(screen.getByText('Valeur par action').nextElementSibling).toHaveTextContent('32,00 EUR')
    expect(screen.getByText('Potentiel').nextElementSibling).toHaveTextContent('+28,0 %')
    expect(screen.getByText('WACC : Bêta proche de 1')).toBeInTheDocument()
  })

  it('carte de chaleur : une cellule `null` en « — », la case centrale soulignée, connotation face à la clôture', () => {
    const values = [
      [null, 40, 42, 45, 48], [30, 33, 35, 37, 40], [27, 29, 32, 33, 35], [24, 25, 27, 28, 30], [21, 22, 23, 24, 26],
    ]
    renderVisual({
      spec: visualSpec({ kind: 'heatmap', title: 'Sensibilité du DCF', dataset: 'dcf', view: 'sensitivity', x: null, y: null,
        quadrants: null, sense: 'higher_is_better' }),
      points: [], quadrantX: null, quadrantY: null, columns: [], currency: 'EUR',
      matrix: { rowLabel: 'WACC (%)', columnLabel: 'Croissance terminale (%)', rows: [7, 8, 9, 10, 11],
        columns: [2, 2.25, 2.5, 2.75, 3], values, reference: 25 },
    })
    const chart = screen.getByRole('img', { name: /^Carte de chaleur/ })
    expect(chart.querySelectorAll('rect.cell')).toHaveLength(25)
    expect(chart.querySelector('rect.cell.empty')).not.toBeNull()
    expect(chart.querySelectorAll('text.cell-value')[0]).toHaveTextContent('—')
    expect(chart.querySelector('rect.center')).toHaveClass('up')
    expect(screen.getByText(/Dernière clôture/)).toHaveTextContent('25,00 EUR')
  })

  it('corrélations d’un panier : libellés texte, teinte selon le signe, « — » pour une paire inconnue, méthode en micro', () => {
    renderVisual({
      spec: visualSpec({ kind: 'heatmap', title: 'Corrélations du panier', dataset: 'correlation', x: null, y: null,
        quadrants: null }),
      points: [], quadrantX: null, quadrantY: null, columns: [],
      matrix: { rowLabel: 'Valeur', columnLabel: 'Valeur', rows: [], columns: [], rowLabels: ['ASML.AS', 'SAP.DE', '7203.T'],
        columnLabels: ['ASML.AS', 'SAP.DE', '7203.T'], values: [[1, 0.62, null], [0.62, 1, -0.25], [null, -0.25, 1]],
        reference: null, scale: 'diverging', caption: 'Rendements hebdomadaires · 2 ans' },
    }, 'Corrélations du panier')
    const chart = screen.getByRole('img', { name: 'Carte de chaleur « Corrélations du panier » : corrélations deux à deux de ASML.AS, SAP.DE, 7203.T' })
    const cells = chart.querySelectorAll<SVGRectElement>('rect.cell')
    expect(cells).toHaveLength(9)
    expect(chart.querySelectorAll('rect.diagonal')).toHaveLength(3)
    expect(within(chart).getAllByText('SAP.DE')).toHaveLength(2)
    expect(cells[1].style.fill).toContain('--series-1')
    expect(cells[1].style.fill).toContain('17%')
    expect(cells[5].style.fill).toContain('--series-2')
    expect(cells[2]).toHaveClass('empty')
    expect(chart.querySelectorAll('text.cell-value')[2]).toHaveTextContent('—')
    expect(chart.querySelectorAll('text.cell-value')[1]).toHaveTextContent('0,62')
    expect(screen.getByText('Rendements hebdomadaires · 2 ans')).toHaveClass('micro')
  })

  it('ligne : une courbe par série, légende à partir de deux séries, repères RSI', () => {
    const dates = Array.from({ length: 30 }, (_, i) => `2026-11-${String(i + 1).padStart(2, '0')}`)
    renderVisual({
      spec: visualSpec({ kind: 'line', title: 'RSI 14', dataset: 'rsi', x: null, y: null, quadrants: null,
        series: [{ field: 'rsi14', label: null }] }),
      points: [], quadrantX: null, quadrantY: null, columns: ['NVDA · RSI 14', 'AMD · RSI 14'],
      series: [
        { label: 'NVDA · RSI 14', points: dates.map((d, i) => [d, i < 14 ? null : 40 + i]) },
        { label: 'AMD · RSI 14', points: dates.map((d, i) => [d, i < 14 ? null : 60 - i]) },
      ],
      references: [{ axis: 'y', value: 70, to: 100, label: 'Suracheté' }, { axis: 'y', value: 0, to: 30, label: 'Survendu' }],
    }, 'RSI 14')
    const chart = screen.getByRole('img', { name: 'Courbe « RSI 14 » : NVDA · RSI 14, AMD · RSI 14' })
    expect(chart.querySelectorAll('path.line')).toHaveLength(2)
    expect(chart.querySelectorAll('rect.ref-zone')).toHaveLength(2)
    expect(within(chart).getByText('Suracheté')).toBeInTheDocument()
    expect(screen.getByText('NVDA · RSI 14', { selector: '.term-legend-item span' })).toBeInTheDocument()
  })

  it('barres : une série connotée par son sens, plusieurs en couleurs d’identité avec légende', () => {
    const spec = visualSpec({ kind: 'bar', title: 'Écarts aux moyennes', dataset: 'technicals', x: null, y: null,
      quadrants: null, sense: 'higher_is_better', series: [{ field: 'vsSma50', label: null }] })
    const { unmount } = renderVisual({ spec, points: [], quadrantX: null, quadrantY: null, columns: ['vs MM50'],
      rows: [{ label: 'NVDA', values: [4.2] }, { label: 'AMD', values: [-3.1] }] }, 'Écarts aux moyennes')
    const chart = screen.getByRole('img', { name: /^Barres « Écarts aux moyennes » : vs MM50 pour 2 lignes/ })
    expect([...chart.querySelectorAll('rect.bar')].map((b) => b.getAttribute('class'))).toEqual(['bar up', 'bar down'])
    unmount()
    renderVisual({ spec: { ...spec, series: [{ field: 'vsSma20', label: null }, { field: 'vsSma50', label: null }] },
      points: [], quadrantX: null, quadrantY: null, columns: ['vs MM20', 'vs MM50'],
      rows: [{ label: 'NVDA', values: [2.0, 4.2] }] })
    expect([...screen.getByRole('img').querySelectorAll('rect.bar')].map((b) => b.getAttribute('class')))
      .toEqual(['bar series-1', 'bar series-2'])
    expect(screen.getByText('vs MM20', { selector: '.term-legend-item span' })).toBeInTheDocument()
  })

  it('tableau : rendu directement, valeurs formatées par champ et absentes en « — »', () => {
    renderVisual({
      spec: visualSpec({ kind: 'table', title: 'Valorisation', dataset: 'stocks', x: null, y: null, quadrants: null,
        series: [{ field: 'name', label: null }, { field: 'pe', label: 'PER' }] }),
      points: [], quadrantX: null, quadrantY: null, columns: ['Nom', 'PER'],
      rows: [{ label: 'AAPL', values: ['Apple', 29.44] }, { label: 'MSFT', values: ['Microsoft', null] }],
    }, 'Valorisation')
    const table = screen.getByRole('table', { name: /^Tableau « Valorisation »/ })
    expect(within(table).getAllByRole('row')[1]).toHaveTextContent('AAPLApple29,4')
    expect(within(table).getAllByRole('row')[2]).toHaveTextContent('MSFTMicrosoft—')
    expect(screen.queryByRole('button', { name: 'Voir les données' })).toBeNull()
  })

  it('modèle créé à la volée : « Garder dans la bibliothèque » appelle l’API, puis « Dans la bibliothèque »', async () => {
    const fetchMock = mockApi({ '/api/terminal/visuals/templates/draft-1a2b/keep': { id: 'draft-1a2b', status: 'kept' } })
    render(<GenUIRenderer card={visualCard({ templateId: 'draft-1a2b', templateStatus: 'draft' })} />)
    expect(screen.getByText('Nouveau modèle')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Garder dans la bibliothèque' }))
    expect(await screen.findByRole('button', { name: 'Dans la bibliothèque' })).toBeDisabled()
    expect(fetchMock).toHaveBeenCalledWith('/api/terminal/visuals/templates/draft-1a2b/keep', expect.objectContaining({ method: 'POST' }))
  })

  it('modèle intégré : ni pastille ni bouton', () => {
    renderVisual({})
    expect(screen.queryByText('Nouveau modèle')).toBeNull()
    expect(screen.queryByRole('button', { name: /bibliothèque/ })).toBeNull()
  })
})
