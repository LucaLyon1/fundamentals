import type { Breakdown, RecommendationLabel, Stock } from '../api'
import { groupVotes } from '../consensus'
import { formatNumber, formatPercent } from '../format'

/** Score moyen des analystes (1 à 5) : 1 décimale, dans le tableau comme dans la synthèse. */
export const SCORE_DECIMALS = 1

export const CONSENSUS_LABELS: Record<RecommendationLabel, string> = {
  strong_buy: 'Strong Buy',
  buy: 'Buy',
  hold: 'Hold',
  sell: 'Sell',
  strong_sell: 'Strong Sell',
}

/** Barre de répartition Buy / Hold / Sell (72 × 10 px dans le tableau, largeur libre ailleurs). */
export function ConsensusBar({ breakdown, width }: { breakdown: Breakdown; width?: number }) {
  const { buy, hold, sell } = groupVotes(breakdown)
  if (buy + hold + sell === 0) return null
  return (
    <span className="consensus-bar" style={width ? { width } : undefined} role="img"
      aria-label={`${buy} buy, ${hold} hold, ${sell} sell`}>
      <span className="seg-buy" data-votes={buy} style={{ flexGrow: buy }} />
      <span className="seg-hold" data-votes={hold} style={{ flexGrow: hold }} />
      <span className="seg-sell" data-votes={sell} style={{ flexGrow: sell }} />
    </span>
  )
}

/** Variation du score sur un mois : le score baisse quand l'avis s'améliore, donc négatif en vert. */
function ScoreChange({ pct }: { pct: number }) {
  const tone = pct < 0 ? 'good' : pct > 0 ? 'bad' : null
  return (
    <span className={`num score-change${tone ? ` tone-${tone}` : ''}`} title="Variation du score sur un mois">
      {formatPercent(pct, 1, true)}
    </span>
  )
}

/** Barre, libellé en pastille colorée selon le cran, score moyen de 1 à 5 et sa variation sur un mois. */
export function ConsensusCell({ stock }: { stock: Stock }) {
  const label = stock.recommendationLabel
  if (!label) return null

  return (
    <span className="consensus">
      {stock.recommendationBreakdown && <ConsensusBar breakdown={stock.recommendationBreakdown} />}
      <span className={`consensus-label cons-pill cons-${label}`}>{CONSENSUS_LABELS[label]}</span>
      {stock.recommendationScore != null && <span className="num">{formatNumber(stock.recommendationScore, SCORE_DECIMALS)}</span>}
      {stock.recommendationScoreChangePct != null && <ScoreChange pct={stock.recommendationScoreChangePct} />}
    </span>
  )
}
