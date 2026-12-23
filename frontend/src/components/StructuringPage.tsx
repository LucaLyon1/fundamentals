import { Fragment, useEffect, useState, type ReactNode } from 'react'
import type {
  BacktestHorizon, BarrierObservation, BuilderArchetype, ContributionResult, ProductAxis, ProductConfig, ProductFrequency, ProductPrice, ProductUnderlying,
  StepDownFrequency,
} from '../api'
import { pegTone, upsideTone } from '../colorScale'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../format'
import {
  BUILDER_LABELS, FAMILIES, familyOf, fieldsOf, freeLetter, FREQUENCY_LABELS, hasFrequency, hasObservation, hasStepDown,
  maturityTerms, MAX_UNDERLYINGS, measureOf, DIVIDEND_SOURCE_LABELS, dividendError, PER_YEAR, PERIOD_NOUNS, PRODUCT_DISCLAIMER, productRequest, SENSITIVITY_FIELDS,
  switchArchetype, type NumericField, type ProductDraft, type ProductState, type UnderlyingPick, type VariantLetter,
} from '../product'
import { navigate, STRUCTURING_TABS, type StructuringTab } from '../router'
import type { ObservationRow } from '../terminalTypes'
import type { AddOutcome, BacktestState, MonteCarloState, OptimizerState } from '../useProduct'
import { useContribution, useProductDiagnosis, useProductPrice, useVariants } from '../useProduct'
import { BacktestPanel } from './BacktestPanel'
import { Link } from './Link'
import { MonteCarloPanel } from './MonteCarloPanel'
import { OptimizerPanel } from './OptimizerPanel'
import { ScheduleChart } from './ProductCharts'
import { ProductComparison } from './ProductComparison'
import { ProductSuggestions } from './ProductSuggestions'
import { ThemeBasket } from './ThemeBasket'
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
  /** Dividende saisi d'un sous-jacent, en texte. */
  onDividendChange: (ticker: string, text: string) => void
  onDraftChange: (draft: ProductDraft) => void
  onReset: () => void
  onReplace: (state: ProductState) => void
  monteCarlo: MonteCarloState
  backtest: BacktestState
  optimizer: OptimizerState
}

/** Onglet Structuration (specs product-builder, product-diagnosis, product-monte-carlo, product-report) : sous-onglets, puis le produit. */
export function StructuringPage({
  sub, config, configError, onRetryConfig, state, onAdd, onRemove, onDividendChange, onDraftChange, onReset, onReplace,
  monteCarlo, backtest, optimizer,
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
          product: <ProductBuilder config={config} state={state} onAdd={onAdd} onRemove={onRemove}
            onDividendChange={onDividendChange} onDraftChange={onDraftChange} monteCarlo={monteCarlo} variants={variants}
            backtestHorizon={backtest.horizon} />,
          optimisation: <OptimizerPanel config={config} state={state} opt={optimizer} onApply={onReplace} />,
          diagnosis: <ProductDiagnosis config={config} state={state} />,
          'monte-carlo': <MonteCarloPanel config={config} state={state} mc={monteCarlo} />,
          backtest: <BacktestPanel config={config} state={state} bt={backtest} />,
          comparison: <ProductComparison config={config} state={state} variants={variants.variants} onRemove={variants.remove}
            onResume={(v) => { onReplace(v.state); navigate('/structuration') }} />,
        }[sub]
        : !configError && <p className="empty" role="status">Chargement…</p>}
    </>
  )
}

function ProductBuilder({ config, state, onAdd, onRemove, onDividendChange, onDraftChange, monteCarlo, variants, backtestHorizon }: {
  config: ProductConfig; state: ProductState; onAdd: Props['onAdd']; onRemove: Props['onRemove']; backtestHorizon: BacktestHorizon
  onDividendChange: Props['onDividendChange']
  onDraftChange: Props['onDraftChange']; monteCarlo: MonteCarloState; variants: ReturnType<typeof useVariants>
}) {
  const priced = useProductPrice(state, config)
  const contribution = useContribution(state, config)
  // Probabilités de l'échéancier : celles du Diagnostic, sur la même simulation de référence gardée par le backend.
  const { diagnosis } = useProductDiagnosis(state, config)
  // Valeur ajoutée depuis les suggestions : sa ligne est mise en évidence 2 s (spec underlying-suggestions).
  const [added, setAdded] = useState<string | null>(null)
  useEffect(() => {
    if (added == null) return
    const timer = setTimeout(() => setAdded(null), ADDED_MS)
    return () => clearTimeout(timer)
  }, [added])
  return (
    <div className="product-builder">
      <Underlyings state={state} price={priced.price} loading={priced.loading} onAdd={onAdd} onRemove={onRemove}
        onDividendChange={onDividendChange} onRetry={priced.retry} added={added} contribution={contribution}>
        <ThemeBasket state={state} onAdd={(p) => { if (onAdd(p) === 'added') setAdded(p.ticker) }} />
        <ProductSuggestions config={config} state={state}
          onAdd={(p) => { if (onAdd(p) === 'added') setAdded(p.ticker) }}
          fair={priced.price ? priced.price.fairCouponPct ?? priced.price.fairParticipationPct ?? priced.price.fairPricePct : null} />
      </Underlyings>
      <div className="product-columns">
        <MechanismForm config={config} draft={state.draft} count={state.underlyings.length} errors={priced.errors}
          onChange={onDraftChange} request={priced.price?.error ? null : productRequest(state, config)} />
        <ProductResult state={state} price={priced.price} stale={priced.stale} error={priced.error}
          onRetry={priced.retry} observations={diagnosis?.stats?.observations ?? null} />
      </div>
      <KeepVariant request={priced.price?.error ? null : productRequest(state, config)} state={state} variants={variants} />
      <ReportButton config={config} state={state} mc={monteCarlo} horizon={backtestHorizon} />
    </div>
  )
}

// --- Sous-jacents ----------------------------------------------------------------------------

const absent = <span className="absent">{ABSENT}</span>
const text = (value: string | null) => value ?? absent

const ADDED_MS = 2000

function Underlyings({ state, price, loading, onAdd, onRemove, onDividendChange, onRetry, added, contribution, children }: {
  state: ProductState; price: ProductPrice | null; loading: boolean; onAdd: Props['onAdd']
  onRemove: Props['onRemove']; onDividendChange: Props['onDividendChange']; onRetry: () => void; added: string | null
  contribution: ContributionResult | null; children: ReactNode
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
          const outcome = onAdd({ ticker: r.ticker, name: r.name, exchange: r.exchange, kind: r.kind })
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
                    added={u.ticker === added} onDividendChange={(t) => onDividendChange(u.ticker, t)}
                    onRemove={() => { onRemove(u.ticker); setNotice(null) }} onRetry={onRetry} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      {contribution && <ContributionNote result={contribution} state={state} onRemove={onRemove} />}
      {children}
    </section>
  )
}

const CONTRIBUTION_WORDS = { coupon: 'coupon au pair', participation: 'participation au pair', price: 'prix juste' } as const

/** Valeurs qui n'apportent presque rien au produit (spec basket-contribution) : chiffres sans elles, et « Retirer ». */
function ContributionNote({ result, state, onRemove }: {
  result: ContributionResult; state: ProductState; onRemove: Props['onRemove']
}) {
  const idle = result.rows.filter((r) => r.negligible)
  if (!idle.length || result.measure == null) return null
  const word = CONTRIBUTION_WORDS[result.measure]
  const name = (t: string) => state.underlyings.find((u) => u.ticker === t)?.name ?? t
  const pct = (v: number | null) => formatPercent(v, 2) ?? ABSENT
  return (
    <div className="contribution-note" role="status" aria-label="Apport des valeurs">
      {idle.map((r) => {
        const gap = r.fairPct != null && result.fairPct != null ? r.fairPct - result.fairPct : null
        return (
          <p key={r.ticker}>
            <strong>{name(r.ticker)}</strong> n’apporte presque rien au produit : sans cette valeur, {word} {pct(r.fairPct)}
            {' '}au lieu de {pct(result.fairPct)}{gap != null && ` (${formatNumber(gap, 2, true)} ${Math.abs(gap) >= 2 ? 'pts' : 'pt'})`}, perte en capital
            {' '}{formatPercent(r.lossProbability, 1)} au lieu de {formatPercent(result.lossProbability, 1)}.
            {' '}<button type="button" className="filter-trigger" onClick={() => onRemove(r.ticker)}>Retirer {name(r.ticker)}</button>
          </p>
        )
      })}
    </div>
  )
}

function UnderlyingRow({ pick, data, loading, added, onDividendChange, onRemove, onRetry }: {
  pick: UnderlyingPick; data: ProductUnderlying | null; loading: boolean; added: boolean
  onDividendChange: (text: string) => void; onRemove: () => void; onRetry: () => void
}) {
  const rowClass = added ? 'is-added' : undefined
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
      <tr aria-busy={loading} className={rowClass}>
        {identity}
        {Array.from({ length: 7 }, (_, i) => <td key={i} className={i > 1 ? 'num' : ''}><span className="skeleton" aria-label={i === 0 ? 'Chargement' : undefined} /></td>)}
        {remove}
      </tr>
    )
  }
  if (data.status === 'unavailable') {
    return (
      <tr className={rowClass}>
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
  const index = data.kind === 'index'
  return (
    <tr className={rowClass}>
      {identity}
      <td>{text(data.currency)}</td>
      <td className="product-sector">{index ? 'Indice' : text(data.sector)}</td>
      <td className="num">{text(formatNumber(data.initialLevel, 2))}</td>
      <td className={index ? 'num' : tone(pegTone(data.peg))}>{index ? absent : text(formatNumber(data.peg, 1))}</td>
      <td className="num">{text(formatPercent(data.vol252, 1))}</td>
      <DividendCell pick={pick} data={data} onChange={onDividendChange} />
      <td className={index ? 'num' : tone(upsideTone(data.upsidePct))}>
        {index ? absent : text(formatPercent(data.upsidePct, 1, true))}
      </td>
      {remove}
    </tr>
  )
}

/**
 * Dividende retenu (spec product-builder) : champ compact, l'estimation en grisé tant que rien n'est saisi, et sa source
 * dessous ; une saisie hors bornes s'affiche sous la cellule et suspend le calcul.
 */
function DividendCell({ pick, data, onChange }: {
  pick: UnderlyingPick; data: ProductUnderlying; onChange: (text: string) => void
}) {
  const id = `product-dividend-${pick.ticker}`
  const error = dividendError(pick.dividendPct)
  const typed = (pick.dividendPct ?? '').trim() !== ''
  const estimate = data.dividendSource !== 'override' ? formatNumber(data.dividendYield ?? 0, 2) : null
  const source = typed && !error ? 'override' : data.dividendSource
  return (
    <td className="num product-dividend">
      <input id={id} className="bound-input product-dividend-input" inputMode="decimal" value={pick.dividendPct ?? ''}
        placeholder={estimate ?? ''} aria-label={`Dividende de ${pick.ticker}, en %`}
        aria-invalid={error ? true : undefined} aria-describedby={error ? `${id}-error` : `${id}-source`}
        onChange={(e) => onChange(e.target.value)} />
      {error
        ? <p className="criterion-error micro" id={`${id}-error`}>{error}</p>
        : source && <p className="micro product-dividend-source" id={`${id}-source`}>{DIVIDEND_SOURCE_LABELS[source]}</p>}
    </td>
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

const COUPON_HINTS: Partial<Record<BuilderArchetype, string>> = {
  autocall_phoenix: 'Versé à chaque observation où il est dû ; vide : coupon au pair',
  athena: 'Versé in fine, cumulé, au rappel ou à l’échéance',
  barrier_reverse_convertible: 'Versé à chaque observation, quoi qu’il arrive',
}

/** Champs qui ouvrent une matrice de sensibilité (spec product-sensitivity). */
export const SENSITIVITY_AXES: Partial<Record<NumericField, ProductAxis>> = {
  maturityMonths: 'maturity_months', autocallBarrierPct: 'autocall_barrier_pct', autocallStepDownPct: 'autocall_step_down_pct',
  couponBarrierPct: 'coupon_barrier_pct', protectionBarrierPct: 'protection_barrier_pct',
  capitalProtectionFloorPct: 'capital_protection_floor_pct', knockOutBarrierPct: 'knock_out_barrier_pct',
  rebatePct: 'rebate_pct', bonusLevelPct: 'bonus_level_pct', capPct: 'cap_pct',
}

/** Libellé et unité d'un champ ; la barrière du bonus porte son nom. */
function fieldLabel(f: NumericField, archetype: BuilderArchetype): string {
  if (f === 'protectionBarrierPct' && archetype === 'bonus_certificate') return 'Barrière du bonus'
  return FIELD_LABELS[f]
}
const FIELD_LABELS: Record<NumericField, string> = {
  maturityMonths: 'Maturité', autocallBarrierPct: 'Barrière de rappel', autocallStepDownPct: 'Dégressivité',
  couponBarrierPct: 'Barrière de coupon', protectionBarrierPct: 'Barrière de protection', couponRateAnnualPct: 'Coupon annuel',
  capitalProtectionFloorPct: 'Plancher', knockOutBarrierPct: 'Barrière désactivante', rebatePct: 'Rebate',
  bonusLevelPct: 'Bonus', capPct: 'Cap',
}
const FIELD_UNITS: Partial<Record<NumericField, string>> = { maturityMonths: 'mois', autocallStepDownPct: 'points' }

function MechanismForm({ config, draft, count, errors, onChange, request }: {
  config: ProductConfig; draft: ProductDraft; count: number; errors: Partial<Record<NumericField, string>>
  onChange: (d: ProductDraft) => void
  request: string | null // nul : produit incalculable, matrices désactivées
}) {
  const a = draft.archetype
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
    const row = SENSITIVITY_FIELDS[a].includes(f) ? SENSITIVITY_AXES[f] : undefined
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
      <Toggle label="Famille" value={familyOf(a)} options={FAMILIES.map(([f, label]) => [f, label])}
        onChange={(f) => onChange(switchArchetype(draft, config, FAMILIES.find(([id]) => id === f)![2][0]))} />
      <Toggle label="Produit" value={a}
        options={FAMILIES.find(([id]) => id === familyOf(a))![2].map((m) => [m, BUILDER_LABELS[m]])}
        onChange={(next) => onChange(switchArchetype(draft, config, next))} />
      {count > 1 && (
        <Toggle label="Panier" value={draft.basketMode}
          options={[['worst_of', 'Worst-of'], ['equally_weighted', 'Équipondéré']]}
          onChange={(basketMode) => set({ basketMode })} />
      )}
      {fieldsOf(a).map((f) => {
        const label = fieldLabel(f, a)
        const unit = FIELD_UNITS[f] ?? '%'
        const observation = hasObservation(a) && (f === 'protectionBarrierPct' || f === 'knockOutBarrierPct')
          && select<BarrierObservation>(label === 'Barrière de protection' ? 'Observation de la protection'
            : `Observation de la ${label.toLowerCase()}`, draft.barrierObservation,
            [['european', 'À maturité'], ['american', 'Continue']], (barrierObservation) => set({ barrierObservation }))
        switch (f) {
          case 'maturityMonths':
            return (
              <Fragment key={f}>
                {field(f, label, unit)}
                {hasFrequency(a) && (
                  <Field id="product-frequency" label="Observations">
                    {select('Fréquence d’observation', draft.observationFrequency,
                      (Object.keys(FREQUENCY_LABELS) as ProductFrequency[]).map((q) => [q, FREQUENCY_LABELS[q]]),
                      (observationFrequency) => set({ observationFrequency }))}
                  </Field>
                )}
              </Fragment>
            )
          case 'autocallStepDownPct':
            return hasStepDown(a) && <Fragment key={f}>{field(f, label, unit,
              select<StepDownFrequency>('Fréquence de la dégressivité', draft.autocallStepDownFrequency,
                [['observation', 'Par constat'], ['annual', 'Annuelle']], (autocallStepDownFrequency) => set({ autocallStepDownFrequency })),
              'Baisse de la barrière de rappel')}</Fragment>
          case 'couponBarrierPct':
            return <Fragment key={f}>{field(f, label, unit,
              <label className="product-check">
                <input type="checkbox" checked={draft.memoryCoupon} onChange={(e) => set({ memoryCoupon: e.target.checked })} />
                Effet mémoire
              </label>)}</Fragment>
          case 'couponRateAnnualPct':
            return (
              <Field key={f} id="product-couponRateAnnualPct" label={label} unit="%" error={errors.couponRateAnnualPct}
                hint={COUPON_HINTS[a]}>
                {input('couponRateAnnualPct', 'au pair')}
              </Field>
            )
          case 'rebatePct':
            return <Fragment key={f}>{field(f, label, unit, undefined, 'Versé à l’échéance si la barrière est touchée')}</Fragment>
          default:
            return <Fragment key={f}>{field(f, label, unit, observation || undefined)}</Fragment>
        }
      })}
      {sensitivity && request && (
        <SensitivityDialog request={request} row={sensitivity.row} archetype={a}
          axes={SENSITIVITY_FIELDS[a].map((f) => SENSITIVITY_AXES[f]!)} onClose={close} />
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
  const per = terms?.observationFrequency ? PER_YEAR[terms.observationFrequency] : 1
  const measure = terms ? measureOf(terms.archetype) : 'coupon'
  return (
    <section className={`panel product-result${stale ? ' is-stale' : ''}`} aria-labelledby="result-title" aria-busy={stale}>
      <h2 className="section-title" id="result-title">Résultat</h2>
      {error && (
        <p className="topbar-error" role="alert">Calcul indisponible : {error} <button type="button" onClick={onRetry}>Réessayer</button></p>
      )}
      {!price && !error && <p className="empty" role="status">Calcul…</p>}
      {price?.underlyings.filter((u) => u.dividendSource === 'unknown').map((u) => (
        <p key={u.ticker} className="product-dividend-alert" role="status">
          Dividende de {u.ticker} inconnu : 0 % retenu, saisissez-le
        </p>
      ))}
      {price && terms && (
        <>
          {price.error
            ? <p className="product-impossible" role="status">Produit impossible à calculer : {price.error}.</p>
            : price.noFairValue
              ? (
                <p className="product-impossible" role="status">
                  {measure === 'participation' ? 'Aucune participation positive' : 'Aucun coupon positif'} ne ramène le produit au pair.
                </p>
              )
              : measure !== 'coupon' ? <MeasureFigures price={price} />
              : (
                <div className="product-figures">
                  <p className="group-title">Coupon au pair</p>
                  <p className="product-coupon num">{formatPercent(price.fairCouponPct, 2)} par an</p>
                  {per > 1 && terms.observationFrequency && (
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

/** Participation au pair, ou prix juste avec sa décote (sa prime) et le rendement d'un remboursement au cap. */
function MeasureFigures({ price }: { price: ProductPrice }) {
  const t = price.terms
  if (price.fairPricePct == null) {
    return (
      <div className="product-figures">
        <p className="group-title">Participation au pair</p>
        <p className="product-coupon num">{formatPercent(price.fairParticipationPct, 2)}</p>
        <p className="micro">de la hausse {t.basketMode === 'single' ? 'de la valeur' : 'du panier'} à l’échéance</p>
      </div>
    )
  }
  const p = price.fairPricePct
  const best = ((t.capPct ?? 100) / p) ** (12 / t.maturityMonths) * 100 - 100
  return (
    <div className="product-figures">
      <p className="group-title">Prix juste</p>
      <p className="product-coupon num">{formatPercent(p, 2)}</p>
      <p className="product-pair">
        <span>{p > 100 ? 'Prime' : 'Décote'}</span>
        <span className="num">{formatPercent(Math.abs(100 - p), 2)}</span>
      </p>
      <p className="product-pair">
        <span>Rendement maximal · remboursement au cap</span>
        <span className="num">{formatPercent(best, 2)} par an</span>
      </p>
    </div>
  )
}

function Schedule({ price, observations }: { price: ProductPrice; observations: ObservationRow[] | null }) {
  const t = price.terms
  const phoenix = t.archetype === 'autocall_phoenix'
  const recall = t.autocallBarrierPct != null
  const stepDown = t.autocallStepDownPct
    ? `, dégressivité ${formatNumber(t.autocallStepDownPct, 1)} point${t.autocallStepDownPct >= 2 ? 's' : ''} ${t.autocallStepDownFrequency === 'annual' ? 'par an' : 'par constat'}`
    : ''
  return (
    <>
      <p className="group-title product-schedule-title">
        Échéancier · {price.schedule.length} observation{price.schedule.length > 1 ? 's' : ''}
      </p>
      <p className="micro product-schedule-legend">
        {t.observationFrequency ? capitalize(FREQUENCY_LABELS[t.observationFrequency].toLowerCase()) : 'À l’échéance seulement'}
        , {years(t.maturityMonths)}{stepDown}
      </p>
      {observations && t.observationFrequency && <ScheduleChart rows={observations} phoenix={phoenix} />}
      <details className="product-schedule-table">
        <summary className="micro">Voir le tableau</summary>
        <table className="term-table product-schedule">
          <thead>
            <tr>
              <th scope="col" className="num">N°</th>
              <th scope="col" className="num">Mois</th>
              <th scope="col" className="num">{recall ? 'Rappel' : 'Paiement'}</th>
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
                    Échéance · {maturityTerms(t)}
                  </td>
                </tr>
              )
              : (
                <tr key={r.index}>
                  <td className="num">{r.index}</td>
                  <td className="num">{r.month}</td>
                  <td className="num">{recall ? level(r.autocallBarrierPct) : 'Coupon'}</td>
                  {phoenix && <td className="num">{level(r.couponBarrierPct)}</td>}
                </tr>
              )))}
          </tbody>
        </table>
      </details>
    </>
  )
}
