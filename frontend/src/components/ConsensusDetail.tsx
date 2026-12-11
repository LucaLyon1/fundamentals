import type { ConsensusMonth } from '../api'
import { groupVotes } from '../consensus'
import { ConsensusBar } from './ConsensusCell'

const PERIOD_LABELS: Record<ConsensusMonth['period'], string> = {
  '-3m': '−3 mois',
  '-2m': '−2 mois',
  '-1m': '−1 mois',
  '0m': 'Mois en cours',
}

/** Évolution des votes sur 4 mois (spec stock-page). */
export function ConsensusDetail({ trend }: { trend: ConsensusMonth[] | null }) {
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
    </section>
  )
}
