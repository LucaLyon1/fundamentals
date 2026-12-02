import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { PricePoint } from '../api'
import { monthTicks, niceTicks, paddedDomain } from '../chart'
import { PriceChart } from './PriceChart'

const HISTORY: PricePoint[] = [
  { date: '2026-09-30', close: 200 },
  { date: '2026-10-01', close: 210 },
  { date: '2026-10-14', close: 205 },
  { date: '2026-11-02', close: 215 },
  { date: '2026-11-25', close: 224.8 },
]

describe('graduations', () => {
  it('scénario « Graduations » : 243 à 361 donne 250, 275, 300, 325, 350', () => {
    expect(niceTicks(243, 361)).toEqual([250, 275, 300, 325, 350])
  })

  it.each([[0.42, 0.97], [1245.4, 1390.2], [2700, 3384], [98, 102]])('plage %s – %s', (min, max) => {
    const ticks = niceTicks(min, max)
    expect(ticks.length).toBeGreaterThanOrEqual(4)
    expect(ticks.length).toBeLessThanOrEqual(6)
    const [lo, hi] = paddedDomain(min, max)
    expect(ticks.every((t) => t >= lo && t <= hi)).toBe(true) // dans la plage tracée
  })

  it('mois : première séance de chaque mois, sauf le premier', () => {
    expect(monthTicks(HISTORY.map((p) => p.date))).toEqual([{ index: 1, label: 'oct.' }, { index: 3, label: 'nov.' }])
  })
})

describe('graphique de cours', () => {
  it('valeur en hausse sur 6 mois : ligne verte, « +12,4 % sur 6 mois »', () => {
    render(<PriceChart history={HISTORY} currency="USD" />)
    expect(screen.getByRole('heading')).toHaveTextContent(/\+12,4\s%\ssur 6 mois/)
    const svg = screen.getByRole('img')
    expect(svg).toHaveClass('up')
    expect(svg).toHaveAttribute('aria-label', expect.stringContaining('de 200,00 à 224,80 USD'))
    expect(svg.querySelector('.end-label')).toHaveTextContent('224,80')
  })

  it('valeur en baisse : ligne rouge', () => {
    render(<PriceChart history={[...HISTORY].reverse().map((p, i) => ({ ...p, date: HISTORY[i].date }))} currency="USD" />)
    expect(screen.getByRole('img')).toHaveClass('down')
  })

  it('historique indisponible', () => {
    render(<PriceChart history={[]} currency="USD" />)
    expect(screen.getByText('Historique indisponible jusqu’au prochain rafraîchissement du marché')).toBeInTheDocument()
    expect(screen.queryByRole('img')).toBeNull()
  })

  it('survol : réticule sur la séance la plus proche, infobulle date et clôture', () => {
    render(<PriceChart history={HISTORY} currency="USD" />)
    const svg = screen.getByRole('img')
    svg.getBoundingClientRect = () => ({ left: 0, top: 0, width: 800, height: 280 } as DOMRect)
    // Zone de tracé : x de 56 à 800 − 84 = 716 ; la séance n° 2 (14/10) est au milieu, x = 386.
    fireEvent.pointerMove(svg, { clientX: 390 })
    expect(svg.querySelector('.crosshair')).not.toBeNull()
    expect(screen.getByRole('status')).toHaveTextContent('14 oct 26')
    expect(screen.getByRole('status')).toHaveTextContent('205,00 USD')
    fireEvent.pointerLeave(svg)
    expect(svg.querySelector('.crosshair')).toBeNull()
  })

  it('clavier : le focus montre la dernière séance, la flèche gauche passe à la précédente', () => {
    render(<PriceChart history={HISTORY} currency="USD" />)
    const svg = screen.getByRole('img')
    expect(svg).toHaveAttribute('tabindex', '0')
    fireEvent.focus(svg)
    expect(screen.getByRole('status')).toHaveTextContent('25 nov 26')
    fireEvent.keyDown(svg, { key: 'ArrowLeft' })
    expect(screen.getByRole('status')).toHaveTextContent('02 nov 26')
    fireEvent.keyDown(svg, { key: 'Escape' })
    expect(screen.queryByRole('status')).toBeNull()
  })

  it('vue en tableau des clôtures', () => {
    render(<PriceChart history={HISTORY} currency="USD" />)
    expect(screen.getByText('Voir les données')).toBeInTheDocument()
    const rows = document.querySelectorAll('.chart-data tbody tr')
    expect(rows).toHaveLength(5)
    expect(rows[0]).toHaveTextContent('25 nov 26224,80')
  })
})
