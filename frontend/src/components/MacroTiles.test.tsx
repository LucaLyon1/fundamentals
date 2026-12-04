/** Cartes de l'onglet Macro (spec macro-dashboard) : VIX, écart high yield, valorisation, tons et états. */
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
  it('VIX : niveau, variation du jour signée sans couleur, courbe sur 1 an et variation sur 1 an, sans date', () => {
    render(<MarketTile s={find<MarketSeries>('vix', { last: 18.46, change1d: 7, change1y: 14.8 })} refreshing={false} />)
    expect(tile()).toHaveAccessibleName('VIX')
    expect(tile().querySelector('.tile-value')).toHaveTextContent(fr('18,46'))
    expect(tile().querySelector('.tile-side')).toHaveTextContent(fr('+7,0 %'))
    expect(tile().querySelector('.change')).toBeNull()
    expect(within(tile()).getByRole('img', { name: /^Tendance sur 1 an/ })).toBeInTheDocument()
    expect([...tile().querySelectorAll('dt')].map((dt) => dt.textContent)).toEqual(['1 an'])
    expect(pair('1 an')).toHaveTextContent(fr('+14,8 %'))
    expect(tile().querySelector('.tile-date')).toBeNull()
  })

  it('écart high yield : « 348 pb » et « −3 pb », ton calme', () => {
    render(<MarketTile s={find<MarketSeries>('hy-spread', { last: 3.48, change1d: -3 })} refreshing={false} />)
    expect(tile().querySelector('.tile-value')).toHaveTextContent(fr('348 pb'))
    expect(tile().querySelector('.tile-side')).toHaveTextContent(fr('−3 pb'))
    expect(tile()).toHaveAttribute('data-tone', 'good')
  })

  it('ton de stress : VIX très calme, calme, neutre, sous tension, en stress', () => {
    const tone = (last: number) => {
      const { unmount } = render(<MarketTile s={find<MarketSeries>('vix', { last })} refreshing={false} />)
      const t = tile().getAttribute('data-tone')
      unmount()
      return t
    }
    expect([11, 14, 18.46, 25, 35].map(tone)).toEqual(['very-good', 'good', 'neutral', 'bad', 'very-bad'])
  })
})

describe('carte de valorisation', () => {
  it('Q de Tobin : valeur, période, centile depuis 1945, courbe avec la médiane, ton très défavorable', () => {
    render(<ValuationTile s={find<ValuationSeries>('tobin-q', { last: 2.12, percentile: 99, median: 0.71, estimate: null })}
      refreshing={false} />)
    expect(within(tile()).getByText('2,12')).toBeInTheDocument()
    expect(within(tile()).getByText('T2 26')).toBeInTheDocument()
    expect(within(tile()).getByText('99e centile depuis 1945')).toBeInTheDocument()
    expect(within(tile()).queryByText(/Médiane/)).toBeNull()
    expect(tile().querySelector<HTMLElement>('.tile-gauge-mark')!.style.left).toBe('99%')
    const curve = within(tile()).getByRole('img', { name: /^Historique depuis 1945/ })
    expect(curve.querySelector('.sparkline-ref')).not.toBeNull()  // médiane en repère
    expect(tile()).toHaveAttribute('data-tone', 'very-bad')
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

  it('CAPE : une décimale, mois, centile depuis 1881, sans estimation', () => {
    render(<ValuationTile s={find<ValuationSeries>('cape', { last: 39.4, percentile: 97 })} refreshing={false} />)
    expect(within(tile()).getByText('39,4')).toBeInTheDocument()
    expect(within(tile()).getByText('nov 26')).toBeInTheDocument()
    expect(within(tile()).getByText('97e centile depuis 1881')).toBeInTheDocument()
    expect(tile().querySelector('.tile-estimate')).toBeEmptyDOMElement()
  })

  it('estimation à date de Buffett', () => {
    render(<ValuationTile s={find<ValuationSeries>('buffett', { last: 252.4, estimate: { value: 268.67, date: '2026-11-30' } })}
      refreshing={false} />)
    expect(within(tile()).getByText(fr('252,4 %'))).toBeInTheDocument()
    expect(within(tile()).getByText(fr('≈ 268,7 % au 30 nov 26'))).toBeInTheDocument()
  })
})

describe('états des cartes', () => {
  const vixEmpty = find<MarketSeries>('vix', {
    dataStatus: 'unavailable', last: null, lastDate: null, change1d: null, change1w: null, change1m: null,
    changeYtd: null, change1y: null, history: [],
  })
  const capeEmpty = find<ValuationSeries>('cape', {
    dataStatus: 'unavailable', last: null, period: null, median: null, percentile: null, since: null, history: [],
  })

  it('pendant un rafraîchissement : valeurs, courbe et jauge en chargement, sans ton', () => {
    const { unmount } = render(<MarketTile s={vixEmpty} refreshing />)
    expect(within(tile()).getAllByLabelText('Chargement').length).toBeGreaterThanOrEqual(3)
    expect(tile().querySelector('svg')).toBeNull()
    expect(tile()).not.toHaveAttribute('data-tone')
    unmount()
    render(<ValuationTile s={capeEmpty} refreshing />)
    expect(tile().querySelector('.tile-gauge-skeleton')).not.toBeNull()
  })

  it('hors rafraîchissement : « — », sans courbe ni jauge', () => {
    const { unmount } = render(<MarketTile s={vixEmpty} refreshing={false} />)
    expect(within(tile()).queryByLabelText('Chargement')).toBeNull()
    expect(tile().querySelector('.tile-value')).toHaveTextContent('—')
    expect(pair('1 an')).toHaveTextContent('—')
    expect(tile().querySelector('svg')).toBeNull()
    unmount()
    render(<ValuationTile s={capeEmpty} refreshing={false} />)
    expect(tile().querySelector('.tile-gauge, svg')).toBeNull()
  })

  it('périmée : valeurs, et date qui dit leur âge', () => {
    render(<MarketTile s={find<MarketSeries>('vix', { dataStatus: 'stale', lastDate: '2026-11-30' })} refreshing />)
    expect(tile().querySelector('.tile-value')).not.toHaveTextContent('—')
    expect(within(tile()).getByText('au 30 nov 26')).toBeInTheDocument()
  })
})
