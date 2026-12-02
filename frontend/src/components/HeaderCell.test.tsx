import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { indexStocks, MARKETS, mockApi, stock } from '../test-utils'

afterEach(() => vi.unstubAllGlobals())

async function renderApp() {
  mockApi({
    '/api/markets': MARKETS,
    '/api/markets/us/indices/sp100/stocks': indexStocks('us', 'sp100', [
      stock({ ticker: 'BIG', marketCap: 3e12, pe: 30 }),
      stock({ ticker: 'SMALL', marketCap: 1e10, pe: 10 }),
    ]),
  })
  render(<App />)
  await screen.findByRole('table')
}

const firstTicker = () => within(screen.getByRole('table')).getAllByRole('row')[2].querySelector('.micro')!.textContent

describe('infobulles', () => {
  it('survol d’un en-tête : deux parties, pas de tri', async () => {
    await renderApp()
    const per = screen.getByRole('button', { name: 'PER' })
    await userEvent.hover(per.closest('th')!)
    const tip = screen.getByRole('tooltip')
    expect(tip).toBeVisible()
    expect(tip).toHaveTextContent('Pourquoi c’est important')
    expect(tip).toHaveTextContent('Nos choix')
    expect(tip).toHaveTextContent('Trailing')
    expect(firstTicker()).toBe('BIG')
    expect(per.closest('th')).toHaveAttribute('aria-sort', 'none')
    await userEvent.unhover(per.closest('th')!)
    expect(screen.queryByRole('tooltip')).toBeNull()
  })

  it('navigation au clavier : l’infobulle s’affiche et est annoncée', async () => {
    await renderApp()
    const vol30 = screen.getByRole('button', { name: /^30 j/ })
    while (document.activeElement !== vol30) await userEvent.tab()
    const tip = screen.getByRole('tooltip')
    expect(tip).toHaveTextContent('30 derniers rendements log journaliers')
    expect(tip).toHaveTextContent('√252')
    expect(vol30).toHaveAttribute('aria-describedby', tip.id)
    expect(vol30).toHaveAccessibleDescription(/Nos choix/)
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('tooltip')).toBeNull()
    expect(firstTicker()).toBe('BIG') // le focus n'a pas trié
  })
})
