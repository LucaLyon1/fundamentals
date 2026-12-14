import { useState, type ReactNode } from 'react'
import type {
  BarrierObservation, ProductAxis, ProductConfig, ProductFrequency, ProductPrice, ProductUnderlying,
  StepDownFrequency,
} from '../api'
import { pegTone, upsideTone } from '../colorScale'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../format'
import {
  freeLetter, FREQUENCY_LABELS, MAX_UNDERLYINGS, PER_YEAR, PERIOD_NOUNS, PRODUCT_DISCLAIMER, productRequest, switchArchetype, type NumericField,
  type ProductDraft,
  type ProductState, type UnderlyingPick, type VariantLetter,
} from '../product'
import { navigate, STRUCTURING_TABS, type StructuringTab } from '../router'
import type { ObservationRow } from '../terminalTypes'
import type { AddOutcome, MonteCarloState } from '../useProduct'
import { useProductDiagnosis, useProductPrice, useVariants } from '../useProduct'
import { Link } from './Link'
import { MonteCarloPanel } from './MonteCarloPanel'
import { ScheduleChart } from './ProductCharts'
import { ProductComparison } from './ProductComparison'
import { ProductSuggestions } from './ProductSuggestions'
import { ProductDiagnosis } from './ProductDiagnosis'
import { ReportButton } from './ProductReport'
import { SensitivityDialog } from './SensitivityDialog'
import { TickerSearchField } from './TickerSearchField'


interface Props {
  sub: StructuringTab
  config: ProductConfig | null
  configError: string | null
  onRetryConfig: () => void
  state: ProductState | null
  onAdd: (pick: UnderlyingPick) => AddOutcome
  onRemove: (ticker: string) => void
  onDraftChange: (draft: ProductDraft) => void
  onReset: () => void
  onReplace: (state: ProductState) => void
  monteCarlo: MonteCarloState
}

/** Onglet Structuration (specs product-builder, product-diagnosis, product-monte-carlo, product-report) : sous-onglets, puis le produit. */
export function StructuringPage({
  sub, config, configError, onRetryConfig, state, onAdd, onRemove, onDraftChange, onReset, onReplace, monteCarlo,
}: Props) {
  const variants = useVariants()
  return (
    <>
      <div className="structuring-head">
        <nav className="subtabs" aria-label="Étapes de la structuration">
          {STRUCTURING_TABS.map((t) => (
            <Link key={t.id} to={t.path} className="subtab" aria-current={t.id === sub ? 'page' : undefined}>{t.label}</Link>
          ))}
        </nav>
        {state && <button type="button" className="filter-trigger" onClick={onReset}>Nouveau produit</button>}
      </div>
      {configError && (
        <p className="topbar-error" role="alert">
          Données indisponibles : {configError} <button type="button" onClick={onRetryConfig}>Réessayer</button>
        </p>
      )}
      {config && state
        ? {
          product: <ProductBuilder config={config} state={state} onAdd={onAdd} onRemove={onRemove} onDraftChange={onDraftChange}
            monteCarlo={monteCarlo} variants={variants} />,
          diagnosis: <ProductDiagnosis config={config} state={state} />,
          'monte-carlo': <MonteCarloPanel config={config} state={state} mc={monteCarlo} />,
          comparison: <ProductComparison config={config} state={state} variants={variants.variants} onRemove={variants.remove}
            onResume={(v) => { onReplace(v.state); navigate('/structuration') }} />,
        }[sub]
        : !configError && <p className="empty" role="status">Chargement…</p>}
    </>
  )
}

function ProductBuilder({ config, state, onAdd, onRemove, onDraftChange, monteCarlo, variants }: {
  config: ProductConfig; state: ProductState; onAdd: Props['onAdd']; onRemove: Props['onRemove']
  onDraftChange: Props['onDraftChange']; monteCarlo: MonteCarloState; variants: ReturnType<typeof useVariants>
}) {
  const priced = useProductPrice(state, config)
  // Probabilités de l'échéancier : celles du Diagnostic, sur la même simulation de référence gardée par le backend.
  const { diagnosis } = useProductDiagnosis(state, config)
  return (
    <div className="product-builder">
      <Underlyings state={state} price={priced.price} loading={priced.loading} onAdd={onAdd} onRemove={onRemove}
        onRetry={priced.retry} />
      <ProductSuggestions config={config} state={state} fairCouponPct={priced.price?.fairCouponPct ?? null} onAdd={onAdd} />
      <div className="product-columns">
        <MechanismForm config={config} draft={state.draft} count={state.underlyings.length} errors={priced.errors}
          onChange={onDraftChange} request={priced.price?.error ? null : productRequest(state, config)} />
        <ProductResult state={state} price={priced.price} stale={priced.stale} error={priced.error}
          onRetry={priced.retry} observations={diagnosis?.stats?.observations ?? null} />
      </div>
      <KeepVariant request={priced.price?.error ? null : productRequest(state, config)} state={state} variants={variants} />
      <ReportButton config={config} state={state} mc={monteCarlo} />
    </div>
  )
}

// --- Sous-jacents ----------------------------------------------------------------------------

const absent = <span className="absent">{ABSENT}</span>
const text = (value: string | null) => value ?? absent

function Underlyings({ state, price, loading, onAdd, onRemove, onRetry }: {
  state: ProductState; price: ProductPrice | null; loading: boolean; onAdd: Props['onAdd']
  onRemove: Props['onRemove']; onRetry: () => void
}) {
  const [notice, setNotice] = useState<string | null>(null)
  const full = state.underlyings.length >= MAX_UNDERLYINGS
  const data = new Map(price?.underlyings.map((u) => [u.ticker, u]))
  const count = state.underlyings.length

  return (
    <section className="panel product-underlyings" aria-labelledby="underlyings-title">
      <div className="product-panel-head">
        <h2 className="section-title" id="underlyings-title">Sous-jacents</h2>
        <span className="micro num">{count} sur {MAX_UNDERLYINGS}</span>
      </div>
      <TickerSearchField
        disabledReason={full ? `${MAX_UNDERLYINGS} sous-jacents au plus` : null}
        notice={notice}
        onPick={(r) => {
          const outcome = onAdd({ ticker: r.ticker, name: r.name, exchange: r.exchange })
          setNotice(outcome === 'duplicate' ? `${r.ticker} est déjà dans la liste` : null)
        }}
      />
      {count === 0
        ? <p className="empty product-empty">Ajoutez de 1 à {MAX_UNDERLYINGS} valeurs : le produit se calcule à chaque modification.</p>
        : (
          <div className="term-table-wrap">
            <table className="term-table product-table">
              <thead>
                <tr>
                  <th scope="col">Société</th>
                  <th scope="col">Devise</th>
                  <th scope="col">Secteur</th>
                  <th scope="col" className="num">Niveau initial</th>
                  <th scope="col" className="num">PEG</th>
                  <th scope="col" className="num">Vol. 1 an (historique)</th>
                  <th scope="col" className="num">DIV%</th>
                  <th scope="col" className="num">Potentiel</th>
                  <th scope="col"><span className="visually-hidden">Retirer</span></th>
                </tr>
              </thead>
              <tbody>
                {state.underlyings.map((u) => (
                  <UnderlyingRow key={u.ticker} pick={u} data={data.get(u.ticker) ?? null} loading={loading}
                    onRemove={() => { onRemove(u.ticker); setNotice(null) }} onRetry={onRetry} />
                ))}
              </tbody>
            </table>
          </div>
        )}
    </section>
  )
}

function UnderlyingRow({ pick, data, loading, onRemove, onRetry }: {
  pick: UnderlyingPick; data: ProductUnderlying | null; loading: boolean; onRemove: () => void; onRetry: () => void
}) {
  const identity = (
    <th scope="row" className="product-name">
      <span className="company">
        <span className="company-name">{data?.name ?? pick.name}</span>
        <span className="micro">{pick.ticker}{pick.exchange ? ` · ${pick.exchange}` : ''}</span>
      </span>
    </th>
  )
  const remove = (
    <td className="product-remove">
      <button type="button" className="criterion-remove" aria-label={`Retirer ${pick.ticker}`} onClick={onRemove}>×</button>
    </td>
  )
  if (data == null) {
    // Pas encore de données : calcul en cours (ou à venir, saisie invalide).
    return (
      <tr aria-busy={loading}>
        {identity}
        {Array.from({ length: 7 }, (_, i) => <td key={i} className={i > 1 ? 'num' : ''}><span className="skeleton" aria-label={i === 0 ? 'Chargement' : undefined} /></td>)}
        {remove}
      </tr>
    )
  }
  if (data.status === 'unavailable') {
    return (
      <tr>
        {identity}
        <td colSpan={7}>
          <span className="product-unavailable">
            Données indisponibles <button type="button" onClick={onRetry}>Réessayer</button>
          </span>
        </td>
        {remove}
      </tr>
    )
  }
  const tone = (t: string | null) => (t ? `num tone-${t}` : 'num')
  return (
    <tr>
      {identity}
      <td>{text(data.currency)}</td>
      <td className="product-sector">{text(data.sector)}</td>
      <td className="num">{text(formatNumber(data.initialLevel, 2))}</td>
      <td className={tone(pegTone(data.peg))}>{text(formatNumber(data.peg, 1))}</td>
      <td className="num">{text(formatPercent(data.vol252, 1))}</td>
      <td className="num">{text(formatPercent(data.dividendYield ?? 0, 1))}</td>
      <td className={tone(upsideTone(data.upsidePct))}>{text(formatPercent(data.upsidePct, 1, true))}</td>
      {remove}
    </tr>
  )
}

// --- Mécanisme et paramètres -------------------------------------------------------------------

function Toggle<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: [T, string][]; onChange: (v: T) => void
}) {
  return (
    <div className="product-field">
      <span className="product-label">{label}</span>
      <div className="horizon" role="group" aria-label={label}>
        {options.map(([v, l]) => (
          <button key={v} type="button" className={`filter-trigger${v === value ? ' is-on' : ''}`} aria-pressed={v === value}
            onClick={() => onChange(v)}>{l}</button>
        ))}
      </div>
    </div>
  )
}

function Field({ id, label, unit, error, hint, action, children }: {
  id: string; label: string; unit?: string; error?: string; hint?: ReactNode; action?: ReactNode; children: ReactNode
}) {
  const name = <label className="product-label" htmlFor={id}>{label}</label>
  return (
    <div className="product-field">
      {action ? <div className="product-label-cell">{name}{action}</div> : name}
      <div className="product-control">
        {children}
        {unit && <span className="criterion-unit micro">{unit}</span>}
      </div>
      {error && <p className="criterion-error micro" id={`${id}-error`}>{error}</p>}
      {hint && !error && <p className="product-hint micro">{hint}</p>}
    </div>
  )
}

const COUPON_HINTS = {
  autocall_phoenix: 'Versé à chaque observation où il est dû ; vide : coupon au pair',
  athena: 'Versé in fine, cumulé, au rappel ou à l’échéance',
} as const

/** Champs qui ouvrent une matrice de sensibilité (spec product-sensitivity). */
const SENSITIVITY_AXES: Partial<Record<NumericField, ProductAxis>> = {
  maturityMonths: 'maturity_months', autocallBarrierPct: 'autocall_barrier_pct', autocallStepDownPct: 'autocall_step_down_pct',
  couponBarrierPct: 'coupon_barrier_pct', protectionBarrierPct: 'protection_barrier_pct',
}

function MechanismForm({ config, draft, count, errors, onChange, request }: {
  config: ProductConfig; draft: ProductDraft; count: number; errors: Partial<Record<NumericField, string>>
  onChange: (d: ProductDraft) => void
  request: string | null // nul : produit incalculable, matrices désactivées
}) {
  const phoenix = draft.archetype === 'autocall_phoenix'
  const [sensitivity, setSensitivity] = useState<{ row: ProductAxis; opener: HTMLButtonElement } | null>(null)
  const close = () => {
    sensitivity?.opener.focus()
    setSensitivity(null)
  }
  const set = (patch: Partial<ProductDraft>) => onChange({ ...draft, ...patch })
  const input = (field: NumericField, placeholder?: string) => (
    <input id={`product-${field}`} className="bound-input product-input" inputMode="decimal" value={draft.values[field]}
      placeholder={placeholder} aria-invalid={errors[field] ? true : undefined}
      aria-describedby={errors[field] ? `product-${field}-error` : undefined}
      onChange={(e) => set({ values: { ...draft.values, [field]: e.target.value } })} />
  )
  const sensitivityButton = (f: NumericField, label: string) => {
    const row = SENSITIVITY_AXES[f]
    return row && (
      <button type="button" className="screen-action product-sensitivity-open" disabled={!request}
        aria-label={`Sensibilité de ${label.toLowerCase()}`} title={`Sensibilité de ${label.toLowerCase()}`}
        onClick={(e) => setSensitivity({ row, opener: e.currentTarget })}>
        <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
          {[0, 4.5, 9].flatMap((x) => [0, 4.5, 9].map((y) => <rect key={`${x}-${y}`} x={x} y={y} width="3" height="3" rx="0.5" />))}
        </svg>
      </button>
    )
  }
  const field = (f: NumericField, label: string, unit: string, extra?: ReactNode, hint?: ReactNode) => (
    <Field id={`product-${f}`} label={label} error={errors[f]} hint={hint} action={sensitivityButton(f, label)}>
      {input(f)}
      <span className="criterion-unit micro">{unit}</span>
      {extra}
    </Field>
  )
  const select = <T extends string>(label: string, value: T, options: [T, string][], onPick: (v: T) => void) => (
    <select className="criterion-select product-select" aria-label={label} value={value}
      onChange={(e) => onPick(e.target.value as T)}>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  )

  return (
    <section className="panel product-form" aria-labelledby="mechanism-title">
      <h2 className="section-title" id="mechanism-title">Mécanisme</h2>
      <Toggle label="Produit" value={draft.archetype}
        options={[['autocall_phoenix', 'Autocall Phoenix'], ['athena', 'Athena']]}
        onChange={(a) => onChange(switchArchetype(draft, config, a))} />
      {count > 1 && (
        <Toggle label="Panier" value={draft.basketMode}
          options={[['worst_of', 'Worst-of'], ['equally_weighted', 'Équipondéré']]}
          onChange={(basketMode) => set({ basketMode })} />
      )}
      {field('maturityMonths', 'Maturité', 'mois')}
      <Field id="product-frequency" label="Observations">
        {select('Fréquence d’observation', draft.observationFrequency,
          (Object.keys(FREQUENCY_LABELS) as ProductFrequency[]).map((f) => [f, FREQUENCY_LABELS[f]]),
          (observationFrequency) => set({ observationFrequency }))}
      </Field>
      {field('autocallBarrierPct', 'Barrière de rappel', '%')}
      {field('autocallStepDownPct', 'Dégressivité', 'points',
        select<StepDownFrequency>('Fréquence de la dégressivité', draft.autocallStepDownFrequency,
          [['observation', 'Par constat'], ['annual', 'Annuelle']], (autocallStepDownFrequency) => set({ autocallStepDownFrequency })),
        'Baisse de la barrière de rappel')}
      {phoenix && field('couponBarrierPct', 'Barrière de coupon', '%',
        <label className="product-check">
          <input type="checkbox" checked={draft.memoryCoupon} onChange={(e) => set({ memoryCoupon: e.target.checked })} />
          Effet mémoire
        </label>)}
      {field('protectionBarrierPct', 'Barrière de protection', '%',
        select<BarrierObservation>('Observation de la protection', draft.barrierObservation,
          [['european', 'À maturité'], ['american', 'Continue']], (barrierObservation) => set({ barrierObservation })))}
      <Field id="product-couponRateAnnualPct" label="Coupon annuel" unit="%" error={errors.couponRateAnnualPct}
        hint={COUPON_HINTS[draft.archetype]}>
        {input('couponRateAnnualPct', 'au pair')}
      </Field>
      {sensitivity && request && (
        <SensitivityDialog request={request} row={sensitivity.row} phoenix={phoenix} onClose={close} />
      )}
    </section>
  )
}

// --- Variantes (spec product-comparison) ------------------------------------------------------------

function KeepVariant({ request, state, variants }: {
  request: string | null; state: ProductState; variants: ReturnType<typeof useVariants>
}) {
  // La confirmation ne vaut que pour le produit gardé : elle disparaît dès qu'il change.
  const [kept, setKept] = useState<{ letter: VariantLetter; request: string } | null>(null)
  const full = freeLetter(variants.variants) == null
  const reason = !request ? 'Produit incalculable : corrigez-le avant de le garder'
    : full ? 'Trois variantes au plus : retirez-en une dans la Comparaison' : undefined
  const keep = () => {
    const letter = variants.keep(state)
    if (letter && request) setKept({ letter, request })
  }
  return (
    <div className="product-variant">
      <button type="button" className="filter-trigger" disabled={reason != null} title={reason} onClick={keep}>
        Garder comme variante
      </button>
      {kept && kept.request === request && (
        <p className="micro" role="status">
          Variante {kept.letter} gardée · <Link to="/structuration/comparaison">Comparer</Link>
        </p>
      )}
    </div>
  )
}

// --- Résultat ----------------------------------------------------------------------------------

const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
/** Barrière : entière sans décimale (« 95 % »), sinon à une décimale (« 97,5 % »). */
const level = (v: number | null) => formatPercent(v, v != null && !Number.isInteger(v) ? 1 : 0)
const years = (months: number) => (months % 12 ? `${months} mois` : `${months / 12} an${months >= 24 ? 's' : ''}`)

function ProductResult({ state, price, stale, error, onRetry, observations }: {
  state: ProductState; price: ProductPrice | null; stale: boolean; error: string | null; onRetry: () => void
  observations: ObservationRow[] | null
}) {
  if (state.underlyings.length === 0) {
    return (
      <section className="panel product-result" aria-labelledby="result-title">
        <h2 className="section-title" id="result-title">Résultat</h2>
        <p className="empty">Ajoutez au moins un sous-jacent pour calculer le produit.</p>
      </section>
    )
  }
  const terms = price?.terms
  const coupon = terms?.couponRateAnnualPct ?? null
  const per = terms ? PER_YEAR[terms.observationFrequency] : 1
  return (
    <section className={`panel product-result${stale ? ' is-stale' : ''}`} aria-labelledby="result-title" aria-busy={stale}>
      <h2 className="section-title" id="result-title">Résultat</h2>
      {error && (
        <p className="topbar-error" role="alert">Calcul indisponible : {error} <button type="button" onClick={onRetry}>Réessayer</button></p>
      )}
      {!price && !error && <p className="empty" role="status">Calcul…</p>}
      {price && terms && (
        <>
          {price.error
            ? <p className="product-impossible" role="status">Produit impossible à calculer : {price.error}.</p>
            : price.noFairValue
              ? <p className="product-impossible" role="status">Aucun coupon positif ne ramène le produit au pair.</p>
              : (
                <div className="product-figures">
                  <p className="group-title">Coupon au pair</p>
                  <p className="product-coupon num">{formatPercent(price.fairCouponPct, 2)} par an</p>
                  {per > 1 && (
                    <p className="micro num">soit {formatPercent(price.fairCouponPct! / per, 2)} par {PERIOD_NOUNS[terms.observationFrequency]}</p>
                  )}
                  {coupon != null && price.valueAtCouponPct != null && (
                    <p className="product-pair">
                      <span>Valeur avec un coupon de {formatPercent(coupon, 2)}</span>
                      <span className="num">{formatPercent(price.valueAtCouponPct, 2)} du nominal</span>
                    </p>
                  )}
                </div>
              )}
          {price.rate && (
            <p className="product-pair">
              <span>Taux sans risque · {price.rate.label}</span>
              <span className="num">{formatPercent(price.rate.rate, 2)}</span>
            </p>
          )}
          {price.rate?.note && <p className="micro product-note">{price.rate.note}</p>}
          <Schedule price={price} observations={observations} />
          {price.provenance?.asOf && (
            <p className="micro product-source">
              Historiques au <span className="num">{formatDate(price.provenance.asOf)}</span>
              {price.provenance.stale && <span className="term-stale"> · périmé</span>}
            </p>
          )}
          <p className="micro product-disclaimer">{PRODUCT_DISCLAIMER}</p>
        </>
      )}
    </section>
  )
}

function Schedule({ price, observations }: { price: ProductPrice; observations: ObservationRow[] | null }) {
  const t = price.terms
  const phoenix = t.archetype === 'autocall_phoenix'
  const observation = t.barrierObservation === 'american' ? 'continue' : 'à maturité'
  const stepDown = t.autocallStepDownPct
    ? `, dégressivité ${formatNumber(t.autocallStepDownPct, 1)} point${t.autocallStepDownPct >= 2 ? 's' : ''} ${t.autocallStepDownFrequency === 'annual' ? 'par an' : 'par constat'}`
    : ''
  return (
    <>
      <p className="group-title product-schedule-title">
        Échéancier · {price.schedule.length} observation{price.schedule.length > 1 ? 's' : ''}
      </p>
      <p className="micro product-schedule-legend">
        {capitalize(FREQUENCY_LABELS[t.observationFrequency].toLowerCase())}, {years(t.maturityMonths)}{stepDown}
      </p>
      {observations && <ScheduleChart rows={observations} phoenix={phoenix} />}
      <details className="product-schedule-table">
        <summary className="micro">Voir le tableau</summary>
        <table className="term-table product-schedule">
          <thead>
            <tr>
              <th scope="col" className="num">N°</th>
              <th scope="col" className="num">Mois</th>
              <th scope="col" className="num">Rappel</th>
              {phoenix && <th scope="col" className="num">Coupon</th>}
            </tr>
          </thead>
          <tbody>
            {price.schedule.map((r) => (r.maturity
              ? (
                <tr key={r.index} className="product-maturity">
                  <td className="num">{r.index}</td>
                  <td className="num">{r.month}</td>
                  <td colSpan={phoenix ? 2 : 1} className="num">
                    Échéance · protection {level(t.protectionBarrierPct)} {observation}
                  </td>
                </tr>
              )
              : (
                <tr key={r.index}>
                  <td className="num">{r.index}</td>
                  <td className="num">{r.month}</td>
                  <td className="num">{level(r.autocallBarrierPct)}</td>
                  {phoenix && <td className="num">{level(r.couponBarrierPct)}</td>}
                </tr>
              )))}
          </tbody>
        </table>
      </details>
    </>
  )
}
