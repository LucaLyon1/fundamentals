import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { IndexSummary } from '../api'
import App from '../App'
import { EMPTY_SUMMARY, MARKETS, mockApi, serveIndex, stock } from '../test-utils'

const SP100 = '/api/markets/us/indices/sp100/stocks'
const NBSP = ' ' // avant le signe %

afterEach(() => vi.unstubAllGlobals())

const SUMMARY: IndexSummary = {
  pe: { value: 24.31, count: 98 },
  dividendYield: { value: 1.62, count: 101 },
  recommendationScore: { value: 2.14, count: 100 },
  recommendationLabel: 'buy',
  buyCount: { value: 62, count: 100 },
  vol30: { value: 24.8, count: 101 },
  upsidePct: { value: 12, count: 99 },
}

async function renderWith(summary: IndexSummary) {
  mockApi({ '/api/markets': MARKETS, [SP100]: serveIndex('us', 'sp100', [stock()], { summary }) })
  render(<App />)
  return screen.findByRole('region', { name: 'Synthèse de l’indice' })
}

const tile = (band: HTMLElement, label: string) =>
  within(band).getByText(label, { selector: '.summary-label' }).closest('.summary-tile') as HTMLElement

describe('bandeau de synthèse', () => {
  it('indice chargé : cinq tuiles dans l’ordre, moyenne et décompte', async () => {
    const band = await renderWith(SUMMARY)
    expect([...band.querySelectorAll('.summary-label')].map((l) => l.textContent))
      .toEqual(['PER', 'DIV%', 'Au moins Buy', 'Vol. 30 j', 'Potentiel'])
    const pe = tile(band, 'PER')
    expect(pe.querySelector('.summary-value')!.textContent).toBe('24,3')
    expect(pe).toHaveTextContent('sur 98 valeurs')
    expect(tile(band, 'DIV%').querySelector('.summary-value')!.textContent).toBe(`1,6${NBSP}%`)
    // Le bandeau précède le tableau.
    expect(band.compareDocumentPosition(screen.getByRole('table')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('moyenne inconnue : « — » en Texte 3', async () => {
    const band = await renderWith(EMPTY_SUMMARY)
    for (const label of ['PER', 'DIV%', 'Au moins Buy', 'Vol. 30 j', 'Potentiel']) {
      const value = tile(band, label).querySelector('.summary-value')!
      expect(value.textContent).toBe('—')
      expect(value).toHaveClass('absent')
    }
    expect(tile(band, 'PER')).toHaveTextContent('sur 0 valeur')
  })

  it('au moins Buy : nombre de valeurs Buy ou Strong Buy, non coloré, sur les valeurs avec consensus', async () => {
    const band = await renderWith(SUMMARY)
    const buy = tile(band, 'Au moins Buy')
    const value = buy.querySelector('.summary-value')!
    expect(value.textContent).toBe('62')
    expect(value.className).not.toMatch(/tone-/)
    expect(buy).toHaveTextContent('sur 100 valeurs')
  })

  it('potentiel moyen élevé : « +12,0 % » dans le cran favorable', async () => {
    const band = await renderWith(SUMMARY)
    const value = tile(band, 'Potentiel').querySelector('.summary-value')!
    expect(value.textContent).toBe(`+12,0${NBSP}%`)
    expect(value).toHaveClass('tone-good')
  })

  it('infobulle du PER : moyenne harmonique des PER positifs, sur tout l’indice', async () => {
    const band = await renderWith(SUMMARY)
    const pe = tile(band, 'PER')
    await userEvent.hover(pe)
    const tooltip = within(pe).getByRole('tooltip')
    expect(tooltip).toBeVisible()
    expect(tooltip).toHaveTextContent(/moyenne harmonique des PER positifs/i)
    expect(tooltip).toHaveTextContent(/toutes les valeurs de l’indice/)
    expect(pe).toHaveAttribute('aria-describedby', tooltip.id)
  })

  it('infobulle du rendement : sociétés sans dividende à 0 %', async () => {
    const band = await renderWith(SUMMARY)
    const tooltip = within(tile(band, 'DIV%')).getByRole('tooltip', { hidden: true })
    expect(tooltip).toHaveTextContent(`sans dividende compte pour 0 %`)
  })
})
