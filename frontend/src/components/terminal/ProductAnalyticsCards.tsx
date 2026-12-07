/** Analyses d'un produit structuré (spec product-analytics) : backtest sur l'historique réel du panier, grille du
 * coupon au pair par barrière et maturité, sensibilités aux paramètres de marché. Chiffres calculés par Python ; le
 * backtest porte ses propres mises en garde, la grille et les sensibilités la mention de simulation indicative. */
import { useState, type PointerEvent } from 'react'
import { niceTicks } from '../../chart'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../../format'
import type {
  BacktestCard, BacktestOutcome, BacktestPoint, PricingGridCard, ProductMeasure, SensitivityCard,
} from '../../terminalTypes'

const NBSP = ' '
const MAX_TINT = 28  // même plafond que la matrice de corrélation

const pct = (v: number | null | undefined, decimals = 1) => formatPercent(v, decimals) ?? ABSENT
const years = (v: number) => `${formatNumber(v, 1)}${NBSP}an${v >= 2 ? 's' : ''}`
/** Écart en points, signé ; « — » s'il manque. */
const points = (v: number | null) => (v == null ? ABSENT : `${formatNumber(v, 1, true)}${NBSP}pt`)

function maturity(months: number): string {
  if (months % 12) return `${months}${NBSP}mois`
  const n = months / 12
  return `${n}${NBSP}an${n > 1 ? 's' : ''}`
}

const fairLabel = (m: ProductMeasure) => (m === 'participation' ? 'Participation au pair' : 'Coupon au pair')

function Disclaimer({ text }: { text: string }) {
  return <p className="term-disclaimer micro">{text}</p>
}

// --- Backtest ------------------------------------------------------------------------------

const OUTCOME_LABELS: Record<BacktestOutcome, string> = {
  called: 'Rappelé', matured: 'Échu sans perte', loss: 'Échu avec perte',
}

const STRIP = { width: 640, height: 220, top: 12, right: 16, bottom: 26, left: 48 }

/** Frise des lancements : un point par date, total remboursé en ordonnée, couleur selon l'issue. */
function LaunchStrip({ pts }: { pts: BacktestPoint[] }) {
  const [active, setActive] = useState<number | null>(null)
  const times = pts.map((p) => Date.parse(p.launch))
  const t0 = times[0]
  const t1 = times.at(-1) ?? t0
  const totals = pts.map((p) => p.totalPct)
  const ticks = niceTicks(Math.min(0, ...totals), Math.max(120, ...totals), 5)
  const lo = Math.min(ticks[0] ?? 0, ...totals)
  const hi = Math.max(ticks.at(-1) ?? 120, ...totals)
  const plotW = STRIP.width - STRIP.left - STRIP.right
  const plotH = STRIP.height - STRIP.top - STRIP.bottom
  const x = (t: number) => STRIP.left + ((t - t0) / (t1 - t0 || 1)) * plotW
  const y = (v: number) => STRIP.top + (1 - (v - lo) / (hi - lo || 1)) * plotH
  // Repères d'années : le 1er janvier de chaque année couverte, un sur deux au-delà de dix ans.
  const first = new Date(t0).getUTCFullYear() + 1
  const last = new Date(t1).getUTCFullYear()
  const step = last - first > 10 ? 2 : 1
  const yearTicks: number[] = []
  for (let yr = first; yr <= last; yr += step) yearTicks.push(yr)
  const onPointerMove = (e: PointerEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const t = t0 + (((e.clientX - rect.left) / rect.width) * STRIP.width - STRIP.left) / plotW * (t1 - t0)
    let best = 0
    times.forEach((ti, i) => { if (Math.abs(ti - t) < Math.abs(times[best] - t)) best = i })
    setActive(best)
  }
  const hovered = active == null ? null : pts[active]
  const counts = (o: BacktestOutcome) => pts.filter((p) => p.outcome === o).length
  return (
    <figure className="term-chart term-backtest-strip">
      <div className="term-strip-plot">
        <svg viewBox={`0 0 ${STRIP.width} ${STRIP.height}`} className="term-chart-svg" role="img"
          aria-label={`Total remboursé par date de lancement, ${pts.length} lancements : ${counts('called')} rappelés, `
            + `${counts('matured')} échus sans perte, ${counts('loss')} échus avec perte`}
          onPointerMove={onPointerMove} onPointerLeave={() => setActive(null)}>
          <g className="grid">
            {ticks.map((t) => (
              <g key={t}>
                <line x1={STRIP.left} x2={STRIP.width - STRIP.right} y1={y(t)} y2={y(t)} />
                <text x={STRIP.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{formatNumber(t, 0)}{NBSP}%</text>
              </g>
            ))}
            {yearTicks.map((yr) => (
              <text key={yr} x={x(Date.UTC(yr, 0, 1))} y={STRIP.height - 8} textAnchor="middle">{yr}</text>
            ))}
          </g>
          <line className="payoff-nominal" x1={STRIP.left} x2={STRIP.width - STRIP.right} y1={y(100)} y2={y(100)} />
          {pts.map((p, i) => (
            <circle key={p.launch} className={`strip-dot outcome-${p.outcome}`} cx={x(times[i])} cy={y(p.totalPct)} r={1.5} />
          ))}
          {hovered && (
            <circle className={`strip-active outcome-${hovered.outcome}`} cx={x(times[active!])} cy={y(hovered.totalPct)} r={4} />
          )}
        </svg>
        {hovered && (
          <div className="tooltip chart-tooltip term-strip-tooltip" role="status"
            style={{ left: `${Math.min((x(times[active!]) / STRIP.width) * 100, 70)}%`, top: 0 }}>
            <span className="num">Lancé le {formatDate(hovered.launch)}</span>
            <span className="num">Total {pct(hovered.totalPct)}</span>
            <span>{OUTCOME_LABELS[hovered.outcome]}</span>
          </div>
        )}
      </div>
      <figcaption className="term-legend">
        {(['called', 'matured', 'loss'] as const).map((o) => (
          <span key={o} className="term-legend-item">
            <span className={`term-dot outcome-${o}`} aria-hidden="true" />{OUTCOME_LABELS[o]}
          </span>
        ))}
        <span className="micro">Total remboursé, coupons compris, en % du nominal</span>
      </figcaption>
    </figure>
  )
}

export function BacktestView({ card }: { card: BacktestCard }) {
  const b = card.backtest
  const [showData, setShowData] = useState(false)
  const tableId = `${card.id}-data`
  const reference = b.measure === 'participation'
    ? `participation de ${pct(b.referencePct)}` : `coupon de ${pct(b.referencePct)} par an`
  const kpis: [string, string][] = [
    ...(b.earlyRecallFrequency != null ? [['Rappel anticipé', pct(b.earlyRecallFrequency)] as [string, string]] : []),
    ['Perte en capital', pct(b.lossFrequency)],
    ...(b.meanLossPct != null ? [['Perte moyenne si perte', pct(b.meanLossPct)] as [string, string]] : []),
    ['Pire cas', `${pct(b.worstTotalPct)} · ${formatDate(b.worstLaunch)}`],
    ['Durée de vie moyenne', years(b.meanLifeYears)],
    ['Rendement annualisé moyen', formatPercent(b.meanAnnualReturnPct, 1, true) ?? ABSENT],
  ]
  const c = b.comparison
  const compared: [string, string, string][] = [
    ...(c.earlyRecallSimulated != null
      ? [['Rappel anticipé', pct(c.earlyRecallSimulated), pct(c.earlyRecallHistorical)] as [string, string, string]] : []),
    ['Perte en capital', pct(c.lossSimulated), pct(c.lossHistorical)],
    ['Durée de vie moyenne', years(c.lifeSimulated), years(c.lifeHistorical)],
  ]
  return (
    <div className="term-product term-backtest">
      <p className="micro term-backtest-scope">
        {formatNumber(b.launches, 0)} lancements hebdomadaires, du {formatDate(b.firstLaunch)} au {formatDate(b.lastLaunch)},
        au {reference}
      </p>
      <dl className="term-kpis term-product-kpis">
        {kpis.map(([label, value]) => (
          <div key={label} className="term-kpi"><dt>{label}</dt><dd className="num">{value}</dd></div>
        ))}
      </dl>
      {card.density !== 'compact' && (
        <>
          <div className="term-table-wrap">
            <table className="term-table term-compare">
              <thead>
                <tr>
                  <th scope="col">Indicateur</th>
                  <th scope="col" className="num">Simulé</th>
                  <th scope="col" className="num">Historique</th>
                </tr>
              </thead>
              <tbody>
                {compared.map(([label, sim, hist]) => (
                  <tr key={label}><th scope="row">{label}</th><td className="num">{sim}</td><td className="num">{hist}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <LaunchStrip pts={b.points} />
          <details className="term-schedule">
            <summary className="micro">Rappel par observation ({b.observations.length})</summary>
            <div className="term-table-wrap">
              <table className="term-table">
                <thead>
                  <tr><th scope="col">Observation</th><th scope="col" className="num">Fréquence historique</th></tr>
                </thead>
                <tbody>
                  {b.observations.map((o) => (
                    <tr key={o.index}>
                      <th scope="row" className="num">{o.maturity ? `Échéance · ${maturity(o.month)}` : `Mois ${o.month}`}</th>
                      <td className="num">{pct(o.frequency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          <button type="button" className="macro-chart-toggle micro" aria-expanded={showData} aria-controls={tableId}
            onClick={() => setShowData((v) => !v)}>
            {showData ? 'Masquer les données' : 'Voir les données'}
          </button>
          {showData && (
            <div className="chart-data term-table-wrap term-backtest-data" id={tableId}>
              <table className="term-table">
                <thead>
                  <tr>
                    <th scope="col">Lancement</th>
                    <th scope="col" className="num">Total remboursé</th>
                    <th scope="col">Issue</th>
                  </tr>
                </thead>
                <tbody>
                  {b.points.map((p) => (
                    <tr key={p.launch}>
                      <th scope="row" className="num">{formatDate(p.launch)}</th>
                      <td className="num">{pct(p.totalPct)}</td>
                      <td>{OUTCOME_LABELS[p.outcome]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
      <Disclaimer text={card.disclaimer} />
    </div>
  )
}

// --- Grille --------------------------------------------------------------------------------

export function PricingGridView({ card }: { card: PricingGridCard }) {
  const g = card.grid
  const floor = g.rowParam === 'capital_protection_floor_pct'
  const rowName = floor ? 'Plancher' : 'Protection'
  const values = g.cells.flat().map((c) => c.fairPct).filter((v): v is number => v != null)
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  /** Teinte non jugeante, proportionnelle au coupon dans l'étendue de la grille. */
  const tint = (v: number | null) => (v == null ? undefined
    : `color-mix(in srgb, var(--series-1) ${Math.round(((v - lo) / (hi - lo || 1)) * MAX_TINT)}%, var(--panel))`)
  const unit = g.measure === 'participation' ? '' : ' par an'
  return (
    <div className="term-product term-grid">
      <p className="micro">
        {fairLabel(g.measure)}{unit} et probabilité de perte en capital, par {floor ? 'plancher' : 'barrière de protection'} et
        maturité. Case encadrée : le produit affiché.
      </p>
      <div className="term-table-wrap">
        <table className="term-table term-heat">
          <thead>
            <tr>
              <th scope="col">{rowName}</th>
              {g.maturities.map((m) => <th key={m} scope="col" className="num">{maturity(m)}</th>)}
            </tr>
          </thead>
          <tbody>
            {g.rows.map((row, i) => (
              <tr key={row}>
                <th scope="row" className="num">{pct(row, 0)}</th>
                {g.cells[i].map((cell, j) => {
                  const product = row === g.productRow && g.maturities[j] === g.productMaturity
                  return (
                    <td key={g.maturities[j]} className={`num term-heat-cell${product ? ' is-product' : ''}`}
                      style={{ background: tint(cell.fairPct) }}
                      aria-current={product ? 'true' : undefined}
                      title={`${rowName} ${pct(row, 0)} · ${maturity(g.maturities[j])} : ${fairLabel(g.measure).toLowerCase()} `
                        + `${pct(cell.fairPct)}${unit}, perte en capital ${pct(cell.lossProbability)}`}>
                      <span className="term-heat-value">{pct(cell.fairPct)}</span>
                      <span className="micro term-heat-loss">perte {pct(cell.lossProbability, 0)}</span>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Disclaimer text={card.disclaimer} />
    </div>
  )
}

// --- Sensibilités ----------------------------------------------------------------------------

/** Écart de valeur : plus bas, défavorable à l'investisseur (Baisse) ; plus haut, favorable (Hausse). */
function valueTone(change: number): string | undefined {
  if (Math.abs(change) < 0.05) return undefined
  return change > 0 ? 'change up' : 'change down'
}

export function SensitivityView({ card }: { card: SensitivityCard }) {
  const s = card.sensitivities
  const fair = fairLabel(s.measure)
  const reference = s.measure === 'participation'
    ? `À la participation de référence de ${pct(s.referencePct)}` : `Au coupon de référence de ${pct(s.referencePct)} par an`
  return (
    <div className="term-product term-sensitivity">
      <p className="micro">{reference}, mêmes tirages pour chaque choc.</p>
      <div className="term-table-wrap">
        <table className="term-table">
          <thead>
            <tr>
              <th scope="col">Choc</th>
              <th scope="col" className="num">{fair}</th>
              <th scope="col" className="num">Écart</th>
              <th scope="col" className="num">Valeur du produit</th>
              <th scope="col" className="num">Écart</th>
            </tr>
          </thead>
          <tbody>
            <tr className="is-central">
              <th scope="row">Central</th>
              <td className="num">{pct(s.centralFairPct)}</td>
              <td className="num">{ABSENT}</td>
              <td className="num">{pct(s.centralValuePct)}</td>
              <td className="num">{ABSENT}</td>
            </tr>
            {s.rows.map((r) => (
              <tr key={r.id}>
                <th scope="row">{r.label}</th>
                <td className="num">{pct(r.fairPct)}</td>
                <td className="num">{points(r.fairChange)}</td>
                <td className="num">{pct(r.valuePct)}</td>
                <td className="num"><span className={valueTone(r.valueChange)}>{points(r.valueChange)}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {s.underlyings.length > 0 && card.density !== 'compact' && (
        <div className="term-table-wrap">
          <table className="term-table term-drivers">
            <thead>
              <tr>
                <th scope="col">Sous-jacent</th>
                <th scope="col" className="num">{fair}, volatilité + 2 points</th>
              </tr>
            </thead>
            <tbody>
              {s.underlyings.map((u) => (
                <tr key={u.ticker}>
                  <th scope="row">
                    {u.ticker}
                    {u.ticker === s.driver && <span className="micro term-driver">fait le prix</span>}
                  </th>
                  <td className="num">{points(u.fairChange)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Disclaimer text={card.disclaimer} />
    </div>
  )
}
