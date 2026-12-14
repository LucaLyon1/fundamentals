/** Carte PEG × volatilité du Screener (spec stock-screener). */
import { act, fireEvent, render, renderHook, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ScreenerPoint } from '../api'
import { mapCount, ScreenerMap } from './ScreenerMap'
import { useSelection } from './Selection'

const pt = (ticker: string, peg: number | null, vol252: number | null): ScreenerPoint => ({ ticker, name: `Société ${ticker}`, peg, vol252 })
const POINTS = [pt('SAP.DE', 1.5, 26), pt('A', 0.8, 20), pt('B', 2.2, 30), pt('C', 6.3, 40), pt('D', -1, 25), pt('E', null, 22), pt('F', 1, null)]

function renderMap(points = POINTS) {
  const sel = renderHook(() => useSelection())
  const view = render(<ScreenerMap points={points} selection={sel.result.current} />)
  const rerender = () => view.rerender(<ScreenerMap points={points} selection={sel.result.current} />)
  return { sel, rerender }
}
const point = (name: RegExp) => screen.getByRole('checkbox', { name })

describe('ScreenerMap', () => {
  it('décompte des valeurs écartées', () => {
    // Scénario « PEG négatifs » : 120 sur 150 ; sans écart, seulement le nombre.
    expect(mapCount(120, 150)).toBe('120 valeurs sur 150 · PEG négatif ou inconnu écarté')
    expect(mapCount(150, 150)).toBe('150 valeurs')
    renderMap()
    expect(screen.getByText('4 valeurs sur 7 · PEG négatif ou inconnu écarté')).toBeInTheDocument()
    expect(screen.getAllByRole('checkbox')).toHaveLength(4)
  })

  it('repères PEG 1 et médiane ; points dans l’ordre du PEG ; hors échelle au bord', () => {
    renderMap()
    expect(screen.getByText('PEG 1')).toBeInTheDocument()
    expect(screen.getByText('Médiane 28 %')).toBeInTheDocument() // médiane de 20, 26, 30, 40
    expect(screen.getAllByRole('checkbox').map((p) => p.getAttribute('aria-label')!.split(' (')[0]))
      .toEqual(['Société A', 'Société SAP.DE', 'Société B', 'Société C'])
    expect(point(/Société C/)).toHaveAttribute('aria-label', expect.stringContaining('PEG 6,30 hors échelle'))
    expect(point(/Société C/)).toHaveClass('off-scale')
    expect(screen.getByText('Cercle vide : PEG au-delà de 4, placé au bord droit.')).toBeInTheDocument()
  })

  it('survol et focus : infobulle ; clic et Entrée cochent', async () => {
    // Scénario « Sélection depuis la carte ».
    const { sel, rerender } = renderMap()
    fireEvent.pointerEnter(point(/SAP\.DE/))
    expect(screen.getByRole('status')).toHaveTextContent('Société SAP.DE')
    expect(screen.getByRole('status')).toHaveTextContent('PEG 1,50 · Vol. 1 an 26,0 %')
    fireEvent.click(point(/SAP\.DE/))
    rerender()
    expect(sel.result.current.picks.map((p) => p.ticker)).toEqual(['SAP.DE'])
    expect(point(/SAP\.DE/)).toHaveAttribute('aria-checked', 'true')
    expect(point(/SAP\.DE/)).toHaveClass('is-picked')

    act(() => point(/Société B/).focus())
    expect(screen.getByRole('status')).toHaveTextContent('Société B')
    await userEvent.keyboard('{Enter}')
    rerender()
    expect(sel.result.current.picks.map((p) => p.ticker)).toEqual(['SAP.DE', 'B'])
  })

  it('dix valeurs cochées : les autres points inactifs', () => {
    const points = Array.from({ length: 11 }, (_, i) => pt(`T${i}`, 1 + i / 10, 20 + i))
    const { sel, rerender } = renderMap(points)
    for (let i = 0; i < 10; i++) { fireEvent.click(point(new RegExp(`Société T${i} `))); rerender() }
    expect(point(/Société T10 /)).toHaveAttribute('aria-disabled', 'true')
    fireEvent.click(point(/Société T10 /))
    rerender()
    expect(sel.result.current.picks).toHaveLength(10)
  })
})
