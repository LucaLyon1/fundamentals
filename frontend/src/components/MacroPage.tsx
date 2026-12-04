import type { Macro, MarketSeries, ValuationSeries } from '../api'
import { formatPercent } from '../format'
import { MATURITIES, pastCurve } from '../macroFormat'
import { MacroChart, type ChartSeries, type CurveStyle } from './MacroChart'
import { MarketTile, ValuationTile } from './MacroTiles'

/** Les indicateurs de valorisation et les séries de marché affichés, dans l'ordre (spec « Tableau de bord »). */
const VALUATION = ['cape', 'buffett', 'tobin-q', 'sp500-m2']
const MARKETS = ['vix', 'hy-spread']

const pct2 = (v: number) => formatPercent(v, 2)!

/** Courbe des taux aujourd'hui, il y a 1 mois et il y a 1 an : niveau actuel moins sa variation sur la période. */
function YieldCurve({ rates, refreshing }: { rates: MarketSeries[]; refreshing: boolean }) {
  const byId = new Map(rates.map((s) => [s.id, s]))
  const curve = (label: string, style: CurveStyle, values: (number | null)[]): ChartSeries => ({
    label, style,
    points: MATURITIES.flatMap((m, i) => (values[i] == null ? [] : [{ x: m.label, value: values[i]! }])),
  })
  return (
    <section className="macro-tile macro-curve" aria-labelledby="macro-curve-title">
      <h4 id="macro-curve-title" className="tile-label">Courbe des taux américains</h4>
      <MacroChart label="Courbe des taux américains : aujourd’hui, il y a 1 mois et il y a 1 an"
        categories={MATURITIES.map((m) => m.label)} xHeader="Maturité" format={pct2}
        loading={refreshing && rates.every((s) => s.dataStatus === 'unavailable')}
        series={[
          curve('Aujourd’hui', 'today', MATURITIES.map((m) => byId.get(m.id)?.last ?? null)),
          curve('Il y a 1 mois', 'month', pastCurve(rates, 'change1m')),
          curve('Il y a 1 an', 'year', pastCurve(rates, 'change1y')),
        ]} />
    </section>
  )
}

/** Onglet Macro (spec macro-dashboard) : sept cartes qui occupent l'écran, puis la mention des sources. */
export function MacroPage({ data, onInterpret }: { data: Macro; onInterpret?: () => void }) {
  const { refreshing } = data
  const valuation = new Map(data.valuation.flatMap((g) => g.series).map((s) => [s.id, s]))
  const markets = data.markets.flatMap((g) => g.series)
  const market = new Map(markets.map((s) => [s.id, s]))
  const pick = <S,>(ids: string[], from: Map<string, S>) => ids.flatMap((id) => (from.has(id) ? [from.get(id)!] : []))
  return (
    <div className="macro">
      {onInterpret && (
        <p className="macro-actions">
          <button type="button" className="news-terminal-btn" onClick={onInterpret}>Interpréter le régime macro</button>
        </p>
      )}
      <div className="macro-board">
        {pick<ValuationSeries>(VALUATION, valuation).map((s) => <ValuationTile key={s.id} s={s} refreshing={refreshing} />)}
        <YieldCurve rates={pick(MATURITIES.map((m) => m.id), market)} refreshing={refreshing} />
        {pick<MarketSeries>(MARKETS, market).map((s) => <MarketTile key={s.id} s={s} refreshing={refreshing} />)}
      </div>
      <p className="micro calendar-source">
        Sources : Yahoo Finance, FRED (Réserve fédérale de Saint-Louis) et Robert Shiller (shillerdata.com). Données de
        clôture, rafraîchies une fois par jour.
      </p>
    </div>
  )
}
