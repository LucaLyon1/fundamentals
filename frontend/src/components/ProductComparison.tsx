import type { ReactNode } from 'react'
import type { ProductConfig, ProductDiagnosis } from '../api'
import { ABSENT, formatPercent } from '../format'
import { FREQUENCY_LABELS, formatLife, type ProductState, type Variant, type VariantLetter } from '../product'
import { useProductDiagnosis } from '../useProduct'
import { ScheduleChart } from './ProductCharts'
import { ProfileCards } from './ProductDiagnosis'

interface Column {
  letter: 'A' | VariantLetter
  label: string
  state: ProductState
  variant: Variant | null
  diagnosis: ProductDiagnosis | null
  loading: boolean
  error: string | null
}

const pct = (v: string) => (v.trim() ? `${v.trim()} %` : ABSENT)
const months = (v: string) => {
  const m = Number(v)
  return !Number.isFinite(m) || m <= 0 ? ABSENT : m % 12 ? `${m} mois` : `${m / 12} an${m >= 24 ? 's' : ''}`
}

/** Paramètres comparés, lus dans le brouillon de chaque produit (texte affiché, comparé à celui de A). */
const PARAMETERS: [string, (s: ProductState) => string][] = [
  ['Sous-jacents', (s) => s.underlyings.map((u) => u.ticker).join(', ') || ABSENT],
  ['Mécanisme', (s) => (s.draft.archetype === 'athena' ? 'Athena' : 'Autocall Phoenix')],
  ['Panier', (s) => (s.underlyings.length < 2 ? 'Valeur seule' : s.draft.basketMode === 'worst_of' ? 'Worst-of' : 'Équipondéré')],
  ['Maturité', (s) => months(s.draft.values.maturityMonths)],
  ['Observations', (s) => FREQUENCY_LABELS[s.draft.observationFrequency]],
  ['Barrière de rappel', (s) => pct(s.draft.values.autocallBarrierPct)],
  ['Dégressivité', (s) => `${s.draft.values.autocallStepDownPct.trim() || '0'} pts ${s.draft.autocallStepDownFrequency === 'annual' ? 'par an' : 'par constat'}`],
  ['Barrière de coupon', (s) => (s.draft.archetype === 'autocall_phoenix'
    ? `${pct(s.draft.values.couponBarrierPct)}${s.draft.memoryCoupon ? ', mémoire' : ''}` : ABSENT)],
  ['Barrière de protection', (s) => `${pct(s.draft.values.protectionBarrierPct)} ${s.draft.barrierObservation === 'american' ? 'continue' : 'à maturité'}`],
  ['Coupon saisi', (s) => (s.draft.values.couponRateAnnualPct.trim() ? pct(s.draft.values.couponRateAnnualPct) : 'au pair')],
]

const value = (v: number | null | undefined, decimals: number) => formatPercent(v, decimals) ?? ABSENT
/** Résultats de la simulation de référence (spec product-diagnosis). */
const RESULTS: [string, (d: ProductDiagnosis) => string][] = [
  ['Coupon au pair', (d) => (d.stats?.fairCouponPct != null ? `${value(d.stats.fairCouponPct, 2)} par an` : ABSENT)],
  ['Valeur au coupon saisi', (d) => (d.stats?.valueAtCouponPct != null ? `${value(d.stats.valueAtCouponPct, 2)} du nominal` : ABSENT)],
  ['Rappel anticipé', (d) => value(d.stats?.earlyRecallProbability, 1)],
  ['Perte en capital', (d) => value(d.stats?.lossProbability, 1)],
  ['Perte moyenne en cas de perte', (d) => value(d.stats?.meanLossPct, 1)],
  ['Durée de vie espérée', (d) => (d.stats ? formatLife(d.stats.expectedLifeYears).years : ABSENT)],
  ['Part des coupons versés', (d) => value(d.stats?.couponRatio, 0)],
]

/**
 * Sous-onglet Comparaison (spec product-comparison) : le produit en cours (A) et les variantes gardées, en colonnes.
 * Quatre colonnes au plus, donc quatre diagnostics appelés à chaque rendu (une colonne absente n'envoie rien) : le nombre
 * d'appels de hooks reste fixe.
 */
export function ProductComparison({ config, state, variants, onRemove, onResume }: {
  config: ProductConfig; state: ProductState; variants: Variant[]
  onRemove: (letter: VariantLetter) => void; onResume: (variant: Variant) => void
}) {
  const calls = [
    useProductDiagnosis(state, config),
    useProductDiagnosis(variants[0]?.state ?? null, config),
    useProductDiagnosis(variants[1]?.state ?? null, config),
    useProductDiagnosis(variants[2]?.state ?? null, config),
  ]
  if (variants.length === 0) {
    return (
      <p className="empty" role="status">
        Gardez une variante depuis le sous-onglet Produit pour la comparer au produit en cours.
      </p>
    )
  }
  const columns: Column[] = [
    { letter: 'A' as const, label: 'En cours', state, variant: null },
    ...variants.map((v) => ({ letter: v.letter, label: `Variante ${v.letter}`, state: v.state, variant: v })),
  ].map((c, i) => ({
    // Un résultat périmé est celui d'un autre produit (variante retirée, colonnes décalées) : on ne l'affiche pas.
    ...c, diagnosis: calls[i].stale ? null : calls[i].diagnosis, loading: calls[i].loading,
    error: calls[i].error ?? (calls[i].stale ? null : calls[i].diagnosis?.error) ?? (calls[i].errors && Object.keys(calls[i].errors).length ? 'paramètres invalides' : null),
  }))
  const reference = columns[0]
  return (
    <section className="panel product-comparison" aria-labelledby="comparison-title">
      <h2 className="section-title" id="comparison-title">Comparaison</h2>
      <div className="term-table-wrap">
        <table className="term-table comparison-table">
          <thead>
            <tr>
              <th scope="col"><span className="visually-hidden">Paramètre</span></th>
              {columns.map((c) => (
                <th key={c.letter} scope="col">
                  <span className="comparison-letter">{c.letter}</span> {c.label}
                  {c.error && <span className="micro comparison-error" role="status">Indisponible : {c.error}</span>}
                  {c.variant && (
                    <span className="comparison-actions">
                      <button type="button" className="filter-trigger" onClick={() => onResume(c.variant!)}
                        aria-label={`Reprendre la variante ${c.letter}`}>Reprendre</button>
                      <button type="button" className="screen-action" onClick={() => onRemove(c.variant!.letter)}
                        aria-label={`Retirer la variante ${c.letter}`} title="Retirer">×</button>
                    </span>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {PARAMETERS.map(([label, read]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {columns.map((c) => {
                  const text = read(c.state)
                  // A est marqué dès qu'une variante en diffère ; une variante, quand elle diffère de A.
                  const different = c === reference
                    ? columns.some((o) => o !== reference && read(o.state) !== text)
                    : text !== read(reference.state)
                  const why = c === reference ? 'différent d’une variante' : 'différent du produit en cours'
                  return (
                    <td key={c.letter} className={different ? 'is-different' : undefined}
                      aria-label={different ? `${text}, ${why}` : undefined}>{text}</td>
                  )
                })}
              </tr>
            ))}
            <tr className="comparison-group"><th scope="rowgroup" colSpan={columns.length + 1}>Simulation de référence</th></tr>
            {RESULTS.map(([label, read]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {columns.map((c) => (
                  <td key={c.letter} className={`num${c.loading ? ' is-stale' : ''}`}>
                    {cell(c, read)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3 className="group-title comparison-subtitle">Profil du produit</h3>
      {columns.map((c) => (
        <div key={c.letter} className="comparison-profile" role="group" aria-label={`Profil · ${c.label}`}>
          <p className="micro comparison-caption"><span className="comparison-letter">{c.letter}</span> {c.label}</p>
          {!c.error && c.diagnosis?.profile
            ? <ProfileCards profile={c.diagnosis.profile} worstOf={c.diagnosis.terms.basketMode === 'worst_of'} aligned />
            : <p className="micro">{c.error ? ABSENT : 'Calcul…'}</p>}
        </div>
      ))}
      <h3 className="group-title comparison-subtitle">Échéanciers</h3>
      <div className="comparison-schedules" style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(0, 1fr))` }}>
        {columns.map((c) => (
          <figure key={c.letter}>
            <figcaption className="micro"><span className="comparison-letter">{c.letter}</span> Échéancier · {c.label}</figcaption>
            {c.diagnosis?.stats
              ? <ScheduleChart rows={c.diagnosis.stats.observations} phoenix={c.state.draft.archetype === 'autocall_phoenix'} />
              : <p className="micro">{c.error ? ABSENT : 'Calcul…'}</p>}
          </figure>
        ))}
      </div>
      <p className="micro comparison-note">
        Valeur marquée : différente entre le produit en cours (A) et une variante. Chaque colonne reprend la simulation de référence de son
        produit (5 000 trajectoires, même graine).
      </p>
    </section>
  )
}

function cell(c: Column, read: (d: ProductDiagnosis) => string): ReactNode {
  if (c.error) return ABSENT
  if (!c.diagnosis) return <span className="micro">Calcul…</span>
  return read(c.diagnosis)
}
