/** Cartes de l'onglet Macro (spec macro-dashboard) : écart high yield, CAPE, tons et états. */
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Macro, MarketSeries, ValuationSeries } from '../api'
import fixture from '../__fixtures__/macro.json'
import { MarketTile, ValuationTile } from './MacroTiles'

const MACRO = fixture as Macro
const all = [...MACRO.valuation, ...MACRO.markets].flatMap((g) => g.series as { id: string }[])
const find = <S,>(id: string, patch: Partial<S> = {}) => ({ ...all.find((s) => s.id === id), ...patch }) as S
/** Espaces typographiques de format.ts : fine entre deux chiffres, insécable avant l'unité. */
const fr = (text: string) => text.replace(/(?<=\d) (?=\d)/g, ' ').replace(/ /g, ' ')

const tile = () => screen.getByRole('article')
const pair = (term: string) => within(tile()).getByText(term, { selector: 'dt' }).nextElementSibling as HTMLElement

describe('carte de marché', () => {
  it('écart high yield : niveau, variation du jour, courbe sur 1 an et variation sur 1 an, sans date, ton calme', () => {
    // Scénarios « Carte de l'écart high yield » et « Marché calme ».
    render(<MarketTile s={find<MarketSeries>('hy-spread', { last: 3.48, change1d: -3, change1y: 40 })} refreshing={false} />)
    expect(tile()).toHaveAccessibleName(find<MarketSeries>('hy-spread').label)
    expect(tile().querySelector('.tile-value')).toHaveTextContent(fr('348 pb'))
    expect(tile().querySelector('.tile-side')).toHaveTextContent(fr('−3 pb'))
    expect(within(tile()).getByRole('img', { name: /^Tendance sur 1 an/ })).toBeInTheDocument()
    expect([...tile().querySelectorAll('dt')].map((dt) => dt.textContent)).toEqual(['1 an'])
    expect(pair('1 an')).toHaveTextContent(fr('+40 pb'))
    expect(tile().querySelector('.tile-date')).toBeNull()
    expect(tile()).toHaveAttribute('data-tone', 'good')
  })

  it('hausse de l’écart high yield : signée, sans couleur de hausse ni de baisse', () => {
    // Scénario « Hausse de l'écart high yield ».
    render(<MarketTile s={find<MarketSeries>('hy-spread', { change1d: 12 })} refreshing={false} />)
    expect(tile().querySelector('.tile-side')).toHaveTextContent(fr('+12 pb'))
    expect(tile().querySelector('.change')).toBeNull()
  })

  it('ton de stress : écart high yield très calme, calme, neutre, sous tension, en stress', () => {
    // Scénario « Seuils de l'écart high yield » : 240, 300, 400, 600 et 800 pb.
    const tone = (last: number) => {
      const { unmount } = render(<MarketTile s={find<MarketSeries>('hy-spread', { last })} refreshing={false} />)
      const t = tile().getAttribute('data-tone')
      unmount()
      return t
    }
    expect([2.4, 3, 4, 6, 8].map(tone)).toEqual(['very-good', 'good', 'neutral', 'bad', 'very-bad'])
  })
})

describe('carte de valorisation', () => {
  it('CAPE : une décimale, mois, centile depuis 1881, courbe avec la médiane, ton très défavorable, sans estimation', () => {
    // Scénario « Carte du CAPE ».
    render(<ValuationTile s={find<ValuationSeries>('cape', { last: 39.4, percentile: 97, median: 16.0 })} refreshing={false} />)
    expect(within(tile()).getByText('39,4')).toBeInTheDocument()
    expect(within(tile()).getByText('nov 26')).toBeInTheDocument()
    expect(within(tile()).getByText('97e centile depuis 1881')).toBeInTheDocument()
    expect(tile().querySelector<HTMLElement>('.tile-gauge-mark')!.style.left).toBe('97%')
    const curve = within(tile()).getByRole('img', { name: /^Historique depuis 1881/ })
    expect(curve.querySelector('.sparkline-ref')).not.toBeNull()  // médiane en repère
    expect(tile()).toHaveAttribute('data-tone', 'very-bad')
    expect(within(tile()).queryByText(/≈/)).toBeNull()
  })

  it('CAPE : position dans les quartiles sous le centile, seuils libellés et zones ombrées sur la courbe', () => {
    // Scénarios « Position dans les quartiles » et « Repères des seuils sur la courbe du CAPE ».
    render(<ValuationTile s={find<ValuationSeries>('cape', {
      last: 39.4, percentile: 97, decile1: 9.6, quartile1: 11.8, median: 16.0, quartile3: 20.4, decile9: 27.0,
    })} refreshing={false} />)
    const legend = within(tile()).getByText('97e centile depuis 1881')
    const position = within(tile()).getByText('4e quartile · décile supérieur')
    expect(legend.compareDocumentPosition(position) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    const labels = within(within(tile()).getByRole('list', { name: 'Seuils historiques' })).getAllByRole('listitem')
    expect(labels.map((l) => l.textContent)).toEqual(['D1 9,6', 'Q1 11,8', 'Médiane 16,0', 'Q3 20,4', 'D9 27,0'])
    const curve = within(tile()).getByRole('img', { name: /^Historique depuis 1881/ })
    expect(curve.querySelectorAll('.sparkline-level')).toHaveLength(4)
    expect(curve.querySelectorAll('.sparkline-ref')).toHaveLength(1)
    expect(curve.querySelectorAll('.sparkline-band')).toHaveLength(4)
    expect(curve.querySelectorAll('.sparkline-band.inner')).toHaveLength(2)  // Q1 à la médiane, la médiane à Q3
  })

  it('CAPE sans seuils : la médiane seule, sans libellés ni position', () => {
    render(<ValuationTile s={find<ValuationSeries>('cape', {
      decile1: null, quartile1: null, quartile3: null, decile9: null,
    })} refreshing={false} />)
    expect(within(tile()).queryByRole('list', { name: 'Seuils historiques' })).toBeNull()
    expect(tile().querySelector('.tile-position')).toBeNull()
    expect(tile().querySelectorAll('.sparkline-ref')).toHaveLength(1)
    expect(tile().querySelector('.sparkline-level')).toBeNull()
  })

  it('ton selon le centile : bon marché en vert, cher en rouge', () => {
    const tone = (percentile: number) => {
      const { unmount } = render(<ValuationTile s={find<ValuationSeries>('cape', { percentile })} refreshing={false} />)
      const t = tile().getAttribute('data-tone')
      unmount()
      return t
    }
    expect([5, 20, 50, 80, 97].map(tone)).toEqual(['very-good', 'good', 'neutral', 'bad', 'very-bad'])
  })
})

describe('états des cartes', () => {
  const hyEmpty = find<MarketSeries>('hy-spread', {
    dataStatus: 'unavailable', last: null, lastDate: null, change1d: null, change1w: null, change1m: null,
    changeYtd: null, change1y: null, history: [],
  })
  const capeEmpty = find<ValuationSeries>('cape', {
    dataStatus: 'unavailable', last: null, period: null, median: null, percentile: null, since: null, history: [],
  })

  it('pendant un rafraîchissement : valeurs, courbe et jauge en chargement, sans ton', () => {
    const { unmount } = render(<MarketTile s={hyEmpty} refreshing />)
    expect(within(tile()).getAllByLabelText('Chargement').length).toBeGreaterThanOrEqual(3)
    expect(tile().querySelector('svg')).toBeNull()
    expect(tile()).not.toHaveAttribute('data-tone')
    unmount()
    render(<ValuationTile s={capeEmpty} refreshing />)
    expect(tile().querySelector('.tile-gauge-skeleton')).not.toBeNull()
  })

  it('hors rafraîchissement : « — », sans courbe ni jauge', () => {
    const { unmount } = render(<MarketTile s={hyEmpty} refreshing={false} />)
    expect(within(tile()).queryByLabelText('Chargement')).toBeNull()
    expect(tile().querySelector('.tile-value')).toHaveTextContent('—')
    expect(tile().querySelector('.tile-side')).toHaveTextContent('—')
    expect(pair('1 an')).toHaveTextContent('—')
    expect(tile().querySelector('svg')).toBeNull()
    unmount()
    render(<ValuationTile s={capeEmpty} refreshing={false} />)
    expect(tile().querySelector('.tile-gauge, svg')).toBeNull()
  })

  it('périmée : valeurs, et date qui dit leur âge', () => {
    render(<MarketTile s={find<MarketSeries>('hy-spread', { dataStatus: 'stale', lastDate: '2026-11-30' })} refreshing />)
    expect(tile().querySelector('.tile-value')).not.toHaveTextContent('—')
    expect(within(tile()).getByText('au 30 nov 26')).toBeInTheDocument()
  })
})
