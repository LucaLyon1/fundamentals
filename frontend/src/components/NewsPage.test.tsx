import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import type { MarketNewsResponse } from '../api'
import { MARKETS, mockApi } from '../test-utils'
import { formatAge } from '../format'
import { NewsPage } from './NewsPage'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

const SAMPLE_NEWS: MarketNewsResponse = {
  lastRefreshedAt: '2026-12-02T10:15:00Z',
  refreshing: false,
  totalCount: 12,
  matchCount: 3,
  items: [
    {
      id: 'n1',
      title: 'Federal Reserve holds rates steady, signals patience',
      summary: 'FOMC keeps target range unchanged amid cooling core inflation.',
      publisher: 'Federal Reserve',
      publishedAt: '2026-12-02T10:00:00Z',
      url: 'https://federalreserve.gov/press/1',
      category: 'macro',
      importance: 5,
      scoringMethod: 'jev',
      whyItMatters: 'Macro & central bank policy signal',
      relatedTickers: [],
      sentiment: 'neutral',
      tickers: [],
    },
    {
      id: 'n2',
      title: 'NVDA rallies on strong data center guidance',
      summary: null,
      publisher: 'CNBC',
      publishedAt: '2026-12-02T09:30:00Z',
      url: 'https://cnbc.com/nvda',
      category: 'corporate',
      importance: 4,
      scoringMethod: 'deterministic',
      whyItMatters: 'Major corporate / earnings catalyst',
      relatedTickers: ['NVDA'],
      sentiment: 'bullish',
      tickers: [
        { ticker: 'NVDA', name: 'NVIDIA Corporation', currency: 'USD', lastClose: 181.2, dayChangePct: 2.4 },
      ],
    },
    {
      id: 'n3',
      title: 'Oil slides as NVDA suppliers warn on demand',
      summary: null,
      publisher: 'MarketWatch',
      publishedAt: '2026-12-02T08:00:00Z',
      url: 'https://marketwatch.com/oil',
      category: 'commodities_fx',
      importance: 3,
      scoringMethod: 'deterministic',
      whyItMatters: null,
      relatedTickers: ['NVDA'],
      sentiment: 'bearish',
      tickers: [
        { ticker: 'NVDA', name: 'NVIDIA Corporation', currency: 'USD', lastClose: 181.2, dayChangePct: 2.4 },
      ],
    },
  ],
}

describe('NewsPage', () => {
  it('renders high-signal English news items, importance badges, and ticker links', async () => {
    const onCategories = vi.fn()
    const onMinImp = vi.fn()
    const onAnalyze = vi.fn()

    render(
      <NewsPage
        data={SAMPLE_NEWS}
        error={null}
        categories={[]}
        minImportance={3}
        onCategoriesChange={onCategories}
        onMinImportanceChange={onMinImp}
        onRetry={() => {}}
        onAnalyzeInTerminal={onAnalyze}
      />,
    )

    expect(screen.getByRole('img', { name: 'Importance 5 of 5' })).toBeInTheDocument()
    expect(screen.getByText('Macro & Central Banks', { selector: 'span' })).toBeInTheDocument()
    expect(screen.getByText('3 of 12 stories')).toBeInTheDocument()
    const affected = screen.getAllByRole('group', { name: 'Affected tickers' })[0]
    const nvda = within(affected).getByRole('link', { name: /NVDA/ })
    expect(nvda).toHaveAttribute('href', '/valeur/NVDA')
    expect(nvda).toHaveTextContent('NVDA▲ +2,4 %')
    expect(nvda).toHaveAttribute('title', 'NVIDIA Corporation · 181,20 USD')

    await userEvent.click(screen.getByRole('button', { name: 'Macro & Central Banks' }))
    expect(onCategories).toHaveBeenCalledWith(['macro'])

    await userEvent.click(screen.getByRole('button', { name: 'High signal only' }))
    expect(onMinImp).toHaveBeenCalledWith(1)

    await userEvent.click(screen.getAllByRole('button', { name: 'Analyze in Terminal' })[0])
    expect(onAnalyze).toHaveBeenCalledWith(SAMPLE_NEWS.items[0])
  })

  it('ranks P4+ as top stories, tags sentiment, and summarises the pulse', () => {
    render(
      <NewsPage
        data={SAMPLE_NEWS}
        error={null}
        categories={[]}
        minImportance={3}
        onCategoriesChange={() => {}}
        onMinImportanceChange={() => {}}
        onRetry={() => {}}
      />,
    )

    const top = screen.getByRole('region', { name: 'Top stories' })
    const more = screen.getByRole('region', { name: 'More stories' })
    expect(within(top).getAllByRole('listitem')).toHaveLength(2)
    expect(within(more).getByText('Oil slides as NVDA suppliers warn on demand')).toBeInTheDocument()

    expect(within(top).getByText('Bullish')).toBeInTheDocument()
    expect(within(more).getByText('Bearish')).toBeInTheDocument()

    expect(screen.getByRole('img', { name: '1 bullish, 1 neutral, 1 bearish' })).toBeInTheDocument()
    // NVDA cité deux fois : une seule puce dans le bandeau, avec son décompte.
    expect(screen.getByText('×2')).toBeInTheDocument()
  })

  it('formats story age relative to now, then falls back to the date', () => {
    const now = Date.parse('2026-12-02T12:00:00Z')
    expect(formatAge('2026-12-02T11:59:40Z', now)).toBe('just now')
    expect(formatAge('2026-12-02T11:48:00Z', now)).toBe('12 min ago')
    expect(formatAge('2026-12-02T09:00:00Z', now)).toBe('3 h ago')
    expect(formatAge('2026-11-30T09:00:00Z', now)).toMatch(/30 nov 26/)
  })

  it('shows Graphite skeletons when refreshing an empty cache', () => {
    render(
      <NewsPage
        data={{ lastRefreshedAt: null, refreshing: true, totalCount: 0, matchCount: 0, items: [] }}
        error={null}
        categories={[]}
        minImportance={3}
        onCategoriesChange={() => {}}
        onMinImportanceChange={() => {}}
        onRetry={() => {}}
      />,
    )

    expect(screen.getByLabelText('Loading market news')).toHaveAttribute('aria-busy', 'true')
  })

  it('navigates directly to /news, hides selectors, and displays English TopBar status', async () => {
    window.history.replaceState(null, '', '/news')
    mockApi({
      '/api/markets': MARKETS,
      '/api/news': SAMPLE_NEWS,
    })

    render(<App />)

    expect(await screen.findByText(/News updated/)).toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Marché' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'News' })).toHaveAttribute('aria-current', 'page')
    await waitFor(() => expect(screen.getByText('Federal Reserve holds rates steady, signals patience')).toBeInTheDocument())
  })
})
