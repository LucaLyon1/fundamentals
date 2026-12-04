import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Sparkline } from './Sparkline'

const points = (values: number[]) => values.map((value, i) => ({ date: `2026-01-${String(i + 1).padStart(2, '0')}`, value }))

describe('Sparkline', () => {
  it('trace N points et un point final', () => {
    render(<Sparkline points={points([1, 3, 2, 5])} label="Tendance sur 1 an : de 1 à 5" />)
    const svg = screen.getByRole('img', { name: 'Tendance sur 1 an : de 1 à 5' })
    expect(svg.querySelector('path')!.getAttribute('d')!.match(/[ML]/g)).toHaveLength(4)
    expect(svg).toHaveAttribute('width', '96')
    expect(svg).toHaveAttribute('height', '24')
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

  it('taille paramétrable', () => {
    render(<Sparkline points={points([1, 2])} label="x" width={200} height={40} />)
    const svg = screen.getByRole('img')
    expect(svg).toHaveAttribute('width', '200')
    expect(svg).toHaveAttribute('viewBox', '0 0 200 40')
  })

  it('mode fluide : largeur du conteneur, point final qui reste un disque', () => {
    render(<Sparkline points={points([1, 3, 2, 5])} label="fluide" height={32} fluid />)
    const svg = screen.getByRole('img')
    expect(svg).toHaveAttribute('width', '100%')
    expect(svg).toHaveAttribute('preserveAspectRatio', 'none')
    // Pas de cercle, qui deviendrait une ellipse : un segment de longueur nulle à bout rond.
    expect(svg.querySelector('circle')).toBeNull()
    expect(svg.querySelector('.sparkline-end')!.getAttribute('d')).toMatch(/h0$/)
  })

  it('repère de médiane en tirets, compris dans l’échelle', () => {
    render(<Sparkline points={points([10, 12])} label="cape" reference={4} />)
    const ref = screen.getByRole('img').querySelector('line.sparkline-ref')!
    // La médiane, sous toutes les valeurs, est en bas du cadre.
    expect(Number(ref.getAttribute('y1'))).toBeCloseTo(21)
  })
})
