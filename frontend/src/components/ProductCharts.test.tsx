/** Graphiques du Monte Carlo (spec product-monte-carlo) : barres, repères et trajectoires. */
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { monteCarloResult } from '../test-utils'
import { ConvergenceChart, LifeChart, PathsChart, RepaymentHistogram } from './ProductCharts'

const figures = monteCarloResult(['A', 'B', 'C']).figures!

describe('graphiques du Monte Carlo', () => {
  it('convergence : un point par bloc', () => {
    // Scénario « Quatre blocs ».
    const { container } = render(<ConvergenceChart points={figures.convergence} />)
    expect(container.querySelectorAll('.convergence-point')).toHaveLength(4)
  })

  it('histogramme : une barre par classe, la perte en Baisse ; nominal, P10, P50 et P90 en repères', () => {
    // Scénario « Repères de l'histogramme ».
    const { container } = render(<RepaymentHistogram bins={figures.histogram} p10={62} p50={104} p90={108} />)
    expect(container.querySelectorAll('.hist-bar')).toHaveLength(4)
    expect(container.querySelectorAll('.hist-bar.is-loss')).toHaveLength(2)
    expect([...container.querySelectorAll('[data-marker]')].map((m) => m.getAttribute('data-marker')).sort())
      .toEqual(['Nominal', 'P10', 'P50', 'P90'])
  })

  it('durée de vie : une barre par observation et la durée espérée en repère', () => {
    // Scénario « Somme des barres ».
    const { container } = render(<LifeChart bars={figures.life} expectedLifeYears={1.42} maturityMonths={36} />)
    expect(container.querySelectorAll('.life-bar')).toHaveLength(12)
    expect(container.querySelectorAll('.life-bar.is-maturity')).toHaveLength(1)
    expect(container.querySelector('[data-marker="Durée espérée"]')).not.toBeNull()
  })

  it('trajectoires : chacune arrêtée à sa fin de vie ; barrières de rappel, de coupon et de protection', () => {
    // Scénario « Trajectoire rappelée » : rappelée à la quatrième observation, sa ligne s'arrête là.
    const months = Array.from({ length: 12 }, (_, i) => 3 * (i + 1))
    const { container } = render(
      <PathsChart sample={figures.sample} months={months} callBarriers={[...Array(11).fill(100), null]} couponBarrier={70}
        protection={60} />)
    const lines = [...container.querySelectorAll('.path-line')].map((p) => p.getAttribute('d')!.match(/[ML]/g)!.length)
    expect(lines).toEqual([3, 5, 13]) // départ à 100, puis une marque par observation vécue
    // Couleur selon l'issue : les deux premières rappelées, la troisième va à l'échéance.
    const outcomes = [...container.querySelectorAll('.path-line')].map((p) => p.getAttribute('class'))
    expect(outcomes.slice(0, 2)).toEqual(['path-line is-recalled', 'path-line is-recalled'])
    expect(outcomes[2]).toMatch(/^path-line is-(protected|loss)$/)
    expect(container.querySelector('.barrier-call')).not.toBeNull()
    expect(container.querySelector('.barrier-coupon')).not.toBeNull()
    expect(container.querySelector('.barrier-protection')).not.toBeNull()
  })
})
