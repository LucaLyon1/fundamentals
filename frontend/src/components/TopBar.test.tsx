import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { indexStocks, MARKETS, mockApi, serveIndex, stock } from '../test-utils'

const SP100 = '/api/markets/us/indices/sp100/stocks'

afterEach(() => vi.unstubAllGlobals())

function selects() {
  return {
    market: screen.getByRole('combobox', { name: 'Marché' }) as HTMLSelectElement,
    index: screen.getByRole('combobox', { name: 'Indice' }) as HTMLSelectElement,
  }
}

describe('barre supérieure', () => {
  it('ouverture : États-Unis puis S&P 100', async () => {
    const fetchMock = mockApi({ '/api/markets': MARKETS, [SP100]: indexStocks('us', 'sp100', [stock()]) })
    render(<App />)
    await waitFor(() => expect(selects().index.value).toBe('sp100'))
    expect(selects().market.selectedOptions[0].textContent).toBe('États-Unis')
    expect(selects().index.selectedOptions[0].textContent).toBe('S&P 100')
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/^\/api\/markets\/us\/indices\/sp100\/stocks\?/), expect.anything()))
  })

  it('changement de marché : premier indice du marché sélectionné', async () => {
    const fetchMock = mockApi({
      '/api/markets': MARKETS,
      [SP100]: indexStocks('us', 'sp100', [stock()]),
      '/api/markets/europe/indices/eurostoxx50/stocks': indexStocks('europe', 'eurostoxx50', [stock()]),
    })
    render(<App />)
    await waitFor(() => expect(selects().index.value).toBe('sp100'))
    await userEvent.selectOptions(selects().market, 'europe')
    const options = within(selects().index).getAllByRole('option').map((o) => o.textContent)
    expect(options).toEqual(['Euro Stoxx 50', 'FTSE 100'])
    expect(selects().index.value).toBe('eurostoxx50')
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/^\/api\/markets\/europe\/indices\/eurostoxx50\/stocks\?/), expect.anything()))
  })

  it('données en cache : dernière clôture et dernier rafraîchissement', async () => {
    mockApi({
      '/api/markets': MARKETS,
      [SP100]: indexStocks('us', 'sp100', [
        stock({ ticker: 'A', lastCloseDate: '2026-11-25' }),
        stock({ ticker: 'B', lastCloseDate: '2026-11-26' }),
      ], { lastRefreshedAt: '2026-11-27T11:00:00Z' }),
    })
    render(<App />)
    expect(await screen.findByText('26 nov 26')).toBeInTheDocument()
    expect(screen.getByText('27 nov 26 12:00')).toBeInTheDocument()
  })

  it('date de clôture sur tout l’indice : lue dans la réponse', async () => {
    mockApi({
      '/api/markets': MARKETS,
      [SP100]: indexStocks('us', 'sp100', [stock({ lastCloseDate: '2026-11-25' })], { lastCloseDate: '2026-11-26' }),
    })
    render(<App />)
    expect(await screen.findByText('26 nov 26')).toBeInTheDocument()
  })

  it('jamais rafraîchi : premier chargement annoncé', async () => {
    mockApi({
      '/api/markets': MARKETS,
      [SP100]: indexStocks('us', 'sp100', [stock({ dataStatus: 'unavailable', lastCloseDate: null })],
        { lastRefreshedAt: null, refreshing: true }),
    })
    render(<App />)
    expect(await screen.findByText('Premier chargement en cours')).toBeInTheDocument()
    expect(screen.queryByText(/Mis à jour le/)).not.toBeInTheDocument()
  })

  it('premier chargement à mi-parcours : « 40 / 101 »', async () => {
    const stocks = Array.from({ length: 101 }, (_, i) =>
      stock({ ticker: `T${i}`, dataStatus: i < 40 ? 'ok' : 'unavailable' }))
    mockApi({ '/api/markets': MARKETS, [SP100]: serveIndex('us', 'sp100', stocks, { refreshing: true }) })
    render(<App />)
    const status = await screen.findByRole('status')
    expect(status).toHaveTextContent('Chargement… 40 / 101')
    expect(within(screen.getByRole('table')).getAllByRole('row')).toHaveLength(2 + 20) // 20 lignes seulement
  })

  it('chargement terminé : plus d’indicateur', async () => {
    mockApi({ '/api/markets': MARKETS, [SP100]: indexStocks('us', 'sp100', [stock()], { refreshing: false }) })
    render(<App />)
    await screen.findByText('26 nov 26')
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('backend arrêté : message et bouton Réessayer', async () => {
    const down = vi.fn(async () => { throw new TypeError('Failed to fetch') })
    vi.stubGlobal('fetch', down)
    render(<App />)
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Données indisponibles')
    const fetchMock = mockApi({ '/api/markets': MARKETS, [SP100]: indexStocks('us', 'sp100', [stock()]) })
    await userEvent.click(within(alert).getByRole('button', { name: 'Réessayer' }))
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
    expect(fetchMock).toHaveBeenCalledWith('/api/markets', expect.anything())
  })
})
