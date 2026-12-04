import type { ConsensusMonth, VoteChange } from '../api'
import type { Tone } from '../colorScale'
import { groupVotes } from '../consensus'
import { formatNumber } from '../format'

const SINCE_LABELS: Record<VoteChange['since'], string> = {
  '-1m': 'Depuis −1 mois', '-2m': 'Depuis −2 mois', '-3m': 'Depuis −3 mois',
}

/** Cran d'un écart : favorable si son signe est le bon, défavorable sinon ; zéro sans couleur. */
function signTone(v: number, goodWhenPositive: boolean): Tone | null {
  if (v === 0) return null
  return (v > 0) === goodWhenPositive ? 'good' : 'bad'
}

/** Total actuel suivi de l'écart : « 25 (+2) » ; seul l'écart est coloré. */
function Cell({ total, change, tone }: { total: number; change: number; tone?: Tone | null }) {
  return (
    <td className="num">
      {formatNumber(total, 0)} <span className={tone ? `tone-${tone}` : undefined}>({formatNumber(change, 0, true)})</span>
    </td>
  )
}

/** Révisions des analystes (spec stock-page) : votes Buy, Hold et Sell actuels et leur évolution sur 1 à 3 mois. */
export function AnalystRevisions({ votes, trend }: { votes: VoteChange[]; trend: ConsensusMonth[] | null }) {
  // Les écarts sont calculés sur ce même mois en cours : sans lui, il n'y a pas de vote.
  const now = trend?.find((m) => m.period === '0m')
  const total = now && groupVotes(now)
  return (
    <section className="panel revisions" aria-label="Révisions des analystes">
      <h2 className="section-title">Révisions des analystes</h2>
      {votes.length === 0 || !total ? <p className="empty">Votes indisponibles</p> : (
        <table className="revisions-table">
          <thead>
            <tr><th />{['Buy', 'Hold', 'Sell'].map((h) => <th key={h} className="num">{h}</th>)}</tr>
          </thead>
          <tbody>
            {votes.map((v) => (
              <tr key={v.since} data-since={v.since}>
                <th scope="row">{SINCE_LABELS[v.since]}</th>
                <Cell total={total.buy} change={v.buy} tone={signTone(v.buy, true)} />
                <Cell total={total.hold} change={v.hold} />
                <Cell total={total.sell} change={v.sell} tone={signTone(v.sell, false)} />
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
