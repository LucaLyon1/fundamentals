import type { ConsensusMonth, TargetRange } from '../api'
import { ABSENT, formatNumber } from '../format'
import { groupVotes } from '../consensus'
import { ConsensusBar } from './ConsensusCell'

const PERIOD_LABELS: Record<ConsensusMonth['period'], string> = {
  '-3m': '−3 mois',
  '-2m': '−2 mois',
  '-1m': '−1 mois',
  '0m': 'Mois en cours',
}

interface Props {
  trend: ConsensusMonth[] | null
  range: TargetRange | null
  close: number | null
  currency: string | null
}

/** Évolution des votes sur 4 mois, puis fourchette des objectifs de cours comparée à la clôture (spec stock-page). */
export function ConsensusDetail({ trend, range, close, currency }: Props) {
  return (
    <section className="panel consensus-detail">
      <h2 className="section-title">Consensus</h2>
      {trend && trend.length > 0 ? (
        <ul className="trend">
          {trend.map((m) => {
            const { buy, hold, sell } = groupVotes(m)
            return (
              <li key={m.period}>
                <span className="trend-period">{PERIOD_LABELS[m.period]}</span>
                <span className="trend-votes">
                  <ConsensusBar breakdown={m} />
                  <span className="micro num">{buy} buy · {hold} hold · {sell} sell</span>
                </span>
              </li>
            )
          })}
        </ul>
      ) : (
        <p className="empty">Votes indisponibles</p>
      )}
      <h3 className="group-title">Objectifs de cours{currency ? ` (${currency})` : ''}</h3>
      <TargetRangeView range={range} close={close} />
    </section>
  )
}

function TargetRangeView({ range, close }: { range: TargetRange | null; close: number | null }) {
  if (!range || range.low == null || range.high == null || range.mean == null || close == null || range.high <= range.low) {
    const known = range
      ? ([['Bas', range.low], ['Moyen', range.mean], ['Médian', range.median], ['Haut', range.high]] as const).filter(([, v]) => v != null)
      : []
    if (!known.length) return <p className="empty">Objectifs indisponibles</p>
    return (
      <dl className="target-list">
        {known.map(([label, v]) => <div key={label}><dt>{label}</dt><dd className="num">{formatNumber(v, 2)}</dd></div>)}
      </dl>
    )
  }
  // L'axe couvre la fourchette et la clôture, même si celle-ci en sort.
  const lo = Math.min(range.low, close)
  const hi = Math.max(range.high, close)
  const pos = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`

  return (
    <div className="target-range" role="img"
      aria-label={`Objectifs de ${formatNumber(range.low, 2)} à ${formatNumber(range.high, 2)}, moyen ${formatNumber(range.mean, 2)}, clôture ${formatNumber(close, 2)}`}>
      <div className="target-axis">
        <span className="target-span" style={{ left: pos(range.low), width: `calc(${pos(range.high)} - ${pos(range.low)})` }} />
        <span className="target-mark mean" style={{ left: pos(range.mean) }}>
          <span className="target-label above">Objectif moyen <b className="num">{formatNumber(range.mean, 2)}</b></span>
        </span>
        <span className="target-mark close" style={{ left: pos(close) }}>
          <span className="target-label below">Clôture <b className="num">{formatNumber(close, 2)}</b></span>
        </span>
      </div>
      <div className="target-ends micro num">
        <span>Bas {formatNumber(range.low, 2)}</span>
        <span>Médian {formatNumber(range.median, 2) ?? ABSENT}</span>
        <span>Haut {formatNumber(range.high, 2)}</span>
      </div>
    </div>
  )
}
