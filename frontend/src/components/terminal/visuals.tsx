/**
 * Visuels des spécialistes (spec agent-visuals) : un composant SVG par type de visuel, nourri du visuel résolu par le
 * backend. Aucun code ni HTML venu du modèle n'est exécuté : la spécification ne choisit que des champs et des libellés,
 * rendus comme texte.
 */
import { useId, useState } from 'react'
import { ApiError, keepVisualTemplate } from '../../api'
import { monthTicks, niceTicks, paddedDomain } from '../../chart'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../../format'
import { VISUAL_KIND_LABELS, withCurrency } from '../../terminalLabels'
import type { AgentVisualCard, ResolvedVisual } from '../../terminalTypes'

const NBSP = ' '
const W = 640
const M = { top: 14, right: 16, bottom: 28, left: 56 }
const PLOT_W = W - M.left - M.right
/** Au-delà, les points d'un nuage ne sont plus étiquetés : l'infobulle et le tableau les nomment. */
const MAX_POINT_LABELS = 15

// --- Formats par champ -----------------------------------------------------------------------

type Format = 'pct' | 'multiple' | 'money' | 'count' | 'number'

const PCT_FIELDS = new Set([
  'dayChangePct', 'dividendYield', 'vol10', 'vol30', 'vol50', 'perf1m', 'perf3m', 'fromHigh52w', 'fromLow52w',
  'fromMa200', 'upsidePct', 'revenueGrowth', 'earningsGrowth', 'grossMargin', 'operatingMargin', 'profitMargin',
  'returnOnEquity', 'vsSma20', 'vsSma50', 'vsSma200', 'fromWindowHigh', 'aboveMa200', 'change1d', 'change1w',
  'change1m', 'changeYtd', 'change1y',
])
const MULTIPLE_FIELDS = new Set(['pe', 'forwardPe', 'peg', 'priceToBook', 'debtToEquity', 'beta', 'recommendationScore'])
const COUNT_FIELDS = new Set(['analystCount', 'count'])
const MONEY_FIELDS = new Set([
  'marketCapEur', 'Total Revenue', 'Gross Profit', 'Operating Income', 'Net Income', 'Total Assets',
  'Cash And Cash Equivalents', 'Total Debt', 'Stockholders Equity', 'Operating Cash Flow', 'Capital Expenditure',
  'Free Cash Flow', 'revenue', 'freeCashFlow', 'presentValue',
])

function fieldFormat(field: string): Format {
  if (PCT_FIELDS.has(field)) return 'pct'
  if (MULTIPLE_FIELDS.has(field)) return 'multiple'
  if (COUNT_FIELDS.has(field)) return 'count'
  if (MONEY_FIELDS.has(field)) return 'money'
  return 'number'
}

/** Montant compact : milliards (Md) ou millions (M) au-delà du million. */
function compactMoney(v: number): string | null {
  const a = Math.abs(v)
  if (a >= 1e9) return `${formatNumber(v / 1e9, 1)}${NBSP}Md`
  if (a >= 1e6) return `${formatNumber(v / 1e6, 1)}${NBSP}M`
  return formatNumber(v, 2)
}

function format(kind: Format, v: number | string | null | undefined, currency: string | null = null): string {
  if (v == null) return ABSENT
  if (typeof v === 'string') return v
  switch (kind) {
    case 'pct': return formatPercent(v, 1) ?? ABSENT
    case 'multiple': return formatNumber(v, 1) ?? ABSENT
    case 'count': return formatNumber(v, 0) ?? ABSENT
    case 'money': return withCurrency(compactMoney(v), currency) ?? ABSENT
    case 'number': return formatNumber(v, Math.abs(v) < 100 ? 2 : 0) ?? ABSENT
  }
}

/** Graduation d'axe : même format que les valeurs, sans devise. */
function tick(kind: Format, v: number): string {
  if (kind === 'pct') return `${formatNumber(v, Math.abs(v) < 10 && v % 1 !== 0 ? 1 : 0)}${NBSP}%`
  if (kind === 'money') return compactMoney(v) ?? ''
  return formatNumber(v, Math.abs(v) < 10 && v % 1 !== 0 ? 1 : 0) ?? ''
}

/** Format des valeurs d'une colonne : celui du champ de la série, ou de l'unique champ d'une ligne. */
function columnFormats(v: ResolvedVisual): Format[] {
  const s = v.spec
  if (s.kind === 'scatter') return [fieldFormat(s.x?.field ?? ''), fieldFormat(s.y?.field ?? '')]
  if (s.dataset === 'dcf') return v.columns.map(() => 'money')
  return s.series.map((e) => fieldFormat(e.field))
}

function categoryHeader(v: ResolvedVisual): string {
  switch (v.spec.dataset) {
    case 'breadth': return v.spec.view === 'sectors' ? 'Secteur' : 'Marché'
    case 'macro': return 'Indicateur'
    case 'financials': return 'Exercice'
    case 'dcf': return 'Année'
    default: return 'Valeur'
  }
}

// --- Échelles --------------------------------------------------------------------------------

/** Domaine et graduations d'un axe ; `zero` : l'axe part de 0 (barres, cascade). */
function axis(values: number[], zero = false): { lo: number; hi: number; ticks: number[] } {
  let min = Math.min(...values)
  let max = Math.max(...values)
  if (zero) {
    min = Math.min(0, min)
    max = Math.max(0, max)
    const pad = (max - min) * 0.05 || 1
    const lo = min < 0 ? min - pad : 0
    const hi = max > 0 ? max + pad : 0
    return { lo, hi, ticks: niceTicks(min, max, 5).filter((t) => t >= lo && t <= hi) }
  }
  const [lo, hi] = paddedDomain(min, max)
  return { lo, hi, ticks: niceTicks(min, max, 5) }
}

const scale = (lo: number, hi: number, from: number, to: number) => (v: number) =>
  from + ((v - lo) / (hi - lo || 1)) * (to - from)

function Legend({ labels }: { labels: string[] }) {
  if (labels.length < 2) return null
  return (
    <figcaption className="term-legend">
      {labels.map((label, i) => (
        <span key={label} className="term-legend-item">
          <span className={`term-swatch series-${i + 1}`} aria-hidden="true" />
          <span>{label}</span>
        </span>
      ))}
    </figcaption>
  )
}

// --- Ligne -----------------------------------------------------------------------------------

function LineVisual({ v, label }: { v: ResolvedVisual; label: string }) {
  const kind = fieldFormat(v.spec.series[0]?.field ?? '')
  const n = Math.max(...v.series.map((s) => s.points.length))
  const dates = v.series.find((s) => s.points.length === n)?.points.map((p) => p[0]) ?? []
  const values = v.series.flatMap((s) => s.points.map((p) => p[1]).filter((x): x is number => x != null))
  const refs = v.references.flatMap((r) => (r.to == null ? [r.value] : [r.value, r.to]))
  const { lo, hi, ticks } = axis([...values, ...refs])
  const H = 240
  const y = scale(lo, hi, H - M.bottom, M.top)
  const x = (i: number) => M.left + (i / Math.max(n - 1, 1)) * PLOT_W
  const path = (points: [string, number | null][]) => {
    const offset = n - points.length // séries alignées sur la dernière séance
    let d = ''
    let pen = false
    points.forEach(([, value], i) => {
      if (value == null) { pen = false; return }
      d += `${pen ? 'L' : 'M'}${x(i + offset).toFixed(1)},${y(value).toFixed(1)}`
      pen = true
    })
    return d
  }
  const months = monthTicks(dates)
  const shownMonths = months.length > 6 ? months.filter((_, i) => i % 2 === 0) : months
  return (
    <figure className="term-chart term-visual-chart">
      <svg viewBox={`0 0 ${W} ${H}`} className="term-chart-svg" role="img" aria-label={label}>
        <g className="grid">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={M.left} x2={W - M.right} y1={y(t)} y2={y(t)} />
              <text x={M.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{tick(kind, t)}</text>
            </g>
          ))}
          {shownMonths.map((m) => (
            <text key={m.index} x={x(m.index)} y={H - 8} textAnchor="middle">{m.label}</text>
          ))}
        </g>
        {v.references.map((r, i) => (r.to == null ? (
          <g key={i} className="ref">
            <line className="ref-line" x1={M.left} x2={W - M.right} y1={y(r.value)} y2={y(r.value)} />
            <text x={W - M.right - 4} y={y(r.value) - 4} textAnchor="end">{r.label} {tick(kind, r.value)}</text>
          </g>
        ) : (
          <g key={i} className="ref">
            <rect className="ref-zone" x={M.left} width={PLOT_W} y={y(Math.max(r.value, r.to))}
              height={Math.abs(y(r.value) - y(r.to))} />
            <text x={W - M.right - 4} y={y(Math.max(r.value, r.to)) + 12} textAnchor="end">{r.label}</text>
          </g>
        )))}
        {v.series.map((s, i) => (
          <path key={s.label} className={`line series-${i + 1}`} d={path(s.points)}>
            <title>{`${s.label} : ${format(kind, s.points.at(-1)?.[1])} au ${formatDate(s.points.at(-1)?.[0]) ?? ABSENT}`}</title>
          </path>
        ))}
      </svg>
      <Legend labels={v.series.map((s) => s.label)} />
    </figure>
  )
}

// --- Barres ----------------------------------------------------------------------------------

/** Connotation d'une barre : seulement si le modèle déclare un sens et n'a qu'une série (sinon l'identité prime). */
function barTone(v: ResolvedVisual, value: number, series: number): string {
  const sense = v.spec.sense
  if (!sense || v.columns.length > 1) return `series-${series + 1}`
  return (value >= 0) === (sense === 'higher_is_better') ? 'up' : 'down'
}

function BarVisual({ v, label }: { v: ResolvedVisual; label: string }) {
  const formats = columnFormats(v)
  const n = v.columns.length
  const barH = 10
  const rowH = n * barH + (n - 1) * 2 + 12
  const left = 140
  const values = v.rows.flatMap((r) => r.values.filter((x): x is number => typeof x === 'number'))
  const { lo, hi, ticks } = axis(values.length ? values : [0], true)
  const H = M.top + v.rows.length * rowH + 22
  const x = scale(lo, hi, left, W - M.right)
  return (
    <figure className="term-chart term-visual-chart">
      <svg viewBox={`0 0 ${W} ${H}`} className="term-chart-svg term-visual-bars" role="img" aria-label={label}>
        <g className="grid">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={M.top} y2={H - 20} />
              <text x={x(t)} y={H - 6} textAnchor="middle">{tick(formats[0], t)}</text>
            </g>
          ))}
        </g>
        <line className="baseline" x1={x(0)} x2={x(0)} y1={M.top} y2={H - 20} />
        {v.rows.map((r, i) => {
          const top = M.top + i * rowH + 6
          return (
            <g key={`${r.label}-${i}`}>
              <text className="category" x={left - 8} y={top + (n * barH + (n - 1) * 2) / 2} dy="0.32em" textAnchor="end">
                {r.label.length > 20 ? `${r.label.slice(0, 19)}…` : r.label}
              </text>
              {r.values.map((value, j) => (typeof value === 'number' ? (
                <rect key={j} className={`bar ${barTone(v, value, j)}`} x={Math.min(x(0), x(value))}
                  y={top + j * (barH + 2)} width={Math.max(Math.abs(x(value) - x(0)), 1)} height={barH} rx={2}>
                  <title>{`${r.label} · ${v.columns[j]} : ${format(formats[j], value, v.currency)}`}</title>
                </rect>
              ) : null))}
            </g>
          )
        })}
      </svg>
      <Legend labels={v.columns} />
    </figure>
  )
}

// --- Nuage de points -------------------------------------------------------------------------

function ScatterVisual({ v, label }: { v: ResolvedVisual; label: string }) {
  const [fx, fy] = columnFormats(v)
  const H = 280
  const bottom = 40
  const ax = axis([...v.points.map((p) => p.x), ...(v.quadrantX != null ? [v.quadrantX] : [])])
  const ay = axis([...v.points.map((p) => p.y), ...(v.quadrantY != null ? [v.quadrantY] : [])])
  const x = scale(ax.lo, ax.hi, M.left, W - M.right)
  const y = scale(ay.lo, ay.hi, H - bottom, M.top)
  const labels = v.spec.quadrants?.labels ?? []
  const corners = [
    { x: M.left + 6, y: M.top + 12, anchor: 'start' }, { x: W - M.right - 6, y: M.top + 12, anchor: 'end' },
    { x: M.left + 6, y: H - bottom - 6, anchor: 'start' }, { x: W - M.right - 6, y: H - bottom - 6, anchor: 'end' },
  ] as const
  return (
    <figure className="term-chart term-visual-chart">
      <svg viewBox={`0 0 ${W} ${H}`} className="term-chart-svg term-visual-scatter" role="img" aria-label={label}>
        <g className="grid">
          {ay.ticks.map((t) => (
            <g key={`y${t}`}>
              <line x1={M.left} x2={W - M.right} y1={y(t)} y2={y(t)} />
              <text x={M.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{tick(fy, t)}</text>
            </g>
          ))}
          {ax.ticks.map((t) => (
            <text key={`x${t}`} x={x(t)} y={H - bottom + 16} textAnchor="middle">{tick(fx, t)}</text>
          ))}
          <text className="axis-title" x={W - M.right} y={H - 6} textAnchor="end">{v.columns[0]} →</text>
          <text className="axis-title" x={M.left} y={M.top - 4} textAnchor="start">↑ {v.columns[1]}</text>
        </g>
        {v.quadrantX != null && <line className="quadrant" x1={x(v.quadrantX)} x2={x(v.quadrantX)} y1={M.top} y2={H - bottom} />}
        {v.quadrantY != null && <line className="quadrant" x1={M.left} x2={W - M.right} y1={y(v.quadrantY)} y2={y(v.quadrantY)} />}
        {labels.map((text, i) => (
          <text key={i} className="quadrant-label" x={corners[i].x} y={corners[i].y} textAnchor={corners[i].anchor}>{text}</text>
        ))}
        {v.points.map((p) => (
          <g key={p.label}>
            <circle className="dot" cx={x(p.x)} cy={y(p.y)} r={4.5}>
              <title>{`${p.label} : ${v.columns[0]} ${format(fx, p.x)}, ${v.columns[1]} ${format(fy, p.y)}`}</title>
            </circle>
            {v.points.length <= MAX_POINT_LABELS && (
              <text className="point-label" x={x(p.x) + 7} y={y(p.y)} dy="0.32em">{p.label}</text>
            )}
          </g>
        ))}
      </svg>
    </figure>
  )
}

// --- Cascade ---------------------------------------------------------------------------------

/** Libellé coupé en deux lignes au mot le plus proche du milieu. */
function twoLines(text: string): string[] {
  const words = text.split(' ')
  if (words.length < 2 || text.length <= 14) return [text]
  let best = 1
  words.forEach((_, i) => {
    if (i > 0 && Math.abs(words.slice(0, i).join(' ').length - text.length / 2)
      < Math.abs(words.slice(0, best).join(' ').length - text.length / 2)) best = i
  })
  return [words.slice(0, best).join(' '), words.slice(best).join(' ')]
}

function WaterfallVisual({ v, label }: { v: ResolvedVisual; label: string }) {
  const H = 260
  const bottom = 44
  // Une étape part du cumul précédent ; un total part de 0.
  const bars = v.steps.reduce<(ResolvedVisual['steps'][number] & { from: number; to: number })[]>((out, s) => {
    const from = s.total ? 0 : (out.at(-1)?.to ?? 0)
    return [...out, { ...s, from, to: s.total ? s.value : from + s.value }]
  }, [])
  const { lo, hi, ticks } = axis(bars.flatMap((b) => [b.from, b.to]), true)
  const y = scale(lo, hi, H - bottom, M.top + 12)
  const slot = PLOT_W / Math.max(bars.length, 1)
  const width = slot * 0.6
  return (
    <figure className="term-chart term-visual-chart">
      <svg viewBox={`0 0 ${W} ${H}`} className="term-chart-svg term-visual-bars" role="img" aria-label={label}>
        <g className="grid">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={M.left} x2={W - M.right} y1={y(t)} y2={y(t)} />
              <text x={M.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{tick('money', t)}</text>
            </g>
          ))}
        </g>
        {bars.map((b, i) => {
          const cx = M.left + slot * i + slot / 2
          const top = Math.min(y(b.from), y(b.to))
          return (
            <g key={b.label} className="step">
              <rect className={`bar ${b.total ? 'total' : b.value >= 0 ? 'up' : 'down'}`} x={cx - width / 2} y={top}
                width={width} height={Math.max(Math.abs(y(b.from) - y(b.to)), 1)} rx={2}>
                <title>{`${b.label} : ${format('money', b.value, v.currency)}`}</title>
              </rect>
              <text className="value" x={cx} y={top - 5} textAnchor="middle">{format('money', b.value)}</text>
              <text className="category" x={cx} y={H - bottom + 14} textAnchor="middle">
                {twoLines(b.label).map((line, k) => <tspan key={k} x={cx} dy={k === 0 ? 0 : 13}>{line}</tspan>)}
              </text>
            </g>
          )
        })}
      </svg>
    </figure>
  )
}

// --- Carte de chaleur ------------------------------------------------------------------------

function cellTone(v: ResolvedVisual, value: number | null): string {
  const ref = v.matrix?.reference
  if (value == null) return 'empty'
  if (ref == null || !v.spec.sense) return 'neutral'
  return (value >= ref) === (v.spec.sense === 'higher_is_better') ? 'up' : 'down'
}

/** Teinte maximale d'une case (|ρ| = 1), comme celle de la sensibilité du DCF. */
const MAX_TINT = 28

/**
 * Matrice de corrélation : pas de sens favorable, donc des couleurs d'identité (`--series-1` pour ρ > 0,
 * `--series-2` pour ρ < 0) teintées selon |ρ|, la valeur en chiffres tabulaires et un filet Texte 1 sur la diagonale.
 */
function DivergingHeatmap({ m, label }: { m: NonNullable<ResolvedVisual['matrix']>; label: string }) {
  const rows = m.rowLabels ?? []
  const columns = m.columnLabels ?? []
  const left = 84
  const top = 28
  const cellW = (W - left - M.right) / Math.max(columns.length, 1)
  const cellH = 30
  const H = top + rows.length * cellH + 8
  const fill = (value: number | null) => (value == null ? undefined
    : `color-mix(in srgb, var(${value >= 0 ? '--series-1' : '--series-2'}) ${Math.round(Math.min(Math.abs(value), 1) * MAX_TINT)}%, var(--panel))`)
  return (
    <figure className="term-chart term-visual-chart">
      <svg viewBox={`0 0 ${W} ${H}`} className="term-chart-svg term-visual-heatmap" role="img" aria-label={label}>
        <g className="grid">
          {columns.map((c, j) => (
            <text key={c} x={left + cellW * j + cellW / 2} y={top - 10} textAnchor="middle">{c}</text>
          ))}
          {rows.map((r, i) => (
            <text key={r} x={left - 10} y={top + cellH * i + cellH / 2} dy="0.32em" textAnchor="end">{r}</text>
          ))}
        </g>
        {m.values.map((row, i) => row.map((value, j) => (
          <g key={`${i}-${j}`}>
            <rect className={`cell${value == null ? ' empty' : ''}${i === j ? ' diagonal' : ''}`} style={{ fill: fill(value) }}
              x={left + cellW * j + 1} y={top + cellH * i + 1} width={cellW - 2} height={cellH - 2} rx={2}>
              <title>{`${rows[i]} / ${columns[j]} : ${value == null ? ABSENT : formatNumber(value, 2)}`}</title>
            </rect>
            <text className="cell-value" x={left + cellW * j + cellW / 2} y={top + cellH * i + cellH / 2} dy="0.32em"
              textAnchor="middle">{value == null ? ABSENT : formatNumber(value, 2)}</text>
          </g>
        )))}
      </svg>
      {m.caption && <figcaption className="micro">{m.caption}</figcaption>}
    </figure>
  )
}

function HeatmapVisual({ v, label }: { v: ResolvedVisual; label: string }) {
  const m = v.matrix
  if (!m) return null
  if (m.scale === 'diverging') return <DivergingHeatmap m={m} label={label} />
  const left = 96
  const top = 40
  const cellW = (W - left - M.right) / m.columns.length
  const cellH = 30
  const H = top + m.rows.length * cellH + 8
  const center = [Math.floor(m.rows.length / 2), Math.floor(m.columns.length / 2)]
  return (
    <figure className="term-chart term-visual-chart">
      <svg viewBox={`0 0 ${W} ${H}`} className="term-chart-svg term-visual-heatmap" role="img" aria-label={label}>
        <g className="grid">
          <text className="axis-title" x={left} y={12}>{m.columnLabel} →</text>
          <text className="axis-title" x={8} y={top - 8}>{m.rowLabel} ↓</text>
          {m.columns.map((c, j) => (
            <text key={c} x={left + cellW * j + cellW / 2} y={top - 8} textAnchor="middle">{formatNumber(c, 2)}</text>
          ))}
          {m.rows.map((r, i) => (
            <text key={r} x={left - 10} y={top + cellH * i + cellH / 2} dy="0.32em" textAnchor="end">{formatNumber(r, 1)}</text>
          ))}
        </g>
        {m.values.map((row, i) => row.map((value, j) => {
          const isCenter = i === center[0] && j === center[1]
          return (
            <g key={`${i}-${j}`}>
              <rect className={`cell ${cellTone(v, value)}${isCenter ? ' center' : ''}`} x={left + cellW * j + 1}
                y={top + cellH * i + 1} width={cellW - 2} height={cellH - 2} rx={2}>
                <title>{`${m.rowLabel} ${formatNumber(m.rows[i], 1)}, ${m.columnLabel} ${formatNumber(m.columns[j], 2)} : ${format('number', value)}`}</title>
              </rect>
              <text className="cell-value" x={left + cellW * j + cellW / 2} y={top + cellH * i + cellH / 2} dy="0.32em"
                textAnchor="middle">{value == null ? ABSENT : formatNumber(value, 2)}</text>
            </g>
          )
        }))}
      </svg>
      {m.reference != null && (
        <figcaption className="micro">Dernière clôture : {withCurrency(formatNumber(m.reference, 2), v.currency)}</figcaption>
      )}
    </figure>
  )
}

// --- Tableau des données ---------------------------------------------------------------------

interface Table {
  headers: string[]
  rows: string[][]
}

/** Valeurs du visuel en tableau : la vue « Voir les données », et le rendu du type `table`. */
function dataTable(v: ResolvedVisual): Table {
  const formats = columnFormats(v)
  switch (v.spec.kind) {
    case 'scatter':
      return {
        headers: [categoryHeader(v), ...v.columns],
        rows: v.points.map((p) => [p.label, format(formats[0], p.x), format(formats[1], p.y)]),
      }
    case 'line': {
      const kind = fieldFormat(v.spec.series[0]?.field ?? '')
      const n = Math.max(...v.series.map((s) => s.points.length))
      const longest = v.series.find((s) => s.points.length === n)
      return {
        headers: ['Date', ...v.series.map((s) => s.label)],
        rows: (longest?.points ?? []).map(([date], i) => [
          formatDate(date) ?? date,
          ...v.series.map((s) => format(kind, s.points[i - (n - s.points.length)]?.[1])),
        ]).reverse(),
      }
    }
    case 'waterfall':
      return { headers: ['Étape', 'Montant'], rows: v.steps.map((s) => [s.label, format('money', s.value, v.currency)]) }
    case 'heatmap': {
      const m = v.matrix
      if (!m) return { headers: [], rows: [] }
      if (m.scale === 'diverging') {
        const labels = m.rowLabels ?? []
        return {
          headers: ['', ...(m.columnLabels ?? [])],
          rows: m.values.map((row, i) => [labels[i] ?? '', ...row.map((x) => formatNumber(x, 2) ?? ABSENT)]),
        }
      }
      return {
        headers: [`${m.rowLabel} \\ ${m.columnLabel}`, ...m.columns.map((c) => formatNumber(c, 2) ?? '')],
        rows: m.values.map((row, i) => [formatNumber(m.rows[i], 1) ?? '', ...row.map((x) => format('number', x))]),
      }
    }
    default:
      return {
        headers: [categoryHeader(v), ...v.columns],
        rows: v.rows.map((r) => [r.label, ...r.values.map((x, j) => format(formats[j], x, v.currency))]),
      }
  }
}

function DataTable({ table, caption }: { table: Table; caption?: string }) {
  return (
    <div className="term-visual-table">
      <table className="term-table" aria-label={caption}>
        <thead>
          <tr>{table.headers.map((h, i) => <th key={i} scope="col" className={i > 0 ? 'num' : undefined}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {table.rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (j === 0
                ? <th key={j} scope="row">{cell}</th>
                : <td key={j} className="num">{cell}</td>))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// --- Carte ------------------------------------------------------------------------------------

/** Libellé accessible : type de visuel, titre et contenu en une phrase. */
function visualLabel(card: AgentVisualCard): string {
  const v = card.visual
  const kind = `${VISUAL_KIND_LABELS[v.spec.kind]} « ${card.title} »`
  switch (v.spec.kind) {
    case 'line': return `${kind} : ${v.series.map((s) => s.label).join(', ')}`
    case 'scatter': return `${kind} : ${v.points.length} valeurs, ${v.columns[0]} en abscisse, ${v.columns[1]} en ordonnée`
    case 'waterfall': return `${kind} : ${v.steps.map((s) => `${s.label} ${format('money', s.value, v.currency)}`).join(', ')}`
    case 'heatmap': return v.matrix?.scale === 'diverging'
      ? `${kind} : corrélations deux à deux de ${(v.matrix.rowLabels ?? []).join(', ')}`
      : `${kind} : ${v.matrix?.rowLabel} × ${v.matrix?.columnLabel}`
    default: return `${kind} : ${v.columns.join(', ')} pour ${v.rows.length} lignes`
  }
}

function shownCount(v: ResolvedVisual): number {
  return v.spec.kind === 'scatter' ? v.points.length : v.spec.kind === 'line' ? v.series.length : v.rows.length
}

function kpiText(kpi: ResolvedVisual['kpis'][number]): string {
  if (kpi.unit === '%') return formatPercent(kpi.value, 1, kpi.label === 'Potentiel') ?? ABSENT
  if (kpi.unit === 'pts') return kpi.value == null ? ABSENT : `${formatNumber(kpi.value, 1)}${NBSP}pts`
  return withCurrency(formatNumber(kpi.value, 2), kpi.unit) ?? ABSENT
}

/** Modèle créé à la volée : pastille « Nouveau modèle » et bouton pour le garder dans la bibliothèque. */
function KeepTemplate({ templateId }: { templateId: string }) {
  const [state, setState] = useState<'draft' | 'saving' | 'kept'>('draft')
  const [error, setError] = useState<string | null>(null)
  const keep = async () => {
    setState('saving')
    try {
      await keepVisualTemplate(templateId)
      setState('kept')
      setError(null)
    } catch (e) {
      setState('draft')
      setError(e instanceof ApiError && e.status === 404 ? 'Modèle introuvable : supprimé après 30 jours.' : (e as Error).message)
    }
  }
  return (
    <div className="term-visual-draft">
      <span className="term-new-pill">Nouveau modèle</span>
      <button type="button" className="term-visual-toggle" disabled={state !== 'draft'} onClick={() => void keep()}>
        {state === 'kept' ? 'Dans la bibliothèque' : 'Garder dans la bibliothèque'}
      </button>
      {error && <p className="screen-error micro" role="alert">{error}</p>}
    </div>
  )
}

export function AgentVisualView({ card }: { card: AgentVisualCard }) {
  const [open, setOpen] = useState(false)
  const tableId = useId()
  const v = card.visual
  const label = visualLabel(card)
  const table = dataTable(v)
  return (
    <div className="term-visual">
      {card.templateStatus === 'draft' && <KeepTemplate templateId={card.templateId} />}
      {v.kpis.length > 0 && (
        <dl className="term-facts term-visual-kpis">
          {v.kpis.map((k) => (
            <div key={k.label} className="fact"><dt>{k.label}</dt><dd className="num">{kpiText(k)}</dd></div>
          ))}
        </dl>
      )}
      {v.spec.kind === 'line' && <LineVisual v={v} label={label} />}
      {v.spec.kind === 'bar' && <BarVisual v={v} label={label} />}
      {v.spec.kind === 'scatter' && <ScatterVisual v={v} label={label} />}
      {v.spec.kind === 'waterfall' && <WaterfallVisual v={v} label={label} />}
      {v.spec.kind === 'heatmap' && <HeatmapVisual v={v} label={label} />}
      {v.spec.kind === 'table' && <DataTable table={table} caption={label} />}
      {v.total != null && (
        <p className="micro">{shownCount(v)} {v.spec.kind === 'line' ? 'séries' : 'valeurs'} sur {v.total}</p>
      )}
      {v.omitted.length > 0 && <p className="micro">Non représentées : {v.omitted.join(' ; ')}</p>}
      {v.notes.length > 0 && (
        <ul className="term-visual-notes micro">{v.notes.map((n) => <li key={n}>{n}</li>)}</ul>
      )}
      {v.spec.kind !== 'table' && (
        <>
          <button type="button" className="term-visual-toggle" aria-expanded={open} aria-controls={tableId}
            onClick={() => setOpen((o) => !o)}>
            {open ? 'Masquer les données' : 'Voir les données'}
          </button>
          <div id={tableId} hidden={!open}>
            {open && <DataTable table={table} caption={`Données : ${card.title}`} />}
          </div>
        </>
      )}
    </div>
  )
}
