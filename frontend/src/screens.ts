/**
 * Screens du Screener (spec screener-presets) : six screens prédéfinis, et screens enregistrés dans le
 * navigateur (`localStorage`), au format versionné et validé à la lecture.
 */
import type { Criterion, Match, MetricId, ScreenerSort, SortOrder } from './api'
import { newDraft, type CriterionDraft } from './criteria'
import { LIST_FIELD_BY_ID, METRIC_BY_ID } from './screenerCatalog'

export interface ScreenDef {
  id: string
  name: string
  match: Match
  /** Critères valides, dans l'unité de l'API (euros, %, ratio). */
  criteria: Criterion[]
  sort: ScreenerSort
  order: SortOrder
}

export interface Preset extends ScreenDef {
  description: string
}

export interface SavedScreen extends ScreenDef {
  savedAt: string
  /** Critères retirés à la lecture (indicateur disparu du catalogue) ; non enregistré. */
  ignored?: number
}

export const STORAGE_KEY = 'fundamentals.screens'
const VERSION = 1
export const MAX_SCREENS = 50
export const MAX_NAME = 60

const preset = (id: string, name: string, description: string, criteria: Criterion[]): Preset =>
  ({ id: `preset:${id}`, name, description, match: 'all', criteria, sort: 'marketCapEur', order: 'desc' })
const range = (metric: MetricId, min?: number, max?: number): Criterion =>
  ({ kind: 'range', metric, ...(min !== undefined && { min }), ...(max !== undefined && { max }) })

/** Screens prédéfinis : seuils figés par la spec screener-presets. Les choix d'une liste sont triés. */
export const PRESETS: Preset[] = [
  preset('value', 'Value', 'Peu chères au regard des bénéfices et des actifs, avec un dividende.', [
    range('pe', 0, 15), range('priceToBook', undefined, 2), range('dividendYield', 2)]),
  preset('yield', 'Rendement', 'Dividende élevé, porté par un bilan sain et un cours calme.', [
    range('dividendYield', 4), range('debtToEquity', undefined, 1.5), range('beta', undefined, 1)]),
  preset('garp', 'Croissance raisonnable (GARP)', 'Bénéfices en croissance, payés à un prix raisonnable.', [
    range('peg', 0, 1.5), range('earningsGrowth', 10), range('pe', undefined, 25)]),
  preset('momentum', 'Momentum', 'Cours en tendance haussière, proche de son plus haut annuel.', [
    range('perf3m', 10), range('fromMa200', 0), range('fromHigh52w', -10)]),
  preset('quality', 'Qualité', 'Rentables et peu endettées.', [
    range('returnOnEquity', 15), range('operatingMargin', 15), range('debtToEquity', undefined, 1)]),
  preset('favorites', 'Plébiscitées', 'Recommandées par de nombreux analystes, avec du potentiel.', [
    { kind: 'list', field: 'consensus', values: ['buy', 'strong_buy'] }, range('upsidePct', 15), range('analystCount', 10)]),
]

/** Nombre dans l'unité affichée : virgule décimale et vrai signe moins, comme on le saisirait. */
function displayNumber(v: number): string {
  const text = String(Math.abs(v)).replace('.', ',')
  return v < 0 ? `−${text}` : text
}

/** Brouillons du constructeur, dans l'unité affichée (Md€ pour la capitalisation), à partir de critères de l'API. */
export function fromCriteria(criteria: Criterion[]): CriterionDraft[] {
  return criteria.map((c) => {
    const id = newDraft().id
    if (c.kind === 'list') return { id, kind: 'list', field: c.field, values: [...c.values] }
    const scale = METRIC_BY_ID[c.metric].unit === 'Md€' ? 1e9 : 1
    const text = (v?: number) => (v === undefined ? '' : displayNumber(v / scale))
    return { id, kind: 'range', metric: c.metric, min: text(c.min), max: text(c.max) }
  })
}

// --- Lecture et écriture --------------------------------------------------------------------

const isNumber = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)
const optionalNumber = (v: unknown) => v === undefined || isNumber(v)

/** Critère d'un screen enregistré : valide, `'unknown'` si son indicateur ou son champ a disparu, sinon `null`. */
function readCriterion(raw: unknown): Criterion | 'unknown' | null {
  if (typeof raw !== 'object' || raw === null) return null
  const c = raw as Record<string, unknown>
  if (c.kind === 'range') {
    if (typeof c.metric !== 'string' || !optionalNumber(c.min) || !optionalNumber(c.max)) return null
    if (c.min === undefined && c.max === undefined) return null
    if (!(c.metric in METRIC_BY_ID)) return 'unknown'
    return { kind: 'range', metric: c.metric as never, ...(c.min !== undefined && { min: c.min as number }), ...(c.max !== undefined && { max: c.max as number }) }
  }
  if (c.kind === 'list') {
    if (typeof c.field !== 'string' || !Array.isArray(c.values) || !c.values.every((v) => typeof v === 'string')) return null
    if (!(c.field in LIST_FIELD_BY_ID)) return 'unknown'
    return { kind: 'list', field: c.field as never, values: [...c.values] as string[] }
  }
  return null
}

function readScreen(raw: unknown): SavedScreen | null {
  if (typeof raw !== 'object' || raw === null) return null
  const s = raw as Record<string, unknown>
  if (typeof s.id !== 'string' || typeof s.name !== 'string' || typeof s.savedAt !== 'string') return null
  if (s.match !== 'all' && s.match !== 'any') return null
  if (s.order !== 'asc' && s.order !== 'desc') return null
  if (!Array.isArray(s.criteria)) return null
  const read = s.criteria.map(readCriterion)
  if (read.includes(null)) return null
  const criteria = read.filter((c): c is Criterion => c !== 'unknown')
  // Un tri sur un indicateur disparu revient au tri par défaut.
  const sort = s.sort === 'name' || (typeof s.sort === 'string' && s.sort in METRIC_BY_ID) ? s.sort as ScreenerSort : 'marketCapEur'
  const ignored = read.length - criteria.length
  return { id: s.id, name: s.name, match: s.match, criteria, sort, order: s.order, savedAt: s.savedAt, ...(ignored > 0 && { ignored }) }
}

function storage(): Storage | null {
  try {
    return window.localStorage
  } catch {
    return null
  }
}

/** Screens enregistrés, du plus récent au plus ancien. Une donnée illisible ou d'une autre version donne une liste vide. */
export function loadScreens(): SavedScreen[] {
  try {
    const raw = storage()?.getItem(STORAGE_KEY)
    if (!raw) return []
    const data = JSON.parse(raw) as { version?: unknown; screens?: unknown }
    if (data?.version !== VERSION || !Array.isArray(data.screens)) return []
    return data.screens.map(readScreen).filter((s): s is SavedScreen => s !== null)
      .sort((a, b) => b.savedAt.localeCompare(a.savedAt))
  } catch {
    return []
  }
}

/** Réécrit toute la liste ; `false` si le stockage est indisponible (navigation privée, quota). */
export function saveScreens(screens: SavedScreen[]): boolean {
  try {
    const store = storage()
    if (!store) return false
    const clean = screens.map(({ ignored: _ignored, ...s }) => s)
    store.setItem(STORAGE_KEY, JSON.stringify({ version: VERSION, screens: clean }))
    return true
  } catch {
    return false
  }
}

export const NAME_ERROR = `Nom de 1 à ${MAX_NAME} caractères`
export const LIMIT_ERROR = `${MAX_SCREENS} screens au plus : supprimez-en un pour enregistrer celui-ci`
export const TAKEN_ERROR = 'Un autre screen porte déjà ce nom'

/** Clé stable d'un screen (critères valides, combinaison, tri) : sert à détecter « modifié ». */
export function screenKey(s: Pick<ScreenDef, 'match' | 'criteria' | 'sort' | 'order'>): string {
  return JSON.stringify({ match: s.match, criteria: s.criteria, sort: s.sort, order: s.order })
}
