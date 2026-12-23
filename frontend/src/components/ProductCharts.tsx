import { useState, type ReactNode } from 'react'
import type { MonteCarloFigures, Roll, RolledBacktest } from '../api'
import { niceTicks } from '../chart'
import { formatDate, formatNumber, formatPercent } from '../format'
import type { ObservationRow } from '../terminalTypes'

/**
 * Graphiques du Monte Carlo (spec product-monte-carlo) : SVG à la largeur de leur carte, grille 1 px Filet, repères
 * en pointillé Texte 3. La perte est en Baisse ; le reste reste neutre.
 */
const W = 560
const H = 220
const PAD = { top: 32, right: 16, bottom: 26, left: 48 }
const plotW = W - PAD.left - PAD.right
const plotH = H - PAD.top - PAD.bottom

const pct = (v: number, decimals = 0) => formatPercent(v, decimals) ?? ''

function Frame({ label, children }: { label: string; children: ReactNode }) {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="term-chart-svg product-chart" role="img" aria-label={label}>
      {children}
    </svg>
  )
}

/** Échelle linéaire d'une plage vers des pixels. */
const scale = (lo: number, hi: number, from: number, to: number) => (v: number) => from + ((v - lo) / (hi - lo || 1)) * (to - from)

function YGrid({ ticks, y, format }: { ticks: number[]; y: (v: number) => number; format: (v: number) => string }) {
  return (
    <>
      {ticks.map((t) => (
        <g key={t} className="grid">
          <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} />
          <text x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{format(t)}</text>
        </g>
      ))}
    </>
  )
}

/** Repère vertical libellé en tête (nominal, quantiles, durée de vie espérée). */
function Marker({ x, label, className, row = 0 }: { x: number; label: string; className: string; row?: number }) {
  return (
    <g className={`ref chart-marker ${className}`} data-marker={label}>
      <line className="ref-line" x1={x} x2={x} y1={PAD.top} y2={PAD.top + plotH} />
      <text x={x} y={PAD.top - 6 - row * 11} textAnchor="middle">{label}</text>
    </g>
  )
}

/** Libellés de repères sur deux rangées : un libellé trop proche du précédent monte d'une rangée. */
function staggered(marks: [string, number][]): [string, number, number][] {
  const sorted = [...marks].sort((a, b) => a[1] - b[1])
  let previous = -Infinity
  let row = 0
  return sorted.map(([label, x]) => {
    row = x - previous < 44 ? 1 - row : 0
    previous = x
    return [label, x, row]
  })
}

/** Mesure au pair (coupon par défaut) cumulée après chaque bloc de 5 000 trajectoires. */
export function ConvergenceChart({ points, measure = 'coupon au pair' }: {
  points: MonteCarloFigures['convergence']; measure?: string
}) {
  const known = points.filter((p): p is { paths: number; fairCouponPct: number } => p.fairCouponPct != null)
  if (known.length === 0) return <p className="micro">Aucun{measure.startsWith('coupon') ? '' : 'e'} {measure} à tracer.</p>
  const values = known.map((p) => p.fairCouponPct)
  const ticks = niceTicks(Math.min(...values), Math.max(...values), 4)
  const lo = Math.min(ticks[0], ...values)
  const hi = Math.max(ticks[ticks.length - 1], ...values)
  const y = scale(lo, hi, PAD.top + plotH, PAD.top)
  const x = (i: number) => (known.length === 1 ? PAD.left + plotW / 2 : PAD.left + 12 + (i / (known.length - 1)) * (plotW - 24))
  const d = known.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.fairCouponPct).toFixed(1)}`).join('')
  const last = known[known.length - 1]
  return (
    <Frame label={`Convergence ${measure.startsWith('coupon') ? 'du' : 'de la'} ${measure} : ${pct(last.fairCouponPct, 2)} après ${formatNumber(last.paths, 0)} trajectoires`}>
      <YGrid ticks={ticks} y={y} format={(t) => pct(t, 1)} />
      <path className="line convergence-line" d={d} />
      {known.map((p, i) => (
        <g key={p.paths}>
          <circle className="convergence-point" cx={x(i)} cy={y(p.fairCouponPct)} r={3} />
          <text className="category" x={x(i)} y={H - 8} textAnchor="middle">{formatNumber(p.paths, 0)}</text>
        </g>
      ))}
      <text className="value" x={x(known.length - 1)} y={y(last.fairCouponPct) - 8} textAnchor="end">{pct(last.fairCouponPct, 2)}</text>
    </Frame>
  )
}

/** Histogramme du total remboursé, par classes de 5 points ; nominal et quantiles en repères. */
export function RepaymentHistogram({ bins, p10, p50, p90 }: {
  bins: MonteCarloFigures['histogram']; p10: number; p50: number; p90: number
}) {
  if (bins.length === 0) return null
  const lo = Math.min(bins[0].low, 95)
  const hi = Math.max(bins[bins.length - 1].high, 105)
  const top = Math.max(...bins.map((b) => b.probability))
  const ticks = niceTicks(0, top, 4).filter((t) => t >= 0)
  const yHi = Math.max(top, ticks[ticks.length - 1])
  const x = scale(lo, hi, PAD.left, PAD.left + plotW)
  const y = scale(0, yHi, PAD.top + plotH, PAD.top)
  const xTicks = niceTicks(lo, hi, 7).filter((t) => t >= lo && t <= hi)
  return (
    <Frame label={`Distribution du total remboursé : P10 ${pct(p10)}, P50 ${pct(p50)}, P90 ${pct(p90)} du nominal`}>
      <YGrid ticks={ticks} y={y} format={(t) => pct(t)} />
      {bins.map((b) => (
        <rect key={b.low} className={`hist-bar${b.high <= 100 ? ' is-loss' : ''}`} x={x(b.low) + 0.5}
          width={Math.max(1, x(b.high) - x(b.low) - 1)} y={y(b.probability)} height={PAD.top + plotH - y(b.probability)} />
      ))}
      <line className="baseline" x1={PAD.left} x2={PAD.left + plotW} y1={PAD.top + plotH} y2={PAD.top + plotH} />
      {xTicks.map((t) => <text key={t} className="category" x={x(t)} y={H - 8} textAnchor="middle">{t}</text>)}
      {staggered([['Nominal', x(100)], ['P10', x(p10)], ['P50', x(p50)], ['P90', x(p90)]]).map(([l, px, row]) => (
        <Marker key={l} x={px} label={l} row={row} className={l === 'Nominal' ? 'is-nominal' : 'is-quantile'} />
      ))}
    </Frame>
  )
}

/** Probabilité que le produit s'arrête à chaque observation ; durée de vie espérée en repère. */
export function LifeChart({ bars, expectedLifeYears, maturityMonths }: {
  bars: MonteCarloFigures['life']; expectedLifeYears: number; maturityMonths: number
}) {
  const top = Math.max(...bars.map((b) => b.probability), 1)
  const ticks = niceTicks(0, top, 4).filter((t) => t >= 0)
  const yHi = Math.max(top, ticks[ticks.length - 1])
  const x = scale(0, maturityMonths, PAD.left, PAD.left + plotW)
  const y = scale(0, yHi, PAD.top + plotH, PAD.top)
  const width = Math.max(2, Math.min(28, (plotW / bars.length) * 0.6))
  const every = Math.ceil(bars.length / 12)
  return (
    <Frame label={`Distribution de la durée de vie : ${bars.length} dates d'arrêt possibles`}>
      <YGrid ticks={ticks} y={y} format={(t) => pct(t)} />
      {bars.map((b, i) => (
        <rect key={b.index} className={`life-bar${i === bars.length - 1 ? ' is-maturity' : ''}`} x={x(b.month) - width / 2} width={width} y={y(b.probability)}
          height={PAD.top + plotH - y(b.probability)} />
      ))}
      <line className="baseline" x1={PAD.left} x2={PAD.left + plotW} y1={PAD.top + plotH} y2={PAD.top + plotH} />
      {bars.filter((_, i) => (bars.length - 1 - i) % every === 0).map((b) => (
        <text key={b.index} className="category" x={x(b.month)} y={H - 8} textAnchor="middle">{b.month}</text>
      ))}
      <Marker x={x(expectedLifeYears * 12)} label="Durée espérée" className="is-life" />
    </Frame>
  )
}

/** Échantillon de trajectoires du panier, chacune arrêtée à sa fin de vie, et les barrières du produit. */
export function PathsChart({ sample, months, callBarriers, couponBarrier, protection }: {
  sample: number[][]; months: number[]; callBarriers: (number | null)[]; couponBarrier: number | null
  protection: number | null
}) {
  const levels = sample.flat().sort((a, b) => a - b)
  const quantile = (q: number) => levels[Math.min(levels.length - 1, Math.floor(q * levels.length))] ?? 100
  const marks = [100, ...callBarriers.filter((v): v is number => v != null), couponBarrier, protection]
    .filter((v): v is number => v != null)
  // Plage : 1 % à 99 % des niveaux, barrières comprises ; les extrêmes sortent du cadre.
  const ticks = niceTicks(Math.min(quantile(0.01), ...marks), Math.max(quantile(0.99), ...marks), 5)
  const lo = ticks[0]
  const hi = ticks[ticks.length - 1]
  const maturity = months[months.length - 1]
  const x = scale(0, maturity, PAD.left, PAD.left + plotW)
  const y = scale(lo, hi, PAD.top + plotH, PAD.top)
  const line = (points: number[]) => [100, ...points]
    .map((v, k) => `${k ? 'L' : 'M'}${x(k ? months[k - 1] : 0).toFixed(1)},${y(v).toFixed(1)}`).join('')
  // Barrière de rappel en marches : chaque niveau tient jusqu'à sa date d'observation.
  let call = ''
  callBarriers.forEach((b, k) => {
    if (b == null) return
    const from = k ? months[k - 1] : 0
    call += `M${x(from).toFixed(1)},${y(b).toFixed(1)}L${x(months[k]).toFixed(1)},${y(b).toFixed(1)}`
  })
  // Issue d'une trajectoire : rappelée avant l'échéance, puis à l'échéance au-dessus ou sous la protection.
  const outcome = (p: number[]) => (p.length < months.length ? 'recalled' : protection != null && p[p.length - 1] < protection ? 'loss' : 'protected')
  const label = (v: number, text: string, className: string) => (
    <text className={`barrier-label ${className}`} x={PAD.left + plotW} y={y(v) - 4} textAnchor="end">{text}</text>
  )
  return (
    <Frame label={`${sample.length} trajectoires du panier face aux barrières`}>
      <defs>
        <clipPath id="paths-clip"><rect x={PAD.left} y={PAD.top} width={plotW} height={plotH} /></clipPath>
      </defs>
      <YGrid ticks={ticks} y={y} format={(t) => pct(t)} />
      <g clipPath="url(#paths-clip)">
        {sample.map((p, i) => <path key={i} className={`path-line is-${outcome(p)}`} d={line(p)} />)}
      </g>
      {call && <path className="barrier barrier-call" d={call} />}
      {couponBarrier != null && (
        <line className="barrier barrier-coupon" x1={PAD.left} x2={PAD.left + plotW} y1={y(couponBarrier)} y2={y(couponBarrier)} />
      )}
      {protection != null && (
        <line className="barrier barrier-protection" x1={PAD.left} x2={PAD.left + plotW} y1={y(protection)} y2={y(protection)} />
      )}
      {callBarriers[0] != null && label(callBarriers[0], 'Rappel', 'is-call')}
      {couponBarrier != null && couponBarrier !== callBarriers[0] && label(couponBarrier, 'Coupon', 'is-coupon')}
      {protection != null && label(protection, 'Protection', 'is-protection')}
      {[0, ...months.filter((_, i) => (months.length - 1 - i) % Math.ceil(months.length / 8) === 0)].map((m) => (
        <text key={m} className="category" x={x(m)} y={H - 8} textAnchor="middle">{m}</text>
      ))}
    </Frame>
  )
}

/**
 * Échéancier des probabilités, du Diagnostic et du sous-onglet Produit (spec product-diagnosis) : à chaque observation, la probabilité de rappel
 * (Rappel) et celle de coupon (Coupon), côte à côte sur un axe de 0 à 100 %. À l'échéance, la barre de rappel est
 * celle d'y arriver, évidée. Au survol d'une observation, ses barrières et ses deux probabilités.
 */
const barrier = (v: number | null) => (v == null ? '—' : pct(v, Number.isInteger(v) ? 0 : 1))
const S = { w: 880, h: 230, top: 16, right: 12, bottom: 26, left: 44 }

export function ScheduleChart({ rows, phoenix }: { rows: ObservationRow[]; phoenix: boolean }) {
  const [hover, setHover] = useState<number | null>(null)
  if (rows.length === 0) return null
  const plotW = S.w - S.left - S.right
  const plotH = S.h - S.top - S.bottom
  const base = S.top + plotH
  const y = scale(0, 100, base, S.top)
  const band = plotW / rows.length
  const bar = Math.max(1, Math.min(16, band * 0.34))
  const gap = band > 8 ? 2 : 0
  const center = (i: number) => S.left + band * (i + 0.5)
  const every = Math.ceil(rows.length / 12)
  const h = (v: number | null) => (v == null ? 0 : base - y(v))
  const shown = hover != null ? rows[hover] : null
  const maturity = rows[rows.length - 1]
  return (
    <div className="schedule-chart" onMouseLeave={() => setHover(null)}>
      <p className="micro schedule-legend">
        <span><span className="schedule-swatch is-recall" />Rappel à la date</span>
        <span><span className="schedule-swatch is-coupon" />Coupon versé</span>
        <span><span className="schedule-swatch is-maturity" />Arrivée à l’échéance</span>
      </p>
      <svg viewBox={`0 0 ${S.w} ${S.h}`} className="term-chart-svg product-chart" role="img"
        aria-label={`Probabilités de rappel et de coupon à chacune des ${rows.length} observations`}>
        {[0, 25, 50, 75, 100].map((t) => (
          <g key={t} className="grid">
            <line x1={S.left} x2={S.w - S.right} y1={y(t)} y2={y(t)} />
            <text x={S.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{pct(t)}</text>
          </g>
        ))}
        {rows.map((r, i) => (
          <g key={r.index} className={hover != null && hover !== i ? 'is-dimmed' : undefined}>
            <rect className={`sched-bar sched-recall${r.maturity ? ' is-maturity' : ''}`} x={center(i) - bar - gap / 2}
              width={bar} y={base - h(r.recallProbability)} height={h(r.recallProbability)} />
            <rect className="sched-bar sched-coupon" x={center(i) + gap / 2} width={bar}
              y={base - h(r.couponProbability)} height={h(r.couponProbability)} />
          </g>
        ))}
        <line className="baseline" x1={S.left} x2={S.w - S.right} y1={base} y2={base} />
        {rows.filter((_, i) => (rows.length - 1 - i) % every === 0).map((r) => (
          <text key={r.index} className="category" x={center(rows.indexOf(r))} y={S.h - 8} textAnchor="middle">{r.month}</text>
        ))}
        {maturity.maturity && maturity.recallProbability != null && (
          <text className="value" x={center(rows.length - 1) - gap / 2 - bar / 2} y={base - h(maturity.recallProbability) - 6}
            textAnchor="end">{pct(maturity.recallProbability, 1)}</text>
        )}
        {rows.map((r, i) => (
          <rect key={r.index} className="sched-hit" x={S.left + band * i} width={band} y={S.top} height={plotH}
            onMouseEnter={() => setHover(i)} />
        ))}
      </svg>
      {shown && hover != null && (
        <div className="schedule-tooltip" role="status"
          style={{ left: `${(center(hover) / S.w) * 100}%`, transform: `translateX(${hover > rows.length / 2 ? '-100%' : '0'})` }}>
          <p className="schedule-tooltip-head">{shown.maturity ? 'Échéance' : `Observation ${shown.index}`} · mois {shown.month}</p>
          {!shown.maturity && (
            <p className="micro">
              Barrière de rappel {barrier(shown.autocallBarrierPct)}
              {phoenix && shown.couponBarrierPct != null && ` · de coupon ${barrier(shown.couponBarrierPct)}`}
            </p>
          )}
          <p><span className="schedule-swatch is-recall" />{shown.maturity ? 'Arrivée à l’échéance' : 'Rappel'}
            <span className="num">{pct(shown.recallProbability ?? 0, 1)}</span></p>
          <p><span className="schedule-swatch is-coupon" />Coupon<span className="num">{pct(shown.couponProbability ?? 0, 1)}</span></p>
        </div>
      )}
    </div>
  )
}

/**
 * Backtest roulé (spec product-backtest) : valeur du produit roulé en paliers aux dates de paiement, face au panier
 * équipondéré détenu (ligne quotidienne), base 100 ; un point par fin de roll, coloré selon son issue.
 */
const V = { w: 880, h: 260, top: 16, right: 16, bottom: 26, left: 48 }

/** Nom court d'une crise, au-dessus de sa bande. */
const CRISIS_SHORT: Record<string, string> = {
  'Crise financière': 'Crise 2008', 'Crise de la dette européenne': 'Dette euro', 'Covid-19': 'Covid',
  'Inflation et hausse des taux': 'Taux 2022',
}

export function ValueChart({ product, basket, rolls, crises }: {
  product: RolledBacktest['productCurve']; basket: RolledBacktest['basketCurve']; rolls: Roll[]
  crises: RolledBacktest['crises']
}) {
  const time = (d: string) => Date.parse(d)
  const t0 = time(basket[0].date)
  const t1 = time(basket[basket.length - 1].date)
  const values = [...product.map((p) => p.value), ...basket.map((p) => p.value), 100]
  // Échelle logarithmique : sur 20 ans, le panier peut finir à 1 800 et le produit à 160 ; un écart en % se lit pareil
  // à toute hauteur. Graduations 1-2-5 sur une large plage, linéaires sinon.
  const lo = Math.min(...values) * 0.95
  const hi = Math.max(...values) * 1.05
  const ticks = (hi / lo < 4 ? niceTicks(lo, hi, 5)
    : [1, 2, 5].flatMap((m) => Array.from({ length: 6 }, (_, k) => m * 10 ** k)).sort((a, b) => a - b))
    .filter((t) => t >= lo && t <= hi)
  const x = scale(t0, t1, V.left, V.w - V.right)
  const logY = scale(Math.log(lo), Math.log(hi), V.h - V.bottom, V.top)
  const y = (v: number) => logY(Math.log(v))
  const steps = product.map((p, i) => `${i ? `H${x(time(p.date)).toFixed(1)}V` : `M${x(time(p.date)).toFixed(1)},`}${y(p.value).toFixed(1)}`).join('')
  const line = basket.map((p, i) => `${i ? 'L' : 'M'}${x(time(p.date)).toFixed(1)},${y(p.value).toFixed(1)}`).join('')
  const ends = rolls.filter((r): r is Roll & { end: string; value: number } => r.end != null && r.value != null)
  const first = new Date(t0).getUTCFullYear()
  const years = Array.from({ length: new Date(t1).getUTCFullYear() - first }, (_, i) => first + i + 1)
  const every = Math.ceil(years.length / 10)
  const last = product[product.length - 1]
  return (
    <svg viewBox={`0 0 ${V.w} ${V.h}`} className="term-chart-svg product-chart value-chart" role="img"
      aria-label={`Valeur du produit roulé, ${formatNumber(last.value, 1)} à la fin, face au panier détenu, `
        + `${formatNumber(basket[basket.length - 1].value, 1)} ; ${ends.length} rolls terminés`}>
      {ticks.map((t) => (
        <g key={t} className="grid">
          <line x1={V.left} x2={V.w - V.right} y1={y(t)} y2={y(t)} />
          <text x={V.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{formatNumber(t, 0)}</text>
        </g>
      ))}
      {years.filter((_, i) => (years.length - 1 - i) % every === 0).map((yr) => (
        <text key={yr} className="category" x={x(Date.UTC(yr, 0, 1))} y={V.h - 8} textAnchor="middle">{yr}</text>
      ))}
      {crises.map((c) => (
        <g key={c.name} className="crisis-band">
          <rect x={x(time(c.start))} y={V.top} width={Math.max(x(time(c.end)) - x(time(c.start)), 2)} height={V.h - V.top - V.bottom}>
            <title>{`${c.name}, du ${formatDate(c.start)} au ${formatDate(c.end)}`}</title>
          </rect>
          <text x={(x(time(c.start)) + x(time(c.end))) / 2} y={V.top - 4} textAnchor="middle">{CRISIS_SHORT[c.name] ?? c.name}</text>
        </g>
      ))}
      <line className="payoff-nominal" x1={V.left} x2={V.w - V.right} y1={y(100)} y2={y(100)} />
      <path className="line value-basket" d={line} />
      <path className="line value-product" d={steps} />
      {ends.map((r) => (
        <circle key={r.launch} className={`value-end outcome-${r.outcome}`} cx={x(time(r.end))} cy={y(r.value)} r={3.5}>
          <title>{`Lancé le ${formatDate(r.launch)}, fin le ${formatDate(r.end)} : ${pct(r.totalPct ?? 0, 1)}`}</title>
        </circle>
      ))}
    </svg>
  )
}
