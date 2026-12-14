/**
 * Produit de l'onglet Structuration (spec product-builder) : brouillon du formulaire, défauts et bornes servis par
 * l'API, validation, paramètres envoyés, et conservation dans le navigateur.
 */
import type {
  BarrierObservation, BuilderArchetype, ProductBasketMode, ProductConfig, ProductFrequency, ProductParams,
  StepDownFrequency,
} from './api'
import { formatNumber } from './format'

export const MAX_UNDERLYINGS = 10

export const PRODUCT_DISCLAIMER = 'Simulation indicative sur paramètres historiques, ni cotation d’émetteur ni conseil '
  + 'd’investissement. Hors marge de structuration, volatilité implicite, coûts de financement et ajustement quanto.'

/** Durée de vie en années à une décimale (« 1,4 an », « 2,3 ans ») et en mois arrondis (« 17 mois »). */
export function formatLife(years: number): { years: string; months: string } {
  const text = formatNumber(years, 1) ?? ''
  return { years: `${text} an${years >= 2 ? 's' : ''}`, months: `${Math.round(years * 12)} mois` }
}

/** Sous-jacent retenu : la place vient du résultat de recherche (l'API du produit ne la connaît pas). */
export interface UnderlyingPick {
  ticker: string
  name: string
  exchange: string | null
}

/** Champs numériques saisis en texte : une frappe partielle (« 1 », « 2, ») n'est pas perdue. */
export type NumericField =
  | 'maturityMonths' | 'autocallBarrierPct' | 'autocallStepDownPct' | 'couponBarrierPct' | 'protectionBarrierPct'
  | 'couponRateAnnualPct'

export interface ProductDraft {
  archetype: BuilderArchetype
  basketMode: Exclude<ProductBasketMode, 'single'>
  observationFrequency: ProductFrequency
  autocallStepDownFrequency: StepDownFrequency
  memoryCoupon: boolean
  barrierObservation: BarrierObservation
  values: Record<NumericField, string>
}

export interface ProductState {
  underlyings: UnderlyingPick[]
  draft: ProductDraft
}

export const FREQUENCY_LABELS: Record<ProductFrequency, string> = {
  monthly: 'Mensuelle', quarterly: 'Trimestrielle', semi_annual: 'Semestrielle', annual: 'Annuelle',
}
export const PER_YEAR: Record<ProductFrequency, number> = { monthly: 12, quarterly: 4, semi_annual: 2, annual: 1 }
/** « soit 0,70 % par mois » */
export const PERIOD_NOUNS: Record<ProductFrequency, string> = {
  monthly: 'mois', quarterly: 'trimestre', semi_annual: 'semestre', annual: 'an',
}

const fmt = (n: number) => String(n).replace('.', ',')

/** Nombre saisi à la française (« 7,5 ») ; `null` si vide, `NaN` si illisible. */
export function parseNumber(text: string): number | null {
  const t = text.trim().replace(/\s/g, '').replace(',', '.')
  if (t === '') return null
  return /^-?\d+(\.\d+)?$/.test(t) ? Number(t) : NaN
}

/** Brouillon par défaut d'un mécanisme, depuis les défauts du moteur ; coupon vide (au pair). */
export function defaultDraft(config: ProductConfig, archetype: BuilderArchetype = 'autocall_phoenix'): ProductDraft {
  const d = config.defaults[archetype]
  const phoenix = config.defaults.autocall_phoenix
  const text = (v: unknown) => (v == null ? '' : fmt(Number(v)))
  return {
    archetype,
    basketMode: 'worst_of',
    observationFrequency: d.observationFrequency as ProductFrequency,
    autocallStepDownFrequency: (d.autocallStepDownFrequency ?? 'observation') as StepDownFrequency,
    memoryCoupon: Boolean(phoenix.memoryCoupon),
    barrierObservation: d.barrierObservation as BarrierObservation,
    values: {
      maturityMonths: text(d.maturityMonths),
      autocallBarrierPct: text(d.autocallBarrierPct),
      autocallStepDownPct: text(d.autocallStepDownPct),
      couponBarrierPct: text(phoenix.couponBarrierPct),
      protectionBarrierPct: text(d.protectionBarrierPct),
      couponRateAnnualPct: '',
    },
  }
}

/** Passage à un autre mécanisme : la fréquence prend son défaut, les autres paramètres saisis restent. */
export function switchArchetype(draft: ProductDraft, config: ProductConfig, archetype: BuilderArchetype): ProductDraft {
  if (draft.archetype === archetype) return draft
  return {
    ...draft, archetype,
    observationFrequency: config.defaults[archetype].observationFrequency as ProductFrequency,
  }
}

const UNITS: Record<NumericField, string> = {
  maturityMonths: 'mois', autocallBarrierPct: '%', autocallStepDownPct: 'points', couponBarrierPct: '%',
  protectionBarrierPct: '%', couponRateAnnualPct: '%',
}

/** Champs en jeu pour le mécanisme : la barrière de coupon n'existe que pour le Phoenix. */
export function fieldsOf(archetype: BuilderArchetype): NumericField[] {
  return ['maturityMonths', 'autocallBarrierPct', 'autocallStepDownPct',
    ...(archetype === 'autocall_phoenix' ? ['couponBarrierPct' as const] : []), 'protectionBarrierPct',
    'couponRateAnnualPct']
}

/**
 * Erreurs de saisie, par champ (spec product-builder, « Bornes et cohérence des paramètres ») : mêmes bornes que le
 * moteur, maturité multiple de la période, barrière de coupon sous la barrière de rappel. Le coupon peut rester vide.
 */
export function draftErrors(draft: ProductDraft, config: ProductConfig): Partial<Record<NumericField, string>> {
  const errors: Partial<Record<NumericField, string>> = {}
  const values: Partial<Record<NumericField, number>> = {}
  for (const field of fieldsOf(draft.archetype)) {
    const value = parseNumber(draft.values[field])
    if (value == null) {
      if (field !== 'couponRateAnnualPct') errors[field] = 'Valeur requise'
      continue
    }
    if (Number.isNaN(value)) {
      errors[field] = 'Nombre attendu'
      continue
    }
    const [lo, hi] = config.bounds[field] ?? [-Infinity, Infinity]
    if (value < lo || value > hi) {
      errors[field] = `De ${fmt(lo)} à ${fmt(hi)} ${UNITS[field]}`
      continue
    }
    values[field] = value
  }
  const months = values.maturityMonths
  const period = 12 / PER_YEAR[draft.observationFrequency]
  if (months != null && (!Number.isInteger(months) || months % period)) {
    errors.maturityMonths = `Un multiple de ${period} mois`
  }
  if (draft.archetype === 'autocall_phoenix' && values.couponBarrierPct != null && values.autocallBarrierPct != null
    && values.couponBarrierPct > values.autocallBarrierPct) {
    errors.couponBarrierPct = 'Ne peut dépasser la barrière de rappel'
  }
  return errors
}

/** Paramètres envoyés, d'un brouillon valide. */
export function toParams(draft: ProductDraft, underlyings: number): ProductParams {
  const num = (field: NumericField) => parseNumber(draft.values[field]) ?? undefined
  const phoenix = draft.archetype === 'autocall_phoenix'
  return {
    archetype: draft.archetype,
    basketMode: underlyings > 1 ? draft.basketMode : 'single',
    maturityMonths: num('maturityMonths'),
    observationFrequency: draft.observationFrequency,
    autocallBarrierPct: num('autocallBarrierPct'),
    autocallStepDownPct: num('autocallStepDownPct'),
    autocallStepDownFrequency: draft.autocallStepDownFrequency,
    ...(phoenix ? { couponBarrierPct: num('couponBarrierPct'), memoryCoupon: draft.memoryCoupon } : {}),
    protectionBarrierPct: num('protectionBarrierPct'),
    barrierObservation: draft.barrierObservation,
    couponRateAnnualPct: num('couponRateAnnualPct'),
  }
}

// --- Conservation dans le navigateur ---------------------------------------------------------

export const STORAGE_KEY = 'fundamentals.product.v1'

const ARCHETYPES: BuilderArchetype[] = ['autocall_phoenix', 'athena']
const MODES = ['worst_of', 'equally_weighted']
const FREQUENCIES = Object.keys(PER_YEAR)
const NUMERIC_FIELDS = Object.keys(UNITS) as NumericField[]

/** Produit de la forme attendue (sous-jacents et brouillon complet). */
function validProduct(raw: ProductState | null | undefined): raw is ProductState {
  if (!raw || !Array.isArray(raw.underlyings) || raw.underlyings.length > MAX_UNDERLYINGS) return false
  const d = raw.draft
  return raw.underlyings.every((u) => typeof u?.ticker === 'string' && typeof u.name === 'string')
    && ARCHETYPES.includes(d?.archetype) && MODES.includes(d.basketMode) && FREQUENCIES.includes(d.observationFrequency)
    && ['observation', 'annual'].includes(d.autocallStepDownFrequency) && typeof d.memoryCoupon === 'boolean'
    && ['european', 'american'].includes(d.barrierObservation)
    && NUMERIC_FIELDS.every((f) => typeof d.values?.[f] === 'string')
}

/** Produit enregistré ; `null` s'il manque, est illisible ou d'une autre forme (on repart alors du défaut). */
export function loadProduct(storage: Storage = localStorage): ProductState | null {
  try {
    const raw = JSON.parse(storage.getItem(STORAGE_KEY) ?? 'null') as ProductState | null
    return validProduct(raw) ? raw : null
  } catch {
    return null
  }
}

// --- Variantes (spec product-comparison) ----------------------------------------------------------

export const VARIANTS_KEY = 'fundamentals.variants.v1'
export const VARIANT_LETTERS = ['B', 'C', 'D'] as const
export type VariantLetter = typeof VARIANT_LETTERS[number]
export interface Variant { letter: VariantLetter; state: ProductState }

/** Variantes gardées, dans l'ordre de leur lettre ; une entrée illisible est ignorée sans écarter les autres. */
export function loadVariants(storage: Storage = localStorage): Variant[] {
  try {
    const raw = JSON.parse(storage.getItem(VARIANTS_KEY) ?? '[]') as Variant[]
    if (!Array.isArray(raw)) return []
    const valid = raw.filter((v) => VARIANT_LETTERS.includes(v?.letter) && validProduct(v.state))
    return VARIANT_LETTERS.flatMap((l) => valid.find((v) => v.letter === l) ?? [])
  } catch {
    return []
  }
}

export function saveVariants(variants: Variant[], storage: Storage = localStorage): void {
  try {
    storage.setItem(VARIANTS_KEY, JSON.stringify(variants))
  } catch {
    // Stockage indisponible : les variantes vivent le temps de la session.
  }
}

/** Première lettre libre parmi B, C et D ; `null` à trois variantes. */
export function freeLetter(variants: Variant[]): VariantLetter | null {
  return VARIANT_LETTERS.find((l) => !variants.some((v) => v.letter === l)) ?? null
}

export function saveProduct(state: ProductState, storage: Storage = localStorage): void {
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify(state))
  } catch {
    // Stockage indisponible (navigation privée, quota) : le produit vit le temps de la session.
  }
}

/** Requête du produit (tickers et paramètres) si la saisie est complète et valide, sinon `null` : aussi son empreinte. */
export function productRequest(state: ProductState | null, config: ProductConfig | null): string | null {
  if (!state || !config || state.underlyings.length === 0) return null
  if (Object.keys(draftErrors(state.draft, config)).length > 0) return null
  return JSON.stringify({ tickers: state.underlyings.map((u) => u.ticker), params: toParams(state.draft, state.underlyings.length) })
}

/** Raison de ne rien calculer hors du sous-onglet Produit (Diagnostic, Monte Carlo) : aucun sous-jacent ou saisie invalide. */
export function productGate(state: ProductState, config: ProductConfig): string | null {
  if (state.underlyings.length === 0) return 'Ajoutez au moins un sous-jacent dans le sous-onglet Produit.'
  if (productRequest(state, config) == null) return 'Corrigez les paramètres du produit dans le sous-onglet Produit.'
  return null
}
