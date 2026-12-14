import type { ReactNode } from 'react'
import type { MetricId, ScreenerSort, ScreenerStock, SortOrder } from '../api'
import type { Tone } from '../colorScale'
import { ABSENT, formatCap, formatNumber, formatPercent } from '../format'
import { SCREENER_HELP } from '../help'
import { stockPath } from '../router'
import { METRIC_BY_ID } from '../screenerCatalog'
import { CONSENSUS_LABELS, SCORE_DECIMALS } from './ConsensusCell'
import { DayChange } from './DayChange'
import { HeaderCell } from './HeaderCell'
import { Link } from './Link'
import { PickCell, PickHeader, type Selection } from './Selection'

interface Props {
  stocks: ScreenerStock[]
  /** Indicateurs des critères numériques, dans l'ordre des critères : une colonne chacun. */
  criteriaMetrics: MetricId[]
  sort: ScreenerSort
  order: SortOrder
  onSort: (key: ScreenerSort) => void
  /** Libellé de chaque marché (« États-Unis »), depuis `GET /api/markets`. */
  marketLabels: Record<string, string>
  selection?: Selection
}

interface Col {
  id: string
  header: string
  align: 'left' | 'right'
  /** Absent : colonne non triable par l'API. */
  sortKey?: ScreenerSort
  render: (s: ScreenerStock) => ReactNode | null
  tone?: (s: ScreenerStock) => Tone | null
}

/** Cellule d'un indicateur : formats et crans du Dashboard et de la page d'une valeur. */
function renderMetric(id: MetricId, v: number | null): ReactNode | null {
  if (v == null) return null
  const info = METRIC_BY_ID[id]
  if (id === 'marketCapEur') {
    const cap = formatCap(v, 'EUR')
    return cap && <>{cap.number}<span className="cap-unit">{' '}{cap.unit}</span></>
  }
  if (id === 'dayChangePct') return <DayChange pct={v} />
  if (id === 'upsidePct') return <span className="potential">{formatPercent(v, 1, true)}</span>
  return info.unit === '%' ? formatPercent(v, info.decimals, info.signed) : formatNumber(v, info.decimals)
}

function metricColumn(id: MetricId): Col {
  const info = METRIC_BY_ID[id]
  return {
    id, header: info.header, align: 'right', sortKey: id,
    render: (s) => renderMetric(id, s[id]),
    tone: info.tone && ((s) => info.tone!(s[id])),
  }
}

/** Colonnes de fin, ajoutées si un critère ne les a pas déjà fait apparaître. */
const TRAILING: MetricId[] = ['pe', 'peg', 'vol252', 'dividendYield']

function columns(criteriaMetrics: MetricId[], marketLabels: Record<string, string>): Col[] {
  const fromCriteria = [...new Set(criteriaMetrics)].filter((id) => id !== 'marketCapEur')
  const shown = new Set<MetricId>(['marketCapEur', ...fromCriteria])
  return [
    {
      id: 'name', header: 'Société', align: 'left', sortKey: 'name',
      render: (s) => (
        <span className="company">
          <Link to={stockPath(s.ticker)} className="company-link">
            <span className="company-name">{s.name}</span>
            <span className="micro">{s.ticker}</span>
          </Link>
        </span>
      ),
    },
    { id: 'market', header: 'Marché', align: 'left', render: (s) => marketLabels[s.market] ?? s.market },
    { id: 'sector', header: 'Secteur', align: 'left', render: (s) => s.sector },
    metricColumn('marketCapEur'),
    ...fromCriteria.map(metricColumn),
    ...TRAILING.filter((id) => !shown.has(id)).map(metricColumn),
    {
      id: 'consensus', header: 'Consensus', align: 'left', sortKey: 'recommendationScore',
      render: (s) => s.recommendationLabel && (
        <span className="consensus">
          <span className={`consensus-label cons-pill cons-${s.recommendationLabel}`}>{CONSENSUS_LABELS[s.recommendationLabel]}</span>
          {s.recommendationScore != null && <span className="num">{formatNumber(s.recommendationScore, SCORE_DECIMALS)}</span>}
        </span>
      ),
    },
    ...(shown.has('upsidePct') ? [] : [metricColumn('upsidePct')]),
  ]
}

/** Tableau des valeurs retenues par le Screener (spec stock-screener, « Colonnes des résultats du Screener »). */
export function ScreenerTable({ stocks, criteriaMetrics, sort, order, onSort, marketLabels, selection }: Props) {
  const cols = columns(criteriaMetrics, marketLabels)
  return (
    <div className="table-wrap">
      <table className={`stocks screener-table${selection ? ' selectable' : ''}`}>
        <thead>
          <tr>
            {selection && <PickHeader />}
            {cols.map((c, i) => (
              <HeaderCell
                key={c.id}
                help={SCREENER_HELP[c.id as keyof typeof SCREENER_HELP]}
                align={c.align}
                label={c.header}
                sorted={c.sortKey && sort === c.sortKey ? order : null}
                onSort={c.sortKey ? () => onSort(c.sortKey!) : undefined}
                sticky={i === 0}
              />
            ))}
          </tr>
        </thead>
        <tbody>
          {stocks.length === 0 && (
            <tr className="empty-row">
              <td colSpan={cols.length + (selection ? 1 : 0)}>
                <div className="empty-state"><span>Aucune valeur ne remplit ces critères</span></div>
              </td>
            </tr>
          )}
          {stocks.map((s) => (
            <tr key={s.ticker}>
              {selection && <PickCell selection={selection} pick={{ ticker: s.ticker, name: s.name, exchange: null }} />}
              {cols.map((c, i) => {
                const content = c.render(s)
                const tone = content != null ? c.tone?.(s) : null
                const className = [c.align === 'right' ? 'num' : '', i === 0 ? 'sticky' : '', tone ? `tone-${tone}` : '']
                  .filter(Boolean).join(' ')
                return (
                  <td key={c.id} className={className || undefined}>
                    {content ?? <span className="absent">{ABSENT}</span>}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
