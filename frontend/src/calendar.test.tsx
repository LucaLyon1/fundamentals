/** Onglet Calendrier corporate dans l'écran complet (spec corporate-calendar). */
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { CalendarEvent, IndexCalendar } from './api'
import App from './App'
import { MARKETS, mockApi, serveIndex, stock, stockPage } from './test-utils'

const SP100 = '/api/markets/us/indices/sp100/stocks'
const NQ100 = '/api/markets/us/indices/nasdaq100/stocks'
const SP100_CAL = '/api/markets/us/indices/sp100/calendar'
const NQ100_CAL = '/api/markets/us/indices/nasdaq100/calendar'
const NBSP = ' ' // avant le signe %

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

const APPLE = stock({
  ticker: 'AAPL', name: 'Apple Inc.', recommendationLabel: 'buy', recommendationScore: 2.0, upsidePct: 8.4, marketCap: 3e12,
})
const XOM = stock({ ticker: 'XOM', name: 'Exxon Mobil', sector: 'Energy', marketCap: 4e11, dividendYield: 3.4 })

// Événements du 30/11 au 28/02 ; le serveur factice ne garde que ceux de l'horizon et applique la recherche.
const ALL: CalendarEvent[] = [
  { date: '2026-11-30', type: 'exDividend', stock: XOM },
  { date: '2026-12-03', type: 'earnings', stock: APPLE },
  { date: '2026-12-03', type: 'exDividend', stock: APPLE },
  { date: '2027-01-28', type: 'earnings', stock: XOM },
]
const TO: Record<string, string> = { 7: '2026-12-06', 30: '2026-12-29', 90: '2027-02-27' }

const serveCalendar = (index: string) => (url: string): IndexCalendar => {
  const q = new URL(url, 'http://test').searchParams
  const days = q.get('days') ?? '30'
  const text = (q.get('q') ?? '').toLowerCase()
  return {
    market: 'us', index, refreshing: false, from: '2026-11-30', to: TO[days],
    events: ALL.filter((e) => e.date <= TO[days] && (!text || e.stock.name.toLowerCase().includes(text))),
  }
}

function openAt(path: string, extra: Record<string, unknown> = {}) {
  window.history.replaceState(null, '', path)
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    [SP100]: serveIndex('us', 'sp100', [APPLE, XOM]),
    [NQ100]: serveIndex('us', 'nasdaq100', [APPLE]),
    [SP100_CAL]: serveCalendar('sp100'),
    [NQ100_CAL]: serveCalendar('nasdaq100'),
    '/api/stocks/AAPL': stockPage(),
    ...extra,
  })
  render(<App />)
  return fetchMock
}

const lastParams = (fetchMock: ReturnType<typeof mockApi>, path: string) =>
  new URL(fetchMock.mock.calls.map((c) => c[0] as string).filter((u) => u.startsWith(path)).at(-1)!, 'http://test').searchParams
const calendar = () => screen.findByRole('region', { name: 'Calendrier corporate' })
const horizon = (label: string) => within(screen.getByRole('group', { name: 'Horizon' })).getByRole('button', { name: label })
const dayTitles = () => [...document.querySelectorAll('.day-title')].map((e) => e.textContent)

describe('onglet Calendrier corporate', () => {
  it('ouverture de l’onglet : 30 j par défaut, événements regroupés par jour', async () => {
    const fetchMock = openAt('/calendrier')
    await calendar()
    await waitFor(() => expect(dayTitles()).toEqual(['Aujourd’hui · 30 novembre 2026', 'Jeudi · 3 décembre 2026']))
    expect(horizon('30 j')).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText('3 événements')).toBeInTheDocument()
    expect(screen.getByText('dans 3 jours')).toBeInTheDocument()
    expect(lastParams(fetchMock, SP100_CAL).get('days')).toBe('30')
  })

  it('changement d’horizon : 90 j, puis 7 j', async () => {
    const fetchMock = openAt('/calendrier')
    await calendar()
    await waitFor(() => expect(screen.getByText('3 événements')).toBeInTheDocument())
    await userEvent.click(horizon('90 j'))
    await waitFor(() => expect(screen.getByText('4 événements')).toBeInTheDocument())
    expect(lastParams(fetchMock, SP100_CAL).get('days')).toBe('90')
    expect(horizon('90 j')).toHaveAttribute('aria-pressed', 'true')
  })

  it('ligne d’une publication de résultats', async () => {
    openAt('/calendrier')
    await calendar()
    const row = await waitFor(() => {
      const r = [...document.querySelectorAll('.calendar-table tbody tr:not(.day-row)')]
        .find((tr) => tr.textContent!.includes('Résultats') && tr.textContent!.includes('AAPL'))
      expect(r).toBeDefined()
      return r as HTMLElement
    })
    const cells = within(row).getAllByRole('cell')
    expect(cells[0]).toHaveTextContent('Apple Inc.')
    expect(within(cells[0]).getByRole('link')).toHaveAttribute('href', '/valeur/AAPL')
    expect(cells[2].querySelector('.event-tag')).toHaveTextContent('Résultats')
    expect(cells[3]).toHaveTextContent(`3${NBSP}T$`) // capitalisation compacte, comme le Dashboard
    expect(cells[3].querySelector('.cap-unit')).toHaveTextContent('T$')
    expect(within(cells[4]).getByText('Buy')).toHaveClass('cons-pill', 'cons-buy')
    expect(cells[4]).toHaveTextContent('2,0')
    expect(cells[4].querySelector('.consensus-bar')).toBeNull()
    expect(cells[5]).toHaveTextContent(`+8,4${NBSP}%`)
    expect(cells[5]).toHaveClass('tone-good')
  })

  it('aucun événement sans filtre', async () => {
    openAt('/calendrier', { [SP100_CAL]: (url: string) => ({ ...serveCalendar('sp100')(url), events: [] }) })
    await calendar()
    await userEvent.click(horizon('7 j'))
    expect(await screen.findByText('Aucun événement dans les 7 prochains jours')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Effacer les filtres' })).toBeNull()
  })

  it('aucun événement avec filtre : message et effacement', async () => {
    openAt('/calendrier')
    await calendar()
    fireEvent.change(screen.getByRole('searchbox', { name: 'Rechercher une société ou un ticker' }), { target: { value: 'zzzz' } })
    expect(await screen.findByText('Aucun événement ne correspond à ces filtres')).toBeInTheDocument()
    await userEvent.click(within(document.querySelector('.calendar-table') as HTMLElement).getByRole('button', { name: 'Effacer les filtres' }))
    await waitFor(() => expect(screen.getByText('3 événements')).toBeInTheDocument())
  })

  it('mention de la source', async () => {
    openAt('/calendrier')
    await calendar()
    expect(screen.getByText('Source : Yahoo Finance. Dates susceptibles d’évoluer.')).toBeInTheDocument()
  })

  it('changement d’indice : horizon conservé', async () => {
    const fetchMock = openAt('/calendrier')
    await calendar()
    await userEvent.click(horizon('90 j'))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'nasdaq100')
    await waitFor(() => expect(lastParams(fetchMock, NQ100_CAL).get('days')).toBe('90'))
    expect(window.location.pathname).toBe('/calendrier')
    expect(horizon('90 j')).toHaveAttribute('aria-pressed', 'true')
  })

  it('aller-retour avec la page d’une valeur : calendrier et horizon conservés', async () => {
    openAt('/calendrier')
    await calendar()
    await userEvent.click(horizon('7 j'))
    await waitFor(() => expect(screen.getByText('3 événements')).toBeInTheDocument())
    await userEvent.click(within(document.querySelector('.calendar-table') as HTMLElement).getAllByRole('link', { name: /AAPL/ })[0])
    await screen.findByRole('heading', { name: /Apple Inc\./ })
    await userEvent.click(screen.getByRole('link', { name: '← S&P 100' }))
    await calendar()
    expect(window.location.pathname).toBe('/calendrier')
    expect(horizon('7 j')).toHaveAttribute('aria-pressed', 'true')
  })
})
