import { BACKTEST_HORIZONS, type BacktestCrisis, type BacktestHorizon, type BacktestResponse, type ProductConfig, type Roll } from '../api'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../format'
import { formatLife, PRODUCT_DISCLAIMER, productGate, type ProductState } from '../product'
import type { BacktestCommentary, BacktestState } from '../useProduct'
import { Figure } from './MonteCarloPanel'
import { ValueChart } from './ProductCharts'

const HORIZON_LABELS: Record<BacktestHorizon, string> = { 5: '5 ans', 10: '10 ans', 20: '20 ans', max: 'Tout l’historique' }
const OUTCOME_LABELS = { called: 'Rappelé', matured: 'Échu sans perte', loss: 'Échu avec perte', running: 'En cours' } as const
const signed = (v: number) => formatPercent(v, 2, true) ?? ABSENT
const date = (iso: string | null) => formatDate(iso) ?? ABSENT

/** Sous-onglet Backtest (spec product-backtest) : le produit roulé sur l'historique réel du panier, à la demande. */
export function BacktestPanel({ state, config, bt }: { state: ProductState; config: ProductConfig; bt: BacktestState }) {
  const gate = productGate(state, config)
  const label = bt.running ? 'Backtest en cours…' : bt.result && bt.stale ? 'Relancer le backtest' : 'Lancer le backtest'
  return (
    <div className="product-monte-carlo">
      <section className="panel product-mc-controls" aria-label="Backtest">
        <div className="horizon" role="group" aria-label="Horizon">
          {BACKTEST_HORIZONS.map((h) => (
            <button key={h} type="button" className={`filter-trigger${h === bt.horizon ? ' is-on' : ''}`} aria-pressed={h === bt.horizon}
              disabled={bt.running} onClick={() => bt.setHorizon(h)}>{HORIZON_LABELS[h]}</button>
          ))}
        </div>
        <button type="button" className="filter-trigger is-on product-run" disabled={!bt.ready || bt.running}
          title={gate ?? undefined} onClick={bt.run}>{label}</button>
        {!bt.running && bt.result && bt.stale && <span className="product-stale-note">Produit modifié depuis le backtest</span>}
        {gate && <span className="micro">{gate}</span>}
      </section>
      {bt.error && <p className="topbar-error" role="alert">Backtest indisponible : {bt.error}</p>}
      {bt.result && <BacktestResult response={bt.result} commentary={bt.commentary} stale={bt.stale} />}
      {!bt.result && !bt.running && (
        <p className="empty product-mc-empty">
          Le produit est lancé au début de l’horizon puis relancé, avec les mêmes termes, à chaque rappel ou échéance ;
          tout ce qu’il rembourse est réinvesti.
        </p>
      )}
    </div>
  )
}

function referenceText(r: BacktestResponse): string {
  const source = r.referenceSource === 'user' ? 'saisi' : 'au pair'
  const v = formatPercent(r.result!.referencePct, 2)
  if (r.result!.measure === 'price') return `Prix payé à chaque roll : ${v} du nominal (prix juste)`
  if (r.result!.measure === 'participation') return `Participation appliquée : ${v} (${source})`
  return `Coupon appliqué : ${v} par an (${source})`
}

function outcomeText(r: Roll): string {
  return r.outcome === 'called' && r.observation != null ? `Rappelé (obs. ${r.observation})` : OUTCOME_LABELS[r.outcome]
}

function BacktestResult({ response, commentary, stale }: {
  response: BacktestResponse; commentary: BacktestCommentary | null; stale: boolean
}) {
  if (response.error || !response.result) {
    return <p className="product-impossible" role="status">Backtest impossible : {response.error}.</p>
  }
  const r = response.result
  const worst = r.rolls.find((x) => x.launch === r.worstLaunch)
  return (
    <div className={`product-mc-result${stale ? ' is-stale' : ''}`} aria-busy={stale}>
      <section className="panel" aria-labelledby="bt-result">
        <h2 className="section-title" id="bt-result">
          Produit roulé du {date(r.start)} au {date(r.end)}
          {r.historyStart && <span className="micro product-mc-time"> · historique disponible depuis le {date(r.historyStart)}</span>}
        </h2>
        <dl className="diag-cards mc-cards">
          <Figure label="Valeur finale, base 100" value={formatNumber(r.product.finalValue, 1)}
            note={`panier détenu : ${formatNumber(r.basket.finalValue, 1)}`} />
          <Figure label="Rendement annualisé" value={signed(r.product.annualReturnPct)}
            note={`panier détenu : ${signed(r.basket.annualReturnPct)}`} />
          <Figure label="Pire baisse" value={formatPercent(r.product.maxDrawdownPct, 1) ?? ABSENT}
            note={`panier détenu : ${formatPercent(r.basket.maxDrawdownPct, 1)}`} />
          <Figure label="Rolls terminés" value={r.rollsDone}
            note={`${r.called} rappelé${r.called > 1 ? 's' : ''} · ${r.matured} échu${r.matured > 1 ? 's' : ''} sans perte · `
              + `${r.losses} avec perte`} />
          <Figure label="Pire roll" value={formatPercent(r.worstTotalPct, 1) ?? ABSENT}
            note={`lancé le ${date(r.worstLaunch)}${worst ? ` · ${outcomeText(worst).toLowerCase()}` : ''}`} />
          <Figure label="Durée de vie moyenne" value={formatLife(r.averageLifeYears).years}
            note={`${formatLife(r.averageLifeYears).months}, sur ${r.rollsDone} roll${r.rollsDone > 1 ? 's' : ''} terminé${r.rollsDone > 1 ? 's' : ''}`} />
          {r.crises.length > 0 && (
            <Figure label="Pertes en crise" value={`${r.crisisLosses} sur ${r.crisisRolls}`}
              note={`rolls en vie pendant une crise · hors crise : ${r.losses - r.crisisLosses} sur ${r.rollsDone - r.crisisRolls}`} />
          )}
        </dl>
        <p className="micro product-source">
          {referenceText(response)} ; total remboursé non actualisé, coupons compris, réinvesti à chaque relance.
        </p>
      </section>
      <section className="panel product-chart-card" aria-label="Valeur du produit roulé">
        <h3 className="group-title">Valeur du produit roulé face au panier détenu, base 100, échelle logarithmique</h3>
        <ValueChart product={r.productCurve} basket={r.basketCurve} rolls={r.rolls} crises={r.crises} />
        <p className="term-legend">
          <span className="term-legend-item"><span className="legend-line value-product" aria-hidden="true" />Produit roulé</span>
          <span className="term-legend-item"><span className="legend-line value-basket" aria-hidden="true" />Panier équipondéré détenu</span>
          {(['called', 'matured', 'loss'] as const).map((o) => (
            <span key={o} className="term-legend-item"><span className={`term-dot outcome-${o}`} aria-hidden="true" />{OUTCOME_LABELS[o]}</span>
          ))}
          {r.crises.length > 0 && (
            <span className="term-legend-item"><span className="legend-band" aria-hidden="true" />Crise</span>
          )}
        </p>
        <p className="micro product-chart-note">
          Le produit avance par paliers, aux coupons et aux fins de roll ; il n’est pas valorisé entre deux paiements.
        </p>
      </section>
      <Commentary commentary={commentary} />
      {r.crises.length > 0 && <Crises crises={r.crises} />}
      <section className="panel" aria-labelledby="bt-rolls">
        <h3 className="group-title" id="bt-rolls">Rolls</h3>
        <div className="term-table-wrap">
          <table className="term-table backtest-rolls">
            <thead>
              <tr>
                <th scope="col">Lancement</th>
                <th scope="col">Issue</th>
                <th scope="col">Fin</th>
                <th scope="col" className="num">Durée</th>
                <th scope="col" className="num">Total remboursé</th>
                <th scope="col" className="num">Valeur</th>
              </tr>
            </thead>
            <tbody>
              {r.rolls.map((roll) => (
                <tr key={roll.launch}>
                  <td>{date(roll.launch)}</td>
                  <td><span className={`term-dot outcome-${roll.outcome}`} aria-hidden="true" /> {outcomeText(roll)}</td>
                  <td>{roll.outcome === 'running'
                    ? `panier à ${formatPercent(roll.basketLevelPct, 1)} de son niveau initial` : date(roll.end)}</td>
                  <td className="num">{roll.lifeYears != null ? formatLife(roll.lifeYears).months : ABSENT}</td>
                  <td className="num">{formatPercent(roll.totalPct, 1) ?? ABSENT}</td>
                  <td className="num">{formatNumber(roll.value, 1) ?? ABSENT}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <p className="micro product-disclaimer">
        Les performances passées ne préjugent pas des performances futures. Le panier est celui d’aujourd’hui (biais du
        survivant) et les termes d’aujourd’hui sont appliqués à tout l’historique. Le produit n’est pas valorisé entre deux
        paiements ; le panier détenu est hors dividendes ; ni frais ni risque de l’émetteur ne sont comptés.
        {' '}{PRODUCT_DISCLAIMER}
      </p>
    </div>
  )
}

function Crises({ crises }: { crises: BacktestCrisis[] }) {
  return (
    <section className="panel" aria-labelledby="bt-crises">
      <h3 className="group-title" id="bt-crises">Crises traversées</h3>
      <div className="term-table-wrap">
        <table className="term-table backtest-crises">
          <thead>
            <tr>
              <th scope="col">Crise</th>
              <th scope="col">Période</th>
              <th scope="col" className="num">Panier pendant la crise</th>
              <th scope="col" className="num">Rolls touchés</th>
              <th scope="col" className="num">Avec perte</th>
              <th scope="col" className="num">Pire roll</th>
              <th scope="col" className="num">Produit, jusqu’à la fin des rolls</th>
              <th scope="col" className="num">Panier, même période</th>
            </tr>
          </thead>
          <tbody>
            {crises.map((c) => (
              <tr key={c.name}>
                <th scope="row">{c.name}</th>
                <td>{date(c.start)} → {date(c.end)}</td>
                <td className="num">{signed(c.basketChangePct)}</td>
                <td className="num">{c.rolls}</td>
                <td className={`num${c.losses ? ' is-loss' : ''}`}>{c.losses}</td>
                <td className="num">{formatPercent(c.worstTotalPct, 1) ?? ABSENT}</td>
                <td className="num">{c.productThroughPct != null ? signed(c.productThroughPct) : 'roll en cours'}</td>
                <td className="num">{c.basketThroughPct != null ? signed(c.basketThroughPct) : ABSENT}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="micro product-source">
        Dates du plus haut au plus bas du S&amp;P 500, repère commun à tous les paniers. Le produit n’étant pas valorisé entre
        deux paiements, il est mesuré du début de la crise à la fin du dernier roll touché, face au panier détenu sur les mêmes dates.
      </p>
    </section>
  )
}

function Commentary({ commentary }: { commentary: BacktestCommentary | null }) {
  if (commentary == null) return null
  return (
    <section className="panel backtest-commentary" aria-label="Commentaire" aria-busy={commentary.status === 'loading'}>
      {commentary.status === 'loading' && <p className="micro" role="status">Commentaire IA en cours de rédaction…</p>}
      {commentary.status === 'unavailable' && <p className="micro">Commentaire IA indisponible.</p>}
      {commentary.status === 'ready' && (
        <>
          <p className="backtest-commentary-text">{commentary.text}</p>
          <p className="micro">Rédigé par l’IA à partir des seuls chiffres ci-dessus, qui font foi.</p>
        </>
      )}
    </section>
  )
}
