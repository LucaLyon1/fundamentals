/**
 * Produit de l'onglet Structuration (spec product-builder) : brouillon du formulaire, défauts et bornes servis par
 * l'API, validation, paramètres envoyés, et conservation dans le navigateur.
 */
import type {
  BarrierObservation, BuilderArchetype, DividendSource, ProductBasketMode, ProductConfig, ProductFrequency, ProductParams,
  ProductTerms, StepDownFrequency,
} from './api'
import { formatNumber, formatPercent } from './format'

export const MAX_UNDERLYINGS = 10

export const PRODUCT_DISCLAIMER = 'Simulation indicative sur paramètres historiques, ni cotation d’émetteur ni conseil '
  + 'd’investissement. Hors marge de structuration, volatilité implicite, coûts de financement et ajustement quanto.'

/** Barrières du mécanisme à l'échéance, en clair : « protection 60 % à maturité », « cap 100 % ». */
export function maturityTerms(t: ProductTerms): string {
  const seen = t.barrierObservation === 'american' ? 'continue' : 'à maturité'
  const level = (v: number | null) => formatPercent(v, v != null && !Number.isInteger(v) ? 1 : 0)
  switch (t.archetype) {
    case 'capital_protected_note': return `plancher ${level(t.capitalProtectionFloorPct)}`
    case 'shark_fin':
      return `plancher ${level(t.capitalProtectionFloorPct)}, désactivation ${level(t.knockOutBarrierPct)} ${seen}, rebate ${level(t.rebatePct)}`
    case 'discount_certificate': return `cap ${level(t.capPct)}`
    case 'bonus_certificate':
      return `barrière ${level(t.protectionBarrierPct)} ${seen}, bonus ${level(t.bonusLevelPct)}, cap ${level(t.capPct)}`
    default: return `protection ${level(t.protectionBarrierPct)} ${seen}`
  }
}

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
  /** Action ou indice, repris de la recherche ; absent : une action. */
  kind?: 'stock' | 'index'
  /** Dividende saisi, en texte comme les autres champs ; vide ou absent : l'estimation (spec product-builder). */
  dividendPct?: string
}

export const DIVIDEND_BOUNDS = [0, 15] as const
export const DIVIDEND_SOURCE_LABELS: Record<DividendSource, string> = {
  yahoo: 'Yahoo', constituents: 'Constituants', override: 'Saisi', unknown: 'Inconnu',
}

/** Erreur du dividende saisi (spec product-builder, « Bornes et cohérence des paramètres ») ; `null` s'il est valide ou vide. */
export function dividendError(text: string | undefined): string | null {
  const value = parseNumber(text ?? '')
  if (value == null) return null
  if (Number.isNaN(value)) return 'Nombre attendu'
  const [lo, hi] = DIVIDEND_BOUNDS
  return value < lo || value > hi ? `dividende : de ${lo} à ${hi} %` : null
}

/** Dividendes saisis et valides, par ticker. */
function dividendsOf(underlyings: UnderlyingPick[]): Record<string, number> {
  return Object.fromEntries(underlyings.flatMap((u) => {
    const value = parseNumber(u.dividendPct ?? '')
    return value == null || dividendError(u.dividendPct) ? [] : [[u.ticker, value]]
  }))
}

/** Champs numériques saisis en texte : une frappe partielle (« 1 », « 2, ») n'est pas perdue. */
export type NumericField =
  | 'maturityMonths' | 'autocallBarrierPct' | 'autocallStepDownPct' | 'couponBarrierPct' | 'protectionBarrierPct'
  | 'couponRateAnnualPct' | 'capitalProtectionFloorPct' | 'knockOutBarrierPct' | 'rebatePct' | 'bonusLevelPct'
  | 'capPct'

/** Familles des mécanismes et leurs produits, dans l'ordre (spec product-mechanisms). */
export type Family = 'yield' | 'protection' | 'participation'
export const FAMILIES: [Family, string, BuilderArchetype[]][] = [
  ['yield', 'Rendement', ['autocall_phoenix', 'athena', 'barrier_reverse_convertible', 'discount_certificate']],
  ['protection', 'Protection', ['capital_protected_note', 'shark_fin']],
  ['participation', 'Participation', ['bonus_certificate']],
]
export const BUILDER_LABELS: Record<BuilderArchetype, string> = {
  autocall_phoenix: 'Autocall Phoenix', athena: 'Athena', barrier_reverse_convertible: 'Reverse convertible',
  discount_certificate: 'Discount', capital_protected_note: 'Capital protégé', shark_fin: 'Shark fin',
  bonus_certificate: 'Bonus',
}
export function familyOf(archetype: BuilderArchetype): Family {
  return FAMILIES.find(([, , members]) => members.includes(archetype))![0]
}

/** Mesure au pair du mécanisme : coupon annuel, participation à la hausse ou prix juste. */
export type Measure = 'coupon' | 'participation' | 'price'
export function measureOf(archetype: BuilderArchetype): Measure {
  if (archetype === 'capital_protected_note' || archetype === 'shark_fin') return 'participation'
  if (archetype === 'discount_certificate' || archetype === 'bonus_certificate') return 'price'
  return 'coupon'
}

/** Champs chiffrés de chaque mécanisme, dans l'ordre du formulaire. */
const FIELDS: Record<BuilderArchetype, NumericField[]> = {
  autocall_phoenix: ['maturityMonths', 'autocallBarrierPct', 'autocallStepDownPct', 'couponBarrierPct',
    'protectionBarrierPct', 'couponRateAnnualPct'],
  athena: ['maturityMonths', 'autocallBarrierPct', 'autocallStepDownPct', 'protectionBarrierPct', 'couponRateAnnualPct'],
  barrier_reverse_convertible: ['maturityMonths', 'protectionBarrierPct', 'couponRateAnnualPct'],
  discount_certificate: ['maturityMonths', 'capPct'],
  capital_protected_note: ['maturityMonths', 'capitalProtectionFloorPct'],
  shark_fin: ['maturityMonths', 'capitalProtectionFloorPct', 'knockOutBarrierPct', 'rebatePct'],
  bonus_certificate: ['maturityMonths', 'protectionBarrierPct', 'bonusLevelPct', 'capPct'],
}
/** Paramètres à icône « Sensibilité » (spec product-sensitivity), dans l'ordre du choix des colonnes ; le premier autre
 * que la maturité est l'axe par défaut des lignes de maturité. */
export const SENSITIVITY_FIELDS: Record<BuilderArchetype, NumericField[]> = {
  autocall_phoenix: ['protectionBarrierPct', 'couponBarrierPct', 'autocallBarrierPct', 'autocallStepDownPct', 'maturityMonths'],
  athena: ['protectionBarrierPct', 'autocallBarrierPct', 'autocallStepDownPct', 'maturityMonths'],
  barrier_reverse_convertible: ['protectionBarrierPct', 'maturityMonths'],
  discount_certificate: ['capPct', 'maturityMonths'],
  capital_protected_note: ['capitalProtectionFloorPct', 'maturityMonths'],
  shark_fin: ['capitalProtectionFloorPct', 'knockOutBarrierPct', 'rebatePct', 'maturityMonths'],
  bonus_certificate: ['protectionBarrierPct', 'bonusLevelPct', 'capPct', 'maturityMonths'],
}

/** Le mécanisme a-t-il une fréquence d'observation, une dégressivité, une barrière observée à maturité ou en continu ? */
export const hasFrequency = (a: BuilderArchetype) => FIELDS[a].includes('couponRateAnnualPct')
export const hasStepDown = (a: BuilderArchetype) => FIELDS[a].includes('autocallStepDownPct')
export const hasObservation = (a: BuilderArchetype) =>
  FIELDS[a].includes('protectionBarrierPct') || FIELDS[a].includes('knockOutBarrierPct')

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
    // Sans fréquence (observé à l'échéance) : celle du Phoenix reste dans le brouillon, sans être envoyée.
    observationFrequency: (d.observationFrequency ?? phoenix.observationFrequency) as ProductFrequency,
    autocallStepDownFrequency: (d.autocallStepDownFrequency ?? 'observation') as StepDownFrequency,
    memoryCoupon: Boolean(phoenix.memoryCoupon),
    barrierObservation: (d.barrierObservation ?? 'european') as BarrierObservation,
    values: {
      ...EMPTY_VALUES,
      ...Object.fromEntries(NUMERIC_FIELDS.map((f) => [f, text(d[f])])),
      couponBarrierPct: text(phoenix.couponBarrierPct),
      couponRateAnnualPct: '',
    },
  }
}

/**
 * Passage à un autre mécanisme (spec product-builder). D'une famille à l'autre : les défauts du nouveau mécanisme,
 * mode de panier gardé. Dans la famille : la fréquence prend son défaut, les paramètres communs saisis restent, et
 * ceux que le nouveau mécanisme ajoute prennent leur défaut.
 */
export function switchArchetype(draft: ProductDraft, config: ProductConfig, archetype: BuilderArchetype): ProductDraft {
  if (draft.archetype === archetype) return draft
  const fresh = defaultDraft(config, archetype)
  if (familyOf(archetype) !== familyOf(draft.archetype)) return { ...fresh, basketMode: draft.basketMode }
  // Valeur commune gardée seulement si le structureur l'a changée : un défaut de l'ancien mécanisme cède au nouveau.
  const before = defaultDraft(config, draft.archetype).values
  const kept = FIELDS[draft.archetype].filter((f) => draft.values[f] !== before[f])
  return {
    ...draft, archetype,
    observationFrequency: hasFrequency(archetype) ? fresh.observationFrequency : draft.observationFrequency,
    barrierObservation: hasObservation(draft.archetype) ? draft.barrierObservation : fresh.barrierObservation,
    values: Object.fromEntries(NUMERIC_FIELDS.map((f) => [f, kept.includes(f) ? draft.values[f] : fresh.values[f]]),
    ) as Record<NumericField, string>,
  }
}

const UNITS: Record<NumericField, string> = {
  maturityMonths: 'mois', autocallBarrierPct: '%', autocallStepDownPct: 'points', couponBarrierPct: '%',
  protectionBarrierPct: '%', couponRateAnnualPct: '%', capitalProtectionFloorPct: '%', knockOutBarrierPct: '%',
  rebatePct: '%', bonusLevelPct: '%', capPct: '%',
}
const NUMERIC_FIELDS = Object.keys(UNITS) as NumericField[]
export const EMPTY_VALUES = Object.fromEntries(NUMERIC_FIELDS.map((f) => [f, ''])) as Record<NumericField, string>

/** Champs en jeu pour le mécanisme, dans l'ordre du formulaire. */
export function fieldsOf(archetype: BuilderArchetype): NumericField[] {
  return FIELDS[archetype]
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
  const period = hasFrequency(draft.archetype) ? 12 / PER_YEAR[draft.observationFrequency] : 1
  if (months != null && (!Number.isInteger(months) || months % period)) {
    errors.maturityMonths = period === 1 ? 'Un nombre entier de mois' : `Un multiple de ${period} mois`
  }
  if (values.capPct != null && values.bonusLevelPct != null && values.capPct < values.bonusLevelPct) {
    errors.capPct = 'Ne peut être sous le bonus'
  }
  if (draft.archetype === 'autocall_phoenix' && values.couponBarrierPct != null && values.autocallBarrierPct != null
    && values.couponBarrierPct > values.autocallBarrierPct) {
    errors.couponBarrierPct = 'Ne peut dépasser la barrière de rappel'
  }
  return errors
}

/** Paramètres envoyés, d'un brouillon valide. */
export function toParams(draft: ProductDraft, underlyings: number): ProductParams {
  const a = draft.archetype
  return {
    archetype: a,
    basketMode: underlyings > 1 ? draft.basketMode : 'single',
    ...Object.fromEntries(fieldsOf(a).map((f) => [f, parseNumber(draft.values[f]) ?? undefined])),
    ...(hasFrequency(a) ? { observationFrequency: draft.observationFrequency } : {}),
    ...(hasStepDown(a) ? { autocallStepDownFrequency: draft.autocallStepDownFrequency } : {}),
    ...(a === 'autocall_phoenix' ? { memoryCoupon: draft.memoryCoupon } : {}),
    ...(hasObservation(a) ? { barrierObservation: draft.barrierObservation } : {}),
  }
}

// --- Conservation dans le navigateur ---------------------------------------------------------

export const STORAGE_KEY = 'fundamentals.product.v1'

const ARCHETYPES = FAMILIES.flatMap(([, , members]) => members)
const MODES = ['worst_of', 'equally_weighted']
const FREQUENCIES = Object.keys(PER_YEAR)

/** Produit de la forme attendue (sous-jacents et brouillon complet). Un brouillon enregistré avant les nouveaux
 * mécanismes reçoit leurs champs, vides : ils ne servent qu'à ces mécanismes, qui les remplissent au passage. */
function validProduct(raw: ProductState | null | undefined): raw is ProductState {
  if (!raw || !Array.isArray(raw.underlyings) || raw.underlyings.length > MAX_UNDERLYINGS) return false
  const d = raw.draft
  if (d && typeof d.values === 'object' && d.values) d.values = { ...EMPTY_VALUES, ...d.values }
  return raw.underlyings.every((u) => typeof u?.ticker === 'string' && typeof u.name === 'string'
    && ['string', 'undefined'].includes(typeof u.dividendPct))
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
  if (state.underlyings.some((u) => dividendError(u.dividendPct))) return null
  const dividends = dividendsOf(state.underlyings)
  const params = toParams(state.draft, state.underlyings.length)
  return JSON.stringify({
    tickers: state.underlyings.map((u) => u.ticker),
    params: Object.keys(dividends).length ? { ...params, dividends } : params,
  })
}

/** Raison de ne rien calculer hors du sous-onglet Produit (Diagnostic, Monte Carlo) : aucun sous-jacent ou saisie invalide. */
export function productGate(state: ProductState, config: ProductConfig): string | null {
  if (state.underlyings.length === 0) return 'Ajoutez au moins un sous-jacent dans le sous-onglet Produit.'
  if (productRequest(state, config) == null) return 'Corrigez les paramètres du produit dans le sous-onglet Produit.'
  return null
}
