import type { OptConstraint, OptimizeResponse, OptMetric, OptPoint, ProductAxis, ProductConfig } from '../api'
import { ABSENT, formatNumber, formatPercent } from '../format'
import { formatLife, measureOf, PRODUCT_DISCLAIMER, productGate, productRequest, type NumericField, type ProductState } from '../product'
import type { OptimizerState } from '../useProduct'
import { Link } from './Link'
import { AXIS_LABELS, heading, MEASURE_WORDS } from './SensitivityDialog'

const PLACEHOLDER = 'Ex. : maximiser le coupon avec une protection d’au moins 60 % et moins de 10 % de perte'
const capitalizeFirst = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
/** protection_barrier_pct → protectionBarrierPct : le champ du formulaire d'un paramètre libre. */
const fieldOf = (axis: string) => axis.replace(/_(\w)/g, (_, c: string) => c.toUpperCase()) as NumericField

/** Sous-onglet Optimisation (spec product-optimizer) : une phrase, une recherche sur le pricer, rien d'appliqué sans clic. */
export function OptimizerPanel({ state, config, opt, onApply }: {
  state: ProductState; config: ProductConfig; opt: OptimizerState; onApply: (next: ProductState) => void
}) {
  const gate = productGate(state, config)
  const empty = !opt.objective.trim()
  const apply = (p: OptPoint) => {
    const values = { ...state.draft.values }
    for (const [axis, v] of Object.entries(p.params)) values[fieldOf(axis)] = String(v).replace('.', ',')
    const next = { ...state, draft: { ...state.draft, values } }
    onApply(next)
    opt.markApplied(productRequest(next, config))
  }
  return (
    <div className="product-monte-carlo">
      <section className="panel optimizer-form" aria-label="Optimisation">
        <label className="optimizer-label" htmlFor="optimizer-objective">Objectif</label>
        <textarea id="optimizer-objective" className="filter-search optimizer-input" rows={3} maxLength={500}
          placeholder={PLACEHOLDER} value={opt.objective} onChange={(e) => opt.setObjective(e.target.value)} />
        <div className="product-mc-controls">
          <button type="button" className="filter-trigger is-on product-run" disabled={!opt.ready || opt.running || empty}
            title={gate ?? (empty ? 'Écrivez d’abord un objectif.' : undefined)} onClick={opt.run}>
            {opt.running ? 'Optimisation…' : opt.stale ? 'Relancer' : 'Optimiser'}
          </button>
          {!opt.running && opt.stale && <span className="product-stale-note">Produit modifié depuis l’optimisation</span>}
          {gate && <span className="micro">{gate}</span>}
        </div>
      </section>
      {opt.error && <p className="topbar-error" role="alert">Optimisation indisponible : {opt.error}</p>}
      {opt.result && (
        <OptimizerResult response={opt.result} state={state} stale={opt.stale} applied={opt.applied} onApply={apply} />
      )}
      {!opt.result && !opt.running && (
        <p className="empty product-mc-empty">
          Décrivez ce que vous cherchez : l’IA en tire un objectif, les paramètres à faire varier et les limites, puis
          toutes les combinaisons sont calculées sur la simulation de référence du produit.
        </p>
      )}
    </div>
  )
}

function OptimizerResult({ response: r, state, stale, applied, onApply }: {
  response: OptimizeResponse; state: ProductState; stale: boolean; applied: boolean; onApply: (p: OptPoint) => void
}) {
  if (!r.available) return <p className="topbar-error" role="alert">Agent IA indisponible : {r.reason}</p>
  const archetype = state.draft.archetype
  const words = MEASURE_WORDS[measureOf(archetype)]
  const label = (axis: string) =>
    axis === 'protection_barrier_pct' && archetype === 'bonus_certificate' ? 'Barrière du bonus' : AXIS_LABELS[axis as ProductAxis]
  const metricLabel = (m: OptMetric) => ({
    fair: capitalizeFirst(words.name), loss_probability: 'Probabilité de perte',
    early_recall_probability: 'Probabilité de rappel anticipé', expected_life_years: 'Durée de vie espérée',
  })[m]
  const value = (m: OptMetric, v: number | null) => {
    if (v == null) return ABSENT
    if (m === 'expected_life_years') return formatLife(v).years
    if (m === 'fair') return `${formatPercent(v, 2)}${words.unit}`
    return formatPercent(v, 1) ?? ABSENT
  }
  const metricOf = (p: OptPoint, m: OptMetric) => ({
    fair: p.fairPct, loss_probability: p.lossProbability, early_recall_probability: p.earlyRecallProbability,
    expected_life_years: p.expectedLifeYears,
  })[m]
  const res = r.result
  const metrics = (['fair', 'loss_probability', 'early_recall_probability', 'expected_life_years'] as const)
    .filter((m) => res == null || metricOf(res.current, m) != null)
  const changes = (p: OptPoint) => Object.entries(p.params)
    .filter(([axis, v]) => res!.current.params[axis as ProductAxis] !== v)
  return (
    <div className={`product-mc-result${stale ? ' is-stale' : ''}`} aria-busy={stale}>
      <section className="panel screener-agent-feedback" aria-label="Objectif compris">
        {r.understood && <p><span className="screener-agent-label">Compris :</span> {r.understood}</p>}
        {r.unsupported.length > 0 && (
          <p className="micro"><span className="screener-agent-label">Non couvert :</span> {r.unsupported.join(' ; ')}</p>
        )}
      </section>
      {r.error && <p className="product-impossible" role="status">Optimisation impossible : {r.error}.</p>}
      {res && (
        <section className="panel" aria-labelledby="opt-best">
          <h2 className="section-title" id="opt-best">
            {res.met ? 'Proposition' : 'Aucune combinaison ne respecte les contraintes'}
            {!res.met && <span className="optimizer-unmet"> · la plus proche, contraintes non respectées</span>}
          </h2>
          {changes(res.best).length === 0
            ? <p>Le produit actuel est déjà la meilleure combinaison trouvée.</p>
            : (
              <ul className="optimizer-changes">
                {changes(res.best).map(([axis, v]) => (
                  <li key={axis}>
                    {label(axis)} : {heading(axis as ProductAxis, res.current.params[axis as ProductAxis]!)} → <strong>{heading(axis as ProductAxis, v!)}</strong>
                  </li>
                ))}
              </ul>
            )}
          <div className="term-table-wrap">
            <table className="term-table optimizer-metrics">
              <thead>
                <tr><th scope="col">Indicateur</th><th scope="col" className="num">Produit actuel</th><th scope="col" className="num">Proposition</th></tr>
              </thead>
              <tbody>
                {metrics.map((m) => (
                  <tr key={m} className={m === r.metric ? 'is-target' : undefined}>
                    <th scope="row">{metricLabel(m)}{m === r.metric && <span className="micro"> · {r.direction === 'max' ? 'à maximiser' : 'à minimiser'}</span>}</th>
                    <td className="num">{value(m, metricOf(res.current, m))}</td>
                    <td className="num">{value(m, metricOf(res.best, m))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {r.constraints.length > 0 && (
            <ul className="optimizer-constraints micro" aria-label="Contraintes">
              {r.constraints.map((c, i) => <ConstraintLine key={i} c={c} actual={metricOf(res.best, c.metric)} label={metricLabel(c.metric)} value={value} />)}
            </ul>
          )}
          <p className="optimizer-apply">
            {applied && !stale
              ? <span role="status">Appliqué au produit. <Link to="/structuration">Voir le produit</Link></span>
              : changes(res.best).length > 0 && (
                <button type="button" className="filter-trigger is-on" onClick={() => onApply(res.best)}>Appliquer au produit</button>
              )}
          </p>
          {res.alternatives.length > 0 && (
            <>
              <h3 className="group-title">Alternatives</h3>
              <div className="term-table-wrap">
                <table className="term-table optimizer-alternatives">
                  <thead>
                    <tr>
                      <th scope="col">Paramètres</th>
                      {metrics.map((m) => <th key={m} scope="col" className="num">{metricLabel(m)}</th>)}
                      <th scope="col"><span className="visually-hidden">Action</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {res.alternatives.map((p, i) => (
                      <tr key={i}>
                        <td>{Object.entries(p.params).map(([axis, v]) => `${label(axis)} ${heading(axis as ProductAxis, v!)}`).join(' · ')}</td>
                        {metrics.map((m) => <td key={m} className="num">{value(m, metricOf(p, m))}</td>)}
                        <td><button type="button" className="filter-trigger" onClick={() => onApply(p)}>Appliquer</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          <p className="micro product-source">
            {formatNumber(res.tried, 0)} combinaison{res.tried > 1 ? 's' : ''} essayée{res.tried > 1 ? 's' : ''},{' '}
            {formatNumber(res.feasible, 0)} respecte{res.feasible > 1 ? 'nt' : ''} les contraintes ; simulation de référence du
            produit, au taux de chaque maturité. {PRODUCT_DISCLAIMER}
          </p>
        </section>
      )}
    </div>
  )
}

function ConstraintLine({ c, actual, label, value }: {
  c: OptConstraint; actual: number | null; label: string; value: (m: OptMetric, v: number | null) => string
}) {
  const gap = actual == null ? null : c.op === 'max' ? actual - c.value : c.value - actual
  const unit = c.metric === 'expected_life_years' ? ' an' : ' pts'
  return (
    <li>
      {label} {c.op === 'max' ? 'au plus' : 'au moins'} {value(c.metric, c.value)} : {value(c.metric, actual)}
      {gap != null && gap > 1e-9
        ? <span className="optimizer-unmet"> · écart {formatNumber(gap, 1)}{unit}</span>
        : ' · respectée'}
    </li>
  )
}
