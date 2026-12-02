import type { ReactNode } from 'react'
import { CALENDAR_HORIZONS, type CalendarDays, type CalendarEvent, type IndexCalendar, type Stock } from '../api'
import type { Tone } from '../colorScale'
import { COLUMNS, type Column, type ColumnId, type CurrencyContext } from '../columns'
import { ABSENT, dayLabel, formatNumber } from '../format'
import { CALENDAR_HELP, HELP, type Help } from '../help'
import { CONSENSUS_LABELS, SCORE_DECIMALS } from './ConsensusCell'
import { HeaderCell } from './HeaderCell'

const EVENT_LABELS: Record<CalendarEvent['type'], string> = { earnings: 'Résultats', exDividend: 'Ex-div' }

const column = (id: ColumnId) => COLUMNS.find((c) => c.id === id)!

interface CalendarColumn {
  key: string
  header: string
  align: 'left' | 'right'
  help: Help
  unit?: Column['unit']
  render: (e: CalendarEvent, ctx: CurrencyContext) => ReactNode | null
  tone?: (s: Stock) => Tone | null
}

/** Colonnes de la ligne d'un événement : mêmes rendus que le Dashboard, sauf l'événement et le consensus sans barre. */
function fromDashboard(id: ColumnId): CalendarColumn {
  const c = column(id)
  return { key: id, header: c.header, align: c.align, help: HELP[id], unit: c.unit, render: (e, ctx) => c.render(e.stock, ctx), tone: c.tone }
}

const CALENDAR_COLUMNS: CalendarColumn[] = [
  fromDashboard('name'),
  fromDashboard('sector'),
  {
    key: 'event', header: 'Événement', align: 'left', help: CALENDAR_HELP.event,
    render: (e) => <span className="event-tag">{EVENT_LABELS[e.type]}</span>,
  },
  fromDashboard('marketCap'),
  {
    key: 'consensus', header: 'Consensus', align: 'left', help: CALENDAR_HELP.consensus,
    render: ({ stock: s }) => {
      const score = formatNumber(s.recommendationScore, SCORE_DECIMALS)
      if (!s.recommendationLabel) return null
      return (
        <span className="consensus">
          <span className={`consensus-label cons-pill cons-${s.recommendationLabel}`}>{CONSENSUS_LABELS[s.recommendationLabel]}</span>
          {score != null && <span className="num">{score}</span>}
        </span>
      )
    },
  },
  fromDashboard('upside'),
  fromDashboard('dividendYield'),
]

/** Regroupe les événements par date, dans l'ordre de la réponse (déjà triée par l'API). */
function byDay(events: CalendarEvent[]): [string, CalendarEvent[]][] {
  const days = new Map<string, CalendarEvent[]>()
  for (const e of events) days.set(e.date, [...(days.get(e.date) ?? []), e])
  return [...days]
}

interface Props {
  data: IndexCalendar
  days: CalendarDays
  onDaysChange: (days: CalendarDays) => void
  currency: CurrencyContext
  /** Un filtre est actif : l'état vide propose de les effacer. */
  filtered: boolean
  onClearFilters: () => void
}

/** Onglet Calendrier corporate : événements à venir, regroupés par jour (spec corporate-calendar). */
export function CorporateCalendar({ data, days, onDaysChange, currency, filtered, onClearFilters }: Props) {
  const count = data.events.length
  return (
    <section className="calendar" aria-label="Calendrier corporate">
      <div className="calendar-toolbar">
        <div className="horizon" role="group" aria-label="Horizon">
          {CALENDAR_HORIZONS.map((d) => (
            <button key={d} type="button" className={`filter-trigger${d === days ? ' is-on' : ''}`} aria-pressed={d === days}
              onClick={() => onDaysChange(d)}>
              {d} j
            </button>
          ))}
        </div>
        <span className="micro num" aria-live="polite">{count} événement{count > 1 ? 's' : ''}</span>
      </div>

      <div className="table-wrap standalone">
        <table className="stocks calendar-table">
          <thead>
            <tr>
              {CALENDAR_COLUMNS.map((c, i) => (
                <HeaderCell key={c.key} help={c.help} align={c.align} label={c.header} unit={c.unit?.(currency)} sticky={i === 0} />
              ))}
            </tr>
          </thead>
          {count === 0 && (
            <tbody>
              <tr className="empty-row">
                <td colSpan={CALENDAR_COLUMNS.length}>
                  <div className="empty-state">
                    {filtered ? (
                      <>
                        <span>Aucun événement ne correspond à ces filtres</span>
                        <button type="button" className="filter-clear" onClick={onClearFilters}>Effacer les filtres</button>
                      </>
                    ) : (
                      <span>Aucun événement dans les {days} prochains jours</span>
                    )}
                  </div>
                </td>
              </tr>
            </tbody>
          )}
          {byDay(data.events).map(([date, events]) => {
            const { title, relative } = dayLabel(date, data.from)
            return (
              <tbody key={date}>
                <tr className="day-row">
                  <th colSpan={CALENDAR_COLUMNS.length} scope="rowgroup">
                    <span className="day-label">
                      <span className="day-title">{title}</span>
                      {relative && <span className="micro">{relative}</span>}
                    </span>
                  </th>
                </tr>
                {events.map((e) => (
                  <tr key={`${e.type}-${e.stock.ticker}`}>
                    {CALENDAR_COLUMNS.map((c, i) => {
                      const content = c.render(e, currency)
                      const tone = content != null ? c.tone?.(e.stock) : null
                      const className = [c.align === 'right' ? 'num' : '', i === 0 ? 'sticky' : '', tone ? `tone-${tone}` : '']
                        .filter(Boolean).join(' ')
                      return (
                        <td key={c.key} className={className || undefined}>
                          {content ?? <span className="absent">{ABSENT}</span>}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            )
          })}
        </table>
      </div>
      <p className="micro calendar-source">Source : Yahoo Finance. Dates susceptibles d’évoluer.</p>
    </section>
  )
}
