/** Corps des cartes du catalogue GenUI « Option A » (spec ai-terminal) : formats et connotation de DESIGN.md. */
import type { ReactNode } from 'react'
import { periodChange, niceTicks, paddedDomain } from '../../chart'
import { betaTone, pegTone, peTone, upsideTone, type Tone } from '../../colorScale'
import { ABSENT, formatBillions, formatCap, formatDate, formatDateTime, formatNumber, formatPercent } from '../../format'
import { formatEconomyChange, formatEconomyValue, formatMarketChange, formatMarketLevel, formatPeriod } from '../../macroFormat'
import type { MetricId } from '../../api'
import { METRICS } from '../../screenerCatalog'
import type {
  BreadthItem, ConsensusCard, DropScreenCard, DropScreenRow, FinancialStatementsCard, FundamentalsRow, FundamentalsTableCard,
  KpiStripCard, MacroContextCard, MacroItem, MarketBreadthCard, MentorCritiqueCard, NewsImpactCard, PriceChartCard,
  RiskProfileCard, Stance, TableColumn, TechnicalRow, TechnicalSnapshotCard, TerminalCard, ThesisSynthesisCard, Trend,
} from '../../terminalTypes'
import { CONSENSUS_LABELS, ConsensusBar, SCORE_DECIMALS } from '../ConsensusCell'
import { DayChange } from '../DayChange'
import { formatKpi, PERIOD_LABELS, withCurrency } from '../../terminalLabels'
import { MAX_STRUCTURED, type RowSelection } from './structuring'

const NBSP = ' '

/** Valeur colorée selon l'échelle de connotation, ou « — » en Texte 3. */
function Toned({ text, tone }: { text: string | null; tone?: Tone | null }) {
  if (text == null) return <span className="absent">{ABSENT}</span>
  return <span className={tone ? `tone-${tone}` : undefined}>{text}</span>
}

function Change({ pct }: { pct: number | null }) {
  return pct == null ? <span className="absent">{ABSENT}</span> : <DayChange pct={pct} emphasize={false} />
}

// --- KpiStripCard ---------------------------------------------------------------------

const KPI_TONES: Record<string, (v: number | null) => Tone | null> = { 'P/E': peTone, PEG: pegTone, Upside: upsideTone }

export function KpiStrip({ card }: { card: KpiStripCard }) {
  return (
    <dl className="term-kpis">
      {card.items.map((k) => (
        <div key={k.label} className="term-kpi">
          <dt>{k.label}</dt>
          <dd className="num">
            {k.label === 'Jour' && k.value != null
              ? <DayChange pct={k.value} />
              : <Toned text={formatKpi(k)} tone={KPI_TONES[k.label]?.(k.value)} />}
          </dd>
        </div>
      ))}
    </dl>
  )
}

// --- Tableaux de valeurs (FundamentalsTableCard, DropScreenCard) ----------------------------

const METRIC_INFO = new Map(METRICS.map((info) => [info.id, info]))
const COMPACT_COLUMNS = 5

type StockRow = FundamentalsRow | DropScreenRow

/** En-tête d'une colonne : libellé court du catalogue du Screener, ou colonne propre à la carte. */
function columnHeader(id: TableColumn, period: DropScreenCard['period'] | null): string {
  switch (id) {
    case 'sector': return 'Secteur'
    case 'consensus': return 'Consensus'
    case 'perf': return `Perf. ${period === '1m' ? '1 m' : '3 m'}`
    case 'sectorMedian': return 'Médiane secteur'
    default: return METRIC_INFO.get(id)?.header ?? id
  }
}

function metricCell(id: MetricId, raw: number | null | undefined): ReactNode {
  const v = raw ?? null
  const info = METRIC_INFO.get(id)
  if (info == null) return <Toned text={formatNumber(v, 1)} />
  if (id === 'dayChangePct') return <Change pct={v} />
  if (info.unit === 'Md€') {
    const cap = formatCap(v, 'EUR')
    return <Toned text={cap && `${cap.number}${NBSP}${cap.unit}`} />
  }
  if (info.unit === '%') return <Toned text={formatPercent(v, info.decimals, info.signed)} tone={info.tone?.(v)} />
  return <Toned text={formatNumber(v, info.decimals)} tone={info.tone?.(v)} />
}

function columnCell(id: TableColumn, r: StockRow): ReactNode {
  switch (id) {
    case 'sector': return <Toned text={r.sector ?? null} />
    case 'consensus': return r.recommendationLabel
      ? <span className={`cons-pill cons-${r.recommendationLabel}`}>{CONSENSUS_LABELS[r.recommendationLabel]}</span>
      : <span className="absent">{ABSENT}</span>
    case 'perf': return <Change pct={'perf' in r ? r.perf : null} />
    case 'sectorMedian': return <Toned text={formatPercent('sectorMedian' in r ? r.sectorMedian : null, 1, true)} />
    default: return metricCell(id, r[id])
  }
}

/**
 * Tableau de valeurs : les colonnes sont celles de la carte, dans son ordre (l'utilisateur peut en ajouter ou en
 * retirer par une demande) ; en densité compacte, les cinq premières. Avec `selection`, une case à cocher par ligne
 * et « tout cocher » en tête (spec ai-terminal, « Sélection des valeurs d'un tableau »).
 */
function StockTable<R extends StockRow>({ rows, columns, density, period = null, rowClass, rowHeader, selection }: {
  rows: R[]
  columns: TableColumn[]
  density: TerminalCard['density']
  period?: DropScreenCard['period'] | null
  rowClass?: (r: R) => string | undefined
  rowHeader: (r: R) => ReactNode
  selection?: RowSelection
}) {
  const shown = density === 'compact' ? columns.slice(0, COMPACT_COLUMNS) : columns
  const checked = selection ? rows.filter((r) => selection.selected.has(r.ticker)).length : 0
  const full = checked >= MAX_STRUCTURED
  return (
    <div className="term-table-wrap">
      <table className="term-table">
        <thead>
          <tr>
            {selection && (
              <th scope="col" className="term-select">
                <input type="checkbox" aria-label="Tout cocher"
                  checked={checked > 0 && checked === Math.min(rows.length, MAX_STRUCTURED)}
                  onChange={(e) => selection.setAll(e.target.checked)} />
              </th>
            )}
            <th scope="col">Valeur</th>
            {shown.map((c) => <th key={c} scope="col" className="num">{columnHeader(c, period)}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.ticker} className={rowClass?.(r)}>
              {selection && (
                <td className="term-select">
                  <input type="checkbox" aria-label={`Cocher ${r.name} (${r.ticker})`}
                    checked={selection.selected.has(r.ticker)} disabled={full && !selection.selected.has(r.ticker)}
                    onChange={() => selection.toggle(r.ticker)} />
                </td>
              )}
              <th scope="row">{rowHeader(r)}</th>
              {shown.map((c) => <td key={c} className="num">{columnCell(c, r)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function FundamentalsTable({ card, selection }: { card: FundamentalsTableCard; selection?: RowSelection }) {
  return (
    <StockTable rows={card.rows} columns={card.columns} density={card.density} selection={selection} rowHeader={(r) => (
      <>
        <span className="term-company">{r.name}</span>
        <span className="micro">{r.ticker}</span>
      </>
    )} />
  )
}

// --- PriceChartCard -------------------------------------------------------------------

const CHART = { width: 640, height: 220, top: 12, right: 16, bottom: 12, left: 52 }

/** Une série : cours de clôture ; plusieurs : base 100 à la première séance, pour comparer les trajectoires. */
export function PriceChartView({ card }: { card: PriceChartCard }) {
  const rebased = card.series.length > 1
  const lines = card.series.map((s) => {
    const base = s.points[0]?.close || 1
    return { ...s, values: s.points.map((p) => (rebased ? (p.close / base) * 100 : p.close)), change: periodChange(s.points) }
  })
  const all = lines.flatMap((l) => l.values)
  const [lo, hi] = paddedDomain(Math.min(...all), Math.max(...all))
  const ticks = niceTicks(Math.min(...all), Math.max(...all), 5)
  const plotW = CHART.width - CHART.left - CHART.right
  const plotH = CHART.height - CHART.top - CHART.bottom
  const y = (v: number) => CHART.top + (1 - (v - lo) / (hi - lo || 1)) * plotH
  const path = (values: number[]) => values
    .map((v, i) => `${i === 0 ? 'M' : 'L'}${(CHART.left + (i / Math.max(values.length - 1, 1)) * plotW).toFixed(1)},${y(v).toFixed(1)}`)
    .join('')
  const single = lines.length === 1 ? lines[0] : null
  const direction = single && single.change != null ? (single.change >= 0 ? 'up' : 'down') : null
  const summary = lines.map((l) => `${l.ticker} : ${formatPercent(l.change, 1, true) ?? ABSENT}`).join(', ')

  return (
    <figure className="term-chart">
      <svg viewBox={`0 0 ${CHART.width} ${CHART.height}`} className={`term-chart-svg${direction ? ` ${direction}` : ''}`}
        role="img" aria-label={`Cours sur ${PERIOD_LABELS[card.period]}${rebased ? ', base 100' : ''} : ${summary}`}>
        <g className="grid">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={CHART.left} x2={CHART.width - CHART.right} y1={y(t)} y2={y(t)} />
              <text x={CHART.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{formatNumber(t, Math.abs(t) < 10 ? 1 : 0)}</text>
            </g>
          ))}
        </g>
        {lines.map((l, i) => <path key={l.ticker} className={`line series-${i + 1}`} d={path(l.values)} />)}
      </svg>
      <figcaption className="term-legend">
        {lines.map((l, i) => (
          <span key={l.ticker} className="term-legend-item">
            {rebased && <span className={`term-swatch series-${i + 1}`} aria-hidden="true" />}
            <span>{l.ticker}</span>
            <Change pct={l.change} />
            <span className="micro">{formatDate(l.points[0]?.date)} → {formatDate(l.points.at(-1)?.date)}</span>
          </span>
        ))}
        {rebased && <span className="micro">Base 100</span>}
      </figcaption>
    </figure>
  )
}

// --- ConsensusCard ----------------------------------------------------------------------

export function ConsensusView({ card }: { card: ConsensusCard }) {
  const range = card.targetRange
  const money = (v: number | null | undefined) => withCurrency(formatNumber(v, 2), card.currency)
  return (
    <div className="term-consensus">
      <p className="consensus">
        {card.breakdown && <ConsensusBar breakdown={card.breakdown} width={120} />}
        {card.recommendationLabel
          ? <span className={`consensus-label cons-pill cons-${card.recommendationLabel}`}>{CONSENSUS_LABELS[card.recommendationLabel]}</span>
          : <span className="absent">{ABSENT}</span>}
        {card.recommendationScore != null && <span className="num">{formatNumber(card.recommendationScore, SCORE_DECIMALS)}</span>}
        {card.analystCount != null && <span className="micro">{card.analystCount} analystes</span>}
      </p>
      <dl className="term-facts">
        <div className="fact"><dt>Clôture</dt><dd className="num"><Toned text={money(card.lastClose)} /></dd></div>
        <div className="fact"><dt>Objectif moyen</dt><dd className="num"><Toned text={money(range?.mean)} /></dd></div>
        {card.density !== 'compact' && (
          <>
            <div className="fact"><dt>Objectif bas</dt><dd className="num"><Toned text={money(range?.low)} /></dd></div>
            <div className="fact"><dt>Objectif médian</dt><dd className="num"><Toned text={money(range?.median)} /></dd></div>
            <div className="fact"><dt>Objectif haut</dt><dd className="num"><Toned text={money(range?.high)} /></dd></div>
          </>
        )}
        <div className="fact">
          <dt>Potentiel</dt>
          <dd className="num"><Toned text={formatPercent(card.upsidePct, 1, true)} tone={upsideTone(card.upsidePct)} /></dd>
        </div>
      </dl>
    </div>
  )
}

// --- FinancialStatementsCard -------------------------------------------------------------

const STATEMENTS: { id: FinancialStatementsCard['lines'][number]['statement']; label: string }[] = [
  { id: 'income', label: 'Compte de résultat' },
  { id: 'balance', label: 'Bilan' },
  { id: 'cashflow', label: 'Flux de trésorerie' },
]

/** Montants en milliards ; le BPA, par action, garde deux décimales. */
const statementValue = (line: string, v: number | null) =>
  line === 'Diluted EPS' ? formatNumber(v, 2) : formatBillions(v)

export function FinancialStatementsView({ card }: { card: FinancialStatementsCard }) {
  return (
    <div className="term-table-wrap">
      <table className="term-table">
        <caption className="micro">Montants en Md{card.currency ? `${NBSP}${card.currency}` : ''}, BPA par action</caption>
        <thead>
          <tr>
            <th scope="col">Exercice clos le</th>
            {card.periods.map((p) => <th key={p} scope="col" className="num">{formatDate(p)}</th>)}
          </tr>
        </thead>
        {STATEMENTS.map((s) => {
          const lines = card.lines.filter((l) => l.statement === s.id)
          if (lines.length === 0) return null
          return (
            <tbody key={s.id}>
              <tr className="term-group-row"><th scope="colgroup" colSpan={card.periods.length + 1}>{s.label}</th></tr>
              {lines.map((l) => (
                <tr key={l.line}>
                  <th scope="row">{l.label}</th>
                  {card.periods.map((p, i) => (
                    <td key={p} className="num"><Toned text={statementValue(l.line, l.values[i] ?? null)} /></td>
                  ))}
                </tr>
              ))}
            </tbody>
          )
        })}
      </table>
    </div>
  )
}

// --- MacroContextCard ----------------------------------------------------------------------

function macroLevel(item: MacroItem): string {
  if (item.kind === 'market') return formatMarketLevel(item.unit as 'price' | 'index' | 'rate' | 'spread', item.last)
  return formatEconomyValue({ frequency: item.frequency ?? 'monthly', unit: item.unit as 'percent' | 'thousands' | 'points' }, item.last)
}

function MacroChange({ item }: { item: MacroItem }) {
  if (item.kind === 'market') {
    return item.unit === 'price'
      ? <Change pct={item.change} />
      : <Toned text={item.change == null ? null : formatMarketChange(item.unit as 'index' | 'rate' | 'spread', item.change)} />
  }
  const s = { frequency: item.frequency ?? 'monthly', unit: item.unit as 'percent' | 'thousands' | 'points' }
  return <Toned text={item.change == null ? null : formatEconomyChange(s, item.change)} />
}

function macroDate(item: MacroItem): string {
  return item.kind === 'market' ? formatDate(item.period) ?? ABSENT : formatPeriod({ frequency: item.frequency ?? 'monthly' }, item.period)
}

export function MacroContextView({ card }: { card: MacroContextCard }) {
  const groups = [
    { kind: 'market' as const, label: 'Marchés', change: 'Var. 1 mois' },
    { kind: 'economy' as const, label: 'Économie', change: 'Écart' },
  ]
  return (
    <div className="term-table-wrap">
      <table className="term-table">
        {groups.map((g) => {
          const items = card.items.filter((i) => i.kind === g.kind)
          if (items.length === 0) return null
          return (
            <tbody key={g.kind}>
              <tr className="term-group-row">
                <th scope="colgroup">{g.label}</th>
                <th scope="col" className="num">Dernier</th>
                <th scope="col" className="num">{g.change}</th>
                <th scope="col" className="num">Date</th>
              </tr>
              {items.map((i) => (
                <tr key={i.id}>
                  <th scope="row">{i.label}</th>
                  <td className="num">{macroLevel(i)}</td>
                  <td className="num"><MacroChange item={i} /></td>
                  <td className="num micro">{macroDate(i)}</td>
                </tr>
              ))}
            </tbody>
          )
        })}
      </table>
    </div>
  )
}

// --- RiskProfileCard ------------------------------------------------------------------------

export function RiskProfileView({ card }: { card: RiskProfileCard }) {
  const compact = card.density === 'compact'
  return (
    <div className="term-table-wrap">
      <table className="term-table">
        <thead>
          <tr>
            <th scope="col">Valeur</th>
            <th scope="col" className="num">Vol. 30 j</th>
            <th scope="col" className="num">Vol. annualisée</th>
            <th scope="col" className="num">Drawdown max</th>
            <th scope="col" className="num">Perf. période</th>
            <th scope="col" className="num">Bêta</th>
            {!compact && <th scope="col" className="num">vs + haut 52 s.</th>}
            {!compact && <th scope="col" className="num">vs + bas 52 s.</th>}
          </tr>
        </thead>
        <tbody>
          {card.rows.map((r) => (
            <tr key={r.ticker}>
              <th scope="row">
                <span className="term-company">{r.ticker}</span>
                <span className="micro">{PERIOD_LABELS[r.period]} · {r.sessions} séances</span>
              </th>
              <td className="num"><Toned text={formatPercent(r.vol30, 1)} /></td>
              <td className="num"><Toned text={formatPercent(r.annualVol, 1)} /></td>
              <td className="num"><Toned text={formatPercent(r.maxDrawdown, 1, true)} /></td>
              <td className="num"><Change pct={r.periodReturn} /></td>
              <td className="num"><Toned text={formatNumber(r.beta, 2)} tone={betaTone(r.beta)} /></td>
              {!compact && <td className="num"><Toned text={formatPercent(r.fromHigh52w, 1, true)} /></td>}
              {!compact && <td className="num"><Toned text={formatPercent(r.fromLow52w, 1, true)} /></td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// --- DropScreenCard -------------------------------------------------------------------------

/** En-tête du screening : « 5 retenues sur 82 candidates » ; les vues plus anciennes gardent leur ancien libellé. */
function screenHeadline(card: DropScreenCard): string {
  if (card.selectedCount != null) {
    const n = card.selectedCount
    return `${n} retenue${n > 1 ? 's' : ''} sur ${card.matchCount} candidate${card.matchCount > 1 ? 's' : ''}`
  }
  const shown = card.rows.length < card.matchCount ? ` · ${card.rows.length} affichées` : ''
  const m = card.matchCount
  return `${m} valeur${m > 1 ? 's' : ''} sur ${card.scopeCount} répond${m > 1 ? 'ent' : ''} aux critères${shown}`
}

/** Résultats du screening : critères en clair, puis les valeurs retenues par le Financial Analyst. */
export function DropScreenView({ card, selection }: { card: DropScreenCard; selection?: RowSelection }) {
  return (
    <>
      <div className="term-screen-head">
        <p className="micro">{screenHeadline(card)}</p>
        <ul className="term-criteria micro">
          {card.criteria.map((c) => <li key={c}>{c}</li>)}
        </ul>
      </div>
      <StockTable rows={card.rows} columns={card.columns} density={card.density} period={card.period}
        selection={selection} rowClass={(r) => (r.inBasket ? 'is-basket' : undefined)}
        rowHeader={(r) => (
          <>
            <span className="term-company">{r.name}</span>
            <span className="micro">
              {r.ticker}
              {r.inBasket && <span className="term-basket-pill">Panier IA</span>}
            </span>
          </>
        )} />
    </>
  )
}

// --- MarketBreadthCard ----------------------------------------------------------------------

/** Largeur de marché : une ligne par marché, puis une par secteur ; médianes sur l'univers en cache. */
export function MarketBreadthView({ card }: { card: MarketBreadthCard }) {
  const groups = [
    { id: 'markets', label: 'Marchés', items: card.markets },
    { id: 'sectors', label: 'Secteurs', items: card.sectors },
  ]
  const row = (b: BreadthItem) => (
    <tr key={`${b.group}-${b.key}`}>
      <th scope="row">{b.label}</th>
      <td className="num">{b.count}</td>
      <td className="num"><Change pct={b.perf1m} /></td>
      <td className="num"><Change pct={b.perf3m} /></td>
      <td className="num"><Toned text={formatPercent(b.aboveMa200, 0)} /></td>
      <td className="num"><Toned text={formatNumber(b.forwardPe, 1)} tone={peTone(b.forwardPe)} /></td>
      <td className="num"><Toned text={formatPercent(b.vol30, 1)} /></td>
    </tr>
  )
  return (
    <div className="term-table-wrap">
      <table className="term-table">
        <caption className="micro">Médianes · part des valeurs au-dessus de leur moyenne 200 jours</caption>
        {groups.map((g) => g.items.length > 0 && (
          <tbody key={g.id}>
            <tr className="term-group-row">
              <th scope="colgroup">{g.label}</th>
              <th scope="col" className="num">Valeurs</th>
              <th scope="col" className="num">Perf. 1 m</th>
              <th scope="col" className="num">Perf. 3 m</th>
              <th scope="col" className="num">&gt; MM200</th>
              <th scope="col" className="num">P/E prév.</th>
              <th scope="col" className="num">Vol. 30 j</th>
            </tr>
            {g.items.map(row)}
          </tbody>
        ))}
      </table>
    </div>
  )
}

// --- TechnicalSnapshotCard --------------------------------------------------------------------

const TREND_LABELS: Record<Trend, string> = { up: '▲ Haussière', neutral: 'Neutre', down: '▼ Baissière' }
const TREND_PILL: Record<Trend, Stance> = { up: 'bullish', neutral: 'neutral', down: 'bearish' }

/** RSI : suracheté au-dessus de 70, survendu sous 30 ; neutre entre les deux. */
function rsiTone(v: number | null): Tone | null {
  if (v == null) return null
  return v > 70 ? 'bad' : v < 30 ? 'good' : null
}

function macdState(r: TechnicalRow): string | null {
  if (r.macdHist == null) return null
  const side = r.macdHist >= 0 ? 'Au-dessus du signal' : 'Sous le signal'
  return r.macdCrossDate ? `${side} depuis le ${formatDate(r.macdCrossDate)}` : side
}

function levelsText(values: number[], currency: string | null): string | null {
  return values.length === 0 ? null : withCurrency(values.map((v) => formatNumber(v, 2)).join(' · '), currency)
}

/** Indicateurs techniques par valeur, calculés sur les clôtures quotidiennes. */
export function TechnicalSnapshotView({ card }: { card: TechnicalSnapshotCard }) {
  const compact = card.density === 'compact'
  return (
    <div className="term-table-wrap">
      <table className="term-table">
        <caption className="micro">Clôtures quotidiennes sur {PERIOD_LABELS[card.period]} · écarts du cours aux moyennes mobiles</caption>
        <thead>
          <tr>
            <th scope="col">Valeur</th>
            <th scope="col">Tendance</th>
            <th scope="col" className="num">vs MM50</th>
            <th scope="col" className="num">vs MM200</th>
            <th scope="col" className="num">RSI 14</th>
            {!compact && <th scope="col">MACD</th>}
            <th scope="col" className="num">Supports</th>
            <th scope="col" className="num">Résistances</th>
            {!compact && <th scope="col" className="num">Range 52 s.</th>}
          </tr>
        </thead>
        <tbody>
          {card.rows.map((r) => (
            <tr key={r.ticker}>
              <th scope="row">
                <span className="term-company">{r.ticker}</span>
                <span className="micro">{withCurrency(formatNumber(r.lastClose, 2), r.currency) ?? ABSENT}</span>
              </th>
              <td><span className={`sentiment-pill ${TREND_PILL[r.trend]}`}>{TREND_LABELS[r.trend]}</span></td>
              <td className="num"><Toned text={formatPercent(r.vsSma50, 1, true)} /></td>
              <td className="num"><Toned text={formatPercent(r.vsSma200, 1, true)} /></td>
              <td className="num"><Toned text={formatNumber(r.rsi14, 0)} tone={rsiTone(r.rsi14)} /></td>
              {!compact && <td className="micro"><Toned text={macdState(r)} /></td>}
              <td className="num"><Toned text={levelsText(r.supports, r.currency)} /></td>
              <td className="num"><Toned text={levelsText(r.resistances, r.currency)} /></td>
              {!compact && <td className="num"><Toned text={formatPercent(r.range52w, 0)} /></td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// --- NewsImpactCard -------------------------------------------------------------------------

const SENTIMENT_LABELS = { bullish: '▲ Haussier', neutral: 'Neutre', bearish: '▼ Baissier' } as const

export function NewsImpactView({ card }: { card: NewsImpactCard }) {
  const items = card.density === 'compact' ? card.items.slice(0, 3) : card.items
  return (
    <ul className="term-news">
      {items.map((n) => (
        <li key={n.id}>
          <a className="news-title" href={n.url} target="_blank" rel="noreferrer">{n.title}</a>
          <p className="term-news-meta micro">
            <span className={`sentiment-pill ${n.sentiment}`}>{SENTIMENT_LABELS[n.sentiment]}</span>
            <span>P{n.importance}</span>
            {n.publisher && <span>{n.publisher}</span>}
            <span className="num">{formatDateTime(n.publishedAt)}</span>
            {n.relatedTickers.length > 0 && <span>{n.relatedTickers.join(' · ')}</span>}
          </p>
        </li>
      ))}
    </ul>
  )
}

// --- Cartes d'opinion -------------------------------------------------------------------------

const STANCE_LABELS: Record<Stance, string> = { bullish: '▲ Haussier', neutral: 'Neutre', bearish: '▼ Baissier' }

function Points({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null
  return (
    <>
      <h4 className="group-title">{title}</h4>
      <ul className="term-points">{items.map((p, i) => <li key={i}>{p}</li>)}</ul>
    </>
  )
}

export function ThesisSynthesisView({ card }: { card: ThesisSynthesisCard }) {
  return (
    <div className="term-opinion">
      <p className="term-headline">
        <span className={`sentiment-pill ${card.stance}`}>{STANCE_LABELS[card.stance]}</span>
        {card.headline}
      </p>
      {(card.sections ?? []).map((s) => <Points key={s.label} title={s.label} items={s.items} />)}
      <Points title="Arguments" items={card.points} />
      <Points title="Risques" items={card.risks} />
    </div>
  )
}

export function MentorCritiqueView({ card }: { card: MentorCritiqueCard }) {
  return (
    <div className="term-opinion">
      <p className="term-headline">{card.headline}</p>
      <Points title="Points forts" items={card.strengths} />
      <Points title="Biais à surveiller" items={card.biases} />
      <Points title="Critères d’invalidation" items={card.invalidationCriteria} />
      <h4 className="group-title">Rendement / risque</h4>
      <p className="term-risk-reward">{card.riskReward}</p>
    </div>
  )
}
