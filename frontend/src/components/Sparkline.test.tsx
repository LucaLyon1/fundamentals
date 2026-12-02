import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Sparkline } from './Sparkline'

const points = (values: number[]) => values.map((value, i) => ({ date: `2026-01-${String(i + 1).padStart(2, '0')}`, value }))

describe('Sparkline', () => {
  it('trace N points et un point final', () => {
    render(<Sparkline points={points([1, 3, 2, 5])} label="Tendance sur 1 an : de 1 à 5" />)
    const svg = screen.getByRole('img', { name: 'Tendance sur 1 an : de 1 à 5' })
    expect(svg.querySelector('path')!.getAttribute('d')!.match(/[ML]/g)).toHaveLength(4)
    const dot = svg.querySelector('circle')!
    // Dernier point, la valeur la plus haute : à droite, en haut du cadre.
    expect(Number(dot.getAttribute('cx'))).toBeCloseTo(93)
    expect(Number(dot.getAttribute('cy'))).toBeCloseTo(3)
  })

  it('série plate : trait horizontal, sans division par zéro', () => {
    render(<Sparkline points={points([2, 2, 2])} label="plate" />)
    expect(screen.getByRole('img').querySelector('path')!.getAttribute('d')).not.toMatch(/NaN/)
  })

  it('moins de 2 points : rien n’est tracé', () => {
    const { container } = render(<Sparkline points={points([1])} label="x" />)
    expect(container).toBeEmptyDOMElement()
  })
})
