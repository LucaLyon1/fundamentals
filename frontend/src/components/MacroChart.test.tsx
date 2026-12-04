/** Graphique de l'onglet Macro : la courbe des taux (spec macro-dashboard, « Lecture de la courbe des taux »). */
import { act, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { formatPercent } from '../format'
import { MacroChart, type ChartSeries } from './MacroChart'

const pct = (v: number) => formatPercent(v, 2)!
const CATS = ['3 mois', '2 ans', '10 ans']
const CURVES: ChartSeries[] = [
  { label: 'Aujourd’hui', points: [{ x: '3 mois', value: 3.9 }, { x: '2 ans', value: 3.5 }, { x: '10 ans', value: 4.9 }], style: 'today' },
  { label: 'Il y a 1 an', points: [{ x: '3 mois', value: 4.3 }, { x: '10 ans', value: 4.0 }], style: 'year' },
  { label: 'Il y a 1 mois', points: [], style: 'month' },
]

function renderCurve(series = CURVES) {
  return render(<MacroChart label="Courbe des taux" categories={CATS} xHeader="Maturité" format={pct} series={series} />)
}

describe('MacroChart', () => {
  it('maturités dans l’ordre, points de la courbe du jour, légende et note des courbes absentes', () => {
    renderCurve()
    expect([...document.querySelectorAll('.axis-x')].map((t) => t.textContent)).toEqual(CATS)
    expect(document.querySelectorAll('.curve.s-today circle')).toHaveLength(3)
    const legend = document.querySelector<HTMLElement>('.macro-chart-legend')!
    expect(within(legend).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Aujourd’hui', 'Il y a 1 an'])
    expect(screen.getByText('Non représenté : Il y a 1 mois')).toBeInTheDocument()
  })

  it('maturité sans valeur : un trou, pas un raccourci', () => {
    renderCurve()
    // « Il y a 1 an » n'a pas les 2 ans : deux segments d'un point, donc deux « M » et aucun « L ».
    const d = document.querySelector('.curve.s-year path')!.getAttribute('d')!
    expect(d.match(/M/g)).toHaveLength(2)
    expect(d).not.toMatch(/L/)
  })

  it('clavier : flèches, Début et Échap ; l’infobulle nomme la maturité puis chaque courbe', async () => {
    renderCurve()
    act(() => screen.getByRole('img', { name: 'Courbe des taux' }).focus())
    expect(screen.getByRole('status')).toHaveTextContent(/^10 ans/)
    await userEvent.keyboard('{ArrowLeft}')
    expect([...screen.getByRole('status').children].map((c) => c.textContent))
      .toEqual(['2 ans', `Aujourd’hui ${pct(3.5)}`, 'Il y a 1 an —'])
    await userEvent.keyboard('{Home}')
    expect(screen.getByRole('status').firstChild).toHaveTextContent('3 mois')
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('status')).toBeNull()
  })

  it('survol à droite : le réticule se cale sur la dernière maturité', () => {
    renderCurve()
    fireEvent.pointerMove(screen.getByRole('img'), { clientX: 10_000 })
    expect(screen.getByRole('status').firstChild).toHaveTextContent('10 ans')
  })

  it('« Voir les données » : une ligne par maturité, une colonne par courbe', async () => {
    renderCurve()
    const toggle = screen.getByRole('button', { name: 'Voir les données' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(toggle)
    const table = screen.getByRole('table')
    expect(within(table).getAllByRole('columnheader').map((th) => th.textContent)).toEqual(['Maturité', 'Aujourd’hui', 'Il y a 1 an'])
    expect(within(table).getAllByRole('rowheader').map((th) => th.textContent)).toEqual(CATS)
    expect(screen.getByRole('button', { name: 'Masquer les données' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('aucune courbe : squelette pendant un rafraîchissement, note sinon', () => {
    const empty = CURVES.slice(2)
    const { rerender } = render(<MacroChart label="x" categories={CATS} xHeader="Maturité" format={pct} loading series={empty} />)
    expect(screen.getByLabelText('Chargement')).toBeInTheDocument()
    rerender(<MacroChart label="x" categories={CATS} xHeader="Maturité" format={pct} series={empty} />)
    expect(screen.getByText('Données indisponibles')).toBeInTheDocument()
  })
})
