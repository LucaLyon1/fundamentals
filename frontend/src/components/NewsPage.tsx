import { useState } from 'react'
import type { MarketNewsItem, MarketNewsResponse, NewsCategory, NewsSentiment, NewsTicker } from '../api'
import { formatAge, formatDateTime, formatNumber } from '../format'
import { stockPath } from '../router'
import { DayChange } from './DayChange'
import { Link } from './Link'

const CATEGORIES: { id: NewsCategory; label: string }[] = [
  { id: 'macro', label: 'Macro & Central Banks' },
  { id: 'equities', label: 'Equities' },
  { id: 'rates', label: 'Rates & Credit' },
  { id: 'commodities_fx', label: 'Commodities & FX' },
  { id: 'corporate', label: 'Corporate' },
  { id: 'geopolitics', label: 'Geopolitics' },
]

const CATEGORY_LABELS: Record<NewsCategory, string> = Object.fromEntries(
  CATEGORIES.map((c) => [c.id, c.label]),
) as Record<NewsCategory, string>

const SENTIMENTS: { id: NewsSentiment; label: string; arrow: string }[] = [
  { id: 'bullish', label: 'Bullish', arrow: '▲ ' },
  { id: 'neutral', label: 'Neutral', arrow: '' },
  { id: 'bearish', label: 'Bearish', arrow: '▼ ' },
]

/** Seuil des « Top stories » : P4 et P5 passent en cartes de tête. */
const LEAD_IMPORTANCE = 4
const MAX_PULSE_TICKERS = 8

interface Props {
  data: MarketNewsResponse | null
  error: string | null
  categories: NewsCategory[]
  minImportance: number
  onCategoriesChange: (categories: NewsCategory[]) => void
  onMinImportanceChange: (minImportance: number) => void
  onRetry: () => void
  onAnalyzeInTerminal?: (item: MarketNewsItem) => void
}

/** Global Market News tab (spec market-news, English UI with Graphite tokens). */
export function NewsPage({
  data,
  error,
  categories,
  minImportance,
  onCategoriesChange,
  onMinImportanceChange,
  onRetry,
  onAnalyzeInTerminal,
}: Props) {
  // Horloge lue une fois par visite de l'onglet : l'âge des articles reste stable entre deux rendus.
  const [now] = useState(Date.now)
  const highSignalOnly = minImportance >= 3
  const toggleCategory = (cat: NewsCategory) => {
    if (categories.includes(cat)) {
      onCategoriesChange(categories.filter((c) => c !== cat))
    } else {
      onCategoriesChange([...categories, cat])
    }
  }

  const showSkeletons = (!data && !error) || (data != null && data.items.length === 0 && data.refreshing)

  return (
    <section className="market-news-page" aria-label="Market News">
      <div className="market-news-controls">
        <div className="market-news-pills" role="group" aria-label="Category filter">
          <button
            type="button"
            className={`news-pill${categories.length === 0 ? ' active' : ''}`}
            aria-pressed={categories.length === 0}
            onClick={() => onCategoriesChange([])}
          >
            All
          </button>
          {CATEGORIES.map((c) => {
            const active = categories.includes(c.id)
            return (
              <button
                key={c.id}
                type="button"
                className={`news-pill${active ? ' active' : ''}`}
                aria-pressed={active}
                onClick={() => toggleCategory(c.id)}
              >
                {c.label}
              </button>
            )
          })}
        </div>

        <div className="market-news-actions">
          <button
            type="button"
            className={`news-pill${highSignalOnly ? ' active' : ''}`}
            aria-pressed={highSignalOnly}
            onClick={() => onMinImportanceChange(highSignalOnly ? 1 : 3)}
          >
            {highSignalOnly ? 'High signal only' : 'Show all'}
          </button>
          {data && (
            <span className="micro num">
              {data.matchCount} of {data.totalCount} stories
            </span>
          )}
        </div>
      </div>

      {error && (
        <p className="topbar-error" role="alert">
          Market news unavailable: {error}{' '}
          <button type="button" onClick={onRetry}>Retry</button>
        </p>
      )}

      {showSkeletons ? (
        <ul className="market-news-list" aria-busy="true" aria-label="Loading market news">
          {[0, 1, 2, 3].map((idx) => (
            <li key={idx} className="panel market-news-card">
              <span className="skeleton skeleton-wide" />
              <span className="skeleton skeleton-narrow" />
            </li>
          ))}
        </ul>
      ) : data && data.items.length === 0 ? (
        <div className="panel market-news-empty">
          <p className="empty">No market stories match the current filters.</p>
          <div className="market-news-empty-actions">
            {highSignalOnly && (
              <button type="button" className="news-pill" onClick={() => onMinImportanceChange(1)}>
                Show all stories
              </button>
            )}
            {categories.length > 0 && (
              <button type="button" className="news-pill" onClick={() => onCategoriesChange([])}>
                Reset filters
              </button>
            )}
          </div>
        </div>
      ) : data && (
        <>
          <NewsPulse items={data.items} />
          <StoryGroup
            title="Top stories"
            items={data.items.filter((i) => i.importance >= LEAD_IMPORTANCE)}
            lead
            now={now}
            onAnalyzeInTerminal={onAnalyzeInTerminal}
          />
          <StoryGroup
            title="More stories"
            items={data.items.filter((i) => i.importance < LEAD_IMPORTANCE)}
            now={now}
            onAnalyzeInTerminal={onAnalyzeInTerminal}
          />
        </>
      )}

      <p className="micro market-news-source-note">
        Sources: Yahoo Finance market proxies & public financial RSS feeds. Sentiment is an automated read of each
        headline; ticker moves are the latest daily change.
      </p>
    </section>
  )
}

/** Bandeau de synthèse : répartition du sentiment et valeurs les plus citées, sur les articles affichés. */
function NewsPulse({ items }: { items: MarketNewsItem[] }) {
  const counts: Record<NewsSentiment, number> = { bullish: 0, neutral: 0, bearish: 0 }
  const cited = new Map<string, { quote: NewsTicker; mentions: number }>()
  for (const item of items) {
    counts[item.sentiment] += 1
    for (const quote of item.tickers) {
      const entry = cited.get(quote.ticker)
      if (entry) entry.mentions += 1
      else cited.set(quote.ticker, { quote, mentions: 1 })
    }
  }
  const topTickers = [...cited.values()]
    .sort((a, b) => b.mentions - a.mentions || Math.abs(b.quote.dayChangePct ?? 0) - Math.abs(a.quote.dayChangePct ?? 0))
    .slice(0, MAX_PULSE_TICKERS)

  return (
    <div className="panel news-pulse">
      <div className="news-pulse-block">
        <h3 className="group-title">Sentiment</h3>
        <div
          className="sentiment-bar"
          role="img"
          aria-label={SENTIMENTS.map((s) => `${counts[s.id]} ${s.label.toLowerCase()}`).join(', ')}
        >
          {SENTIMENTS.map((s) => counts[s.id] > 0 && (
            <span key={s.id} className={`sentiment-seg ${s.id}`} style={{ flexGrow: counts[s.id] }} />
          ))}
        </div>
        <div className="sentiment-legend micro">
          {SENTIMENTS.map((s) => (
            <span key={s.id} className={`sentiment-legend-item ${s.id}`}>
              <span className="sentiment-dot" aria-hidden="true" />
              <span className="num">{counts[s.id]}</span> {s.label}
            </span>
          ))}
        </div>
      </div>

      <div className="news-pulse-block">
        <h3 className="group-title">Most-cited tickers</h3>
        {topTickers.length > 0 ? (
          <div className="market-news-tickers">
            {topTickers.map(({ quote, mentions }) => (
              <TickerChip key={quote.ticker} quote={quote} mentions={mentions} />
            ))}
          </div>
        ) : (
          <p className="empty micro">No stock linked to these stories.</p>
        )}
      </div>
    </div>
  )
}

function StoryGroup({
  title,
  items,
  lead = false,
  now,
  onAnalyzeInTerminal,
}: {
  title: string
  items: MarketNewsItem[]
  lead?: boolean
  now: number
  onAnalyzeInTerminal?: (item: MarketNewsItem) => void
}) {
  if (items.length === 0) return null
  return (
    <section className="market-news-group" aria-label={title}>
      <h2 className="section-title">
        {title}
        <span className="num micro">{items.length}</span>
      </h2>
      <ul className={`market-news-list${lead ? ' lead' : ''}`}>
        {items.map((item) => (
          <NewsCard key={item.id} item={item} lead={lead} now={now} onAnalyzeInTerminal={onAnalyzeInTerminal} />
        ))}
      </ul>
    </section>
  )
}

function NewsCard({
  item,
  lead,
  now,
  onAnalyzeInTerminal,
}: {
  item: MarketNewsItem
  lead: boolean
  now: number
  onAnalyzeInTerminal?: (item: MarketNewsItem) => void
}) {
  return (
    <li
      className={`panel market-news-card sentiment-${item.sentiment}${lead ? ' lead' : ''}`}
      data-importance={item.importance}
    >
      <div className="market-news-meta">
        <SignalMeter importance={item.importance} />
        <span className="category-chip">{CATEGORY_LABELS[item.category]}</span>
        <SentimentPill sentiment={item.sentiment} />
        <span className="micro market-news-source">
          {item.publisher && <>{item.publisher} · </>}
          <time className="num" dateTime={item.publishedAt} title={formatDateTime(item.publishedAt) ?? undefined}>
            {formatAge(item.publishedAt, now)}
          </time>
        </span>
      </div>

      <a href={item.url} target="_blank" rel="noopener noreferrer" className="news-title">
        {item.title}
      </a>

      {item.whyItMatters && (
        <p className="market-news-why micro">{item.whyItMatters}</p>
      )}

      {item.summary && (
        <p className="news-summary market-news-summary">{item.summary}</p>
      )}

      <div className="market-news-footer">
        {item.tickers.length > 0 ? (
          <div className="market-news-tickers" role="group" aria-label="Affected tickers">
            <span className="micro">Affected</span>
            {item.tickers.map((quote) => <TickerChip key={quote.ticker} quote={quote} />)}
          </div>
        ) : <span />}
        {onAnalyzeInTerminal && (
          <button
            type="button"
            className="news-terminal-btn"
            onClick={() => onAnalyzeInTerminal(item)}
          >
            Analyze in Terminal
          </button>
        )}
      </div>
    </li>
  )
}

/** Importance en barres croissantes, comme un signal, doublée du libellé P1…P5. */
function SignalMeter({ importance }: { importance: number }) {
  return (
    <span className={`signal-meter imp-${importance}`} role="img" aria-label={`Importance ${importance} of 5`}>
      <span className="signal-bars" aria-hidden="true">
        {[1, 2, 3, 4, 5].map((level) => (
          <span key={level} className={level <= importance ? 'on' : undefined} />
        ))}
      </span>
      <span aria-hidden="true">P{importance}</span>
    </span>
  )
}

function SentimentPill({ sentiment }: { sentiment: NewsSentiment }) {
  const s = SENTIMENTS.find((x) => x.id === sentiment) ?? SENTIMENTS[1]
  return (
    <span className={`sentiment-pill ${s.id}`}>
      {s.arrow && <span aria-hidden="true">{s.arrow}</span>}
      {s.label}
    </span>
  )
}

/** Ticker et variation du jour ; l'infobulle donne le nom et la dernière clôture. */
function TickerChip({ quote, mentions }: { quote: NewsTicker; mentions?: number }) {
  const close = formatNumber(quote.lastClose, 2)
  const tooltip = [quote.name, close && `${close} ${quote.currency ?? ''}`.trim()].filter(Boolean).join(' · ')
  return (
    <Link to={stockPath(quote.ticker)} className="ticker-chip" title={tooltip}>
      <span className="ticker-chip-symbol">{quote.ticker}</span>
      {quote.dayChangePct != null && <DayChange pct={quote.dayChangePct} emphasize={false} />}
      {mentions != null && mentions > 1 && <span className="ticker-chip-count">×{mentions}</span>}
    </Link>
  )
}
