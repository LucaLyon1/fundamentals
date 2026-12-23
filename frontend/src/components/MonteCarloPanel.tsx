import { useEffect, useState, type ReactNode } from 'react'
import { MONTE_CARLO_PATHS, type MonteCarloResult, type ProductConfig, type ProductFrequency } from '../api'
import { ABSENT, formatNumber, formatPercent } from '../format'
import { formatLife, maturityTerms, measureOf, PRODUCT_DISCLAIMER, productGate, type ProductState } from '../product'
import type { MonteCarloState } from '../useProduct'
import { ConvergenceChart, LifeChart, PathsChart, RepaymentHistogram } from './ProductCharts'
import { shownParameters } from './ProductComparison'
import { ProductRedirect } from './ProductDiagnosis'

const prob = (v: number | null | undefined) => formatPercent(v, 1) ?? ABSENT
/** Mesure au pair de chaque mécanisme, et le titre de sa convergence. */
const MEASURES = {
  coupon: ['Coupon au pair', 'Convergence du coupon au pair'],
  participation: ['Participation au pair', 'Convergence de la participation au pair'],
  price: ['Prix juste', 'Convergence du prix juste'],
} as const
/** Fréquence dans la note du coupon au pair : « barrière de coupon 70 %, trimestriel ». */
const FREQUENCY_NOTES: Record<ProductFrequency, string> = {
  monthly: 'mensuel', quarterly: 'trimestriel', semi_annual: 'semestriel', annual: 'annuel',
}

/** Sous-onglet Monte Carlo (spec product-monte-carlo) : simulation à la demande, sur le produit en cours. */
export function MonteCarloPanel({ state, config, mc }: { state: ProductState; config: ProductConfig; mc: MonteCarloState }) {
  const gate = productGate(state, config)
  if (gate && !mc.result) return <ProductRedirect reason={gate} />
  const label = mc.running ? 'Simulation en cours…' : mc.result && mc.stale ? 'Relancer la simulation' : 'Lancer la simulation'
  return (
    <div className="product-monte-carlo">
      <section className="panel product-mc-controls" aria-label="Simulation">
        <div className="horizon" role="group" aria-label="Nombre de trajectoires">
          {MONTE_CARLO_PATHS.map((n) => (
            <button key={n} type="button" className={`filter-trigger num${n === mc.paths ? ' is-on' : ''}`} aria-pressed={n === mc.paths}
              disabled={mc.running != null} onClick={() => mc.setPaths(n)}>{formatNumber(n, 0)} trajectoires</button>
          ))}
        </div>
        <button type="button" className="filter-trigger is-on product-run" disabled={!mc.ready || mc.running != null}
          onClick={mc.run}>{label}</button>
        {mc.running && <Elapsed startedAt={mc.running.startedAt} />}
        {!mc.running && mc.result && mc.stale && <span className="product-stale-note">Produit modifié depuis la simulation</span>}
        {gate && <span className="micro">{gate}</span>}
      </section>
      {mc.error && <p className="topbar-error" role="alert">Simulation indisponible : {mc.error}</p>}
      {mc.result && <MonteCarloResultView result={mc.result} stale={mc.stale} simulated={mc.simulated} current={state} />}
      {!mc.result && !mc.running && (
        <p className="empty product-mc-empty">
          La simulation tire les trajectoires par blocs de 5 000 ; 5 000 trajectoires redonnent exactement le Diagnostic.
        </p>
      )}
    </div>
  )
}

/** Temps écoulé depuis le lancement, à la seconde. */
function Elapsed({ startedAt }: { startedAt: number }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  return <span className="micro num" role="status">{Math.max(0, Math.floor((now - startedAt) / 1000))} s</span>
}

export function Figure({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="product-kpi diag-card">
      <dt className="group-title">{label}</dt>
      <dd className="product-kpi-value num">{value}</dd>
      {note && <dd className="micro product-kpi-note">{note}</dd>}
    </div>
  )
}

function Card({ title, note, children }: { title: string; note?: ReactNode; children: ReactNode }) {
  return (
    <section className="panel product-chart-card" aria-label={title}>
      <h3 className="group-title">{title}</h3>
      {children}
      {note && <p className="micro product-chart-note">{note}</p>}
    </section>
  )
}

/** Paramètres du produit simulé (lignes de la Comparaison) ; périmé, chaque ligne changée depuis est marquée. */
function SimulatedParameters({ simulated, current, stale }: { simulated: ProductState; current: ProductState; stale: boolean }) {
  return (
    <section className="mc-params" aria-labelledby="mc-params-title">
      <h3 className="group-title" id="mc-params-title">Paramètres simulés</h3>
      <dl>
        {shownParameters([simulated]).map(([label, read]) => {
          const text = read(simulated)
          const now = stale ? read(current) : text
          const changed = now !== text
          return (
            <div key={label} className={changed ? 'is-changed' : undefined}>
              <dt>{label}</dt>
              <dd>{text}{changed && <span className="micro mc-param-now">en cours : {now}</span>}</dd>
            </div>
          )
        })}
      </dl>
    </section>
  )
}

function MonteCarloResultView({ result, stale, simulated, current }: {
  result: MonteCarloResult; stale: boolean; simulated: ProductState | null; current: ProductState
}) {
  if (result.error) {
    return <p className="product-impossible" role="status">Produit impossible à calculer : {result.error}.</p>
  }
  const { stats, figures, terms } = result
  if (!stats || !figures) return null
  const life = formatLife(stats.expectedLifeYears)
  const months = result.schedule.map((r) => r.month)
  const measure = measureOf(terms.archetype)
  const [measureLabel, convergenceTitle] = MEASURES[measure]
  const recall = stats.earlyRecallProbability != null
  const level = (v: number | null) => formatPercent(v, v != null && !Number.isInteger(v) ? 1 : 0) ?? ABSENT
  // Paramètre lu par la mesure au pair : coupon d'un Phoenix, plancher d'un capital protégé, cap d'un discount.
  const measureNote = terms.archetype === 'autocall_phoenix' && terms.observationFrequency
    ? `barrière de coupon ${level(terms.couponBarrierPct)}, ${FREQUENCY_NOTES[terms.observationFrequency]}`
    : terms.archetype === 'capital_protected_note' || terms.archetype === 'discount_certificate' ? maturityTerms(terms) : undefined
  return (
    <div className={`product-mc-result${stale ? ' is-stale' : ''}`} aria-busy={stale}>
      <section className="panel" aria-labelledby="mc-result">
        <h2 className="section-title" id="mc-result">
          {formatNumber(result.paths, 0)} trajectoires
          {result.seconds != null && <span className="micro product-mc-time"> · calculées en {formatNumber(result.seconds, 1)} s</span>}
        </h2>
        <div className="mc-figures">
        <dl className="diag-cards mc-cards">
          <Figure label={measureLabel} value={measure === 'price' ? formatPercent(stats.fairPricePct, 2) ?? ABSENT
            : measure === 'participation' ? formatPercent(stats.fairParticipationPct, 2) ?? 'aucune'
            : stats.fairCouponPct != null ? `${formatPercent(stats.fairCouponPct, 2)} par an` : 'aucun'} note={measureNote} />
          <Figure label="Durée de vie espérée" value={life.years} note={`${life.months}, sur ${terms.maturityMonths} au plus`} />
          {recall && <Figure label="Rappel anticipé" value={prob(stats.earlyRecallProbability)}
            note={`barrière de rappel ${level(terms.autocallBarrierPct)}`} />}
          <Figure label="Perte en capital" value={prob(stats.lossProbability)}
            note={[maturityTerms(terms), stats.meanLossPct != null ? `perte moyenne ${formatPercent(stats.meanLossPct, 1)}` : null]
              .filter(Boolean).join(' · ')} />
          <Figure label="Total remboursé · P10 · P50 · P90"
            value={[stats.repaymentP10, stats.repaymentP50, stats.repaymentP90].map((v) => formatPercent(v, 0)).join(' · ')} />
        </dl>
        {simulated && <SimulatedParameters simulated={simulated} current={current} stale={stale} />}
        </div>
        <p className="micro product-source">
          {measure === 'coupon' && <>Au coupon {terms.couponRateAnnualPct != null ? 'saisi' : 'au pair'} de {formatPercent(stats.referenceCouponPct ?? 0, 2)} par an ;
          total remboursé non actualisé, coupons compris.</>}
          {measure === 'participation' && 'À la participation au pair ; total remboursé non actualisé.'}
          {measure === 'price' && 'Pour 100 investis au prix juste ; total remboursé non actualisé.'}
        </p>
      </section>
      <div className="product-chart-grid">
        <Card title={convergenceTitle} note={`${measureLabel} cumulé${measure === 'participation' ? 'e' : ''} après chaque bloc de 5 000 trajectoires.`}>
          <ConvergenceChart points={figures.convergence} measure={measureLabel.toLowerCase()} />
        </Card>
        <Card title={measure === 'price' ? 'Total remboursé, pour 100 investis' : 'Total remboursé, en % du nominal'}
          note={`${prob(figures.belowNominalProbability)} des trajectoires remboursent moins de 100 % du nominal (en rouge) ; au-dessus, en vert.`}>
          <RepaymentHistogram bins={figures.histogram} p10={stats.repaymentP10} p50={stats.repaymentP50} p90={stats.repaymentP90} />
        </Card>
        {recall && <Card title="Durée de vie" note={`Probabilité d’arrêt à chaque observation, en mois : rappel en bleu, arrivée à l’échéance évidée ; durée espérée ${life.years}.`}>
          <LifeChart bars={figures.life} expectedLifeYears={stats.expectedLifeYears} maturityMonths={terms.maturityMonths} />
        </Card>}
        {months.length > 1 && <Card title="Trajectoires du panier" note={`${figures.sample.length} trajectoires du premier bloc, chacune arrêtée à sa fin de vie ; niveau du panier en % du niveau initial. En vert, rappelées ; en ambre, à l’échéance au-dessus de la protection ; en rouge, dessous.`}>
          <PathsChart sample={figures.sample} months={months} callBarriers={result.schedule.map((r) => r.autocallBarrierPct)}
            couponBarrier={terms.archetype === 'autocall_phoenix' ? terms.couponBarrierPct : null} protection={terms.protectionBarrierPct} />
        </Card>}
      </div>
      <p className="micro product-disclaimer">{PRODUCT_DISCLAIMER}</p>
    </div>
  )
}
