/** Formatage fr-FR (DESIGN.md) : fonctions pures, sans état. */

export const ABSENT = '—'
// Séparateur de milliers : espace fine U+2009, présente dans Archivo (U+202F n'y est pas et son glyphe de
// secours est quasi invisible). Les cellules chiffrées sont en `nowrap`, l'espace ne peut donc pas couper un nombre.
const THIN_SPACE = ' '
const NBSP = ' ' // avant le signe %
const MINUS = '−'

const formatters = new Map<string, Intl.NumberFormat>()

function formatter(decimals: number, signed: boolean): Intl.NumberFormat {
  const key = `${decimals}|${signed}`
  let f = formatters.get(key)
  if (!f) {
    f = new Intl.NumberFormat('fr-FR', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
      signDisplay: signed ? 'exceptZero' : 'auto',
    })
    formatters.set(key, f)
  }
  return f
}

/** Nombre à précision fixe, espace fine et vrai signe moins forcés. */
export function formatNumber(value: number | null | undefined, decimals: number, signed = false): string | null {
  if (value == null || !Number.isFinite(value)) return null
  return formatter(decimals, signed)
    .formatToParts(value)
    .map((p) => (p.type === 'group' ? THIN_SPACE : p.type === 'minusSign' ? MINUS : p.value))
    .join('')
}

export function formatPercent(value: number | null | undefined, decimals = 1, signed = false): string | null {
  const n = formatNumber(value, decimals, signed)
  return n == null ? null : `${n}${NBSP}%`
}

/** Montant en milliards (Cap.), 1 décimale. */
export function formatBillions(value: number | null | undefined): string | null {
  return value == null ? null : formatNumber(value / 1e9, 1)
}

/** Mois abrégés sur trois lettres, sans accent ni point : les dates d'une colonne gardent la même largeur. */
export const MONTHS = ['jan', 'fev', 'mar', 'avr', 'mai', 'jun', 'jul', 'aou', 'sep', 'oct', 'nov', 'dec'] as const

/** « JJ mmm AA » (« 11 dec 27 ») ; le jour garde ses deux chiffres pour l'alignement. */
function shortDate(year: string, month: string, day: string): string {
  return `${day.padStart(2, '0')} ${MONTHS[Number(month) - 1]} ${year.slice(-2)}`
}

/** Date ISO « AAAA-MM-JJ » → « JJ mmm AA » (sans conversion de fuseau). */
export function formatDate(iso: string | null | undefined): string | null {
  if (!iso) return null
  const [y, m, d] = iso.slice(0, 10).split('-')
  return shortDate(y, m, d)
}

/** Horodatage ISO → « JJ mmm AA HH:MM » en heure locale (ou dans `timeZone`). */
export function formatDateTime(iso: string | null | undefined, timeZone?: string): string | null {
  if (!iso) return null
  const parts = new Intl.DateTimeFormat('fr-FR', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false, timeZone,
  }).formatToParts(new Date(iso))
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? ''
  return `${shortDate(get('year'), get('month'), get('day'))} ${get('hour')}:${get('minute')}`
}

/** Âge d'un article (onglet News, en anglais) : « 12 min ago », « 3 h ago », puis la date au-delà d'un jour. */
export function formatAge(iso: string, now: number): string {
  const minutes = Math.floor((now - new Date(iso).getTime()) / 60_000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)} h ago`
  return formatDateTime(iso) ?? ''
}

export function orAbsent(text: string | null): string {
  return text ?? ABSENT
}

const SYMBOLS: Record<string, string> = { USD: '$', EUR: '€', GBP: '£', JPY: '¥', GBp: 'GBp' }

/** Unité affichée dans un en-tête de colonne. */
export function headerSymbol(currency: string): string {
  return SYMBOLS[currency] ?? currency
}

/** Devise des montants comptables (Cap., EPS) : les pence sont ramenés à la livre. */
export function accountsCurrency(quoteCurrency: string): string {
  return quoteCurrency === 'GBp' ? 'GBP' : quoteCurrency
}

/** Texte du bouton : « Nom » sans choix, « Nom : choix » pour un seul, « Nom · N » pour plusieurs. */
export function menuSummary(name: string, choices: string[]): string {
  if (choices.length === 0) return name
  if (choices.length === 1) return `${name} : ${choices[0]}`
  return `${name} · ${choices.length}`
}

const DAY_MS = 24 * 60 * 60 * 1000
const WEEKDAY = new Intl.DateTimeFormat('fr-FR', { weekday: 'long', timeZone: 'UTC' })
const MONTH_YEAR = new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric', timeZone: 'UTC' })

/** Date ISO (AAAA-MM-JJ) à minuit UTC : les écarts en jours ne dépendent pas du fuseau du navigateur. */
function utcDate(iso: string): Date {
  return new Date(`${iso.slice(0, 10)}T00:00:00Z`)
}

/**
 * En-tête d'un jour du calendrier (spec corporate-calendar) : « Aujourd'hui », « Demain » ou le jour de la semaine,
 * puis la date (« 1er décembre 2026 »), et l'écart « dans N jours » à partir de deux jours. `today` est la date
 * du jour renvoyée par l'API, pour rester cohérent avec son filtrage.
 */
export function dayLabel(iso: string, today: string): { title: string; relative: string | null } {
  const date = utcDate(iso)
  const diff = Math.round((date.getTime() - utcDate(today).getTime()) / DAY_MS)
  const weekday = WEEKDAY.format(date)
  const name = diff === 0 ? 'Aujourd’hui' : diff === 1 ? 'Demain' : weekday.charAt(0).toUpperCase() + weekday.slice(1)
  const day = date.getUTCDate()
  return {
    title: `${name} · ${day === 1 ? '1er' : day} ${MONTH_YEAR.format(date)}`,
    relative: diff >= 2 ? `dans ${diff} jours` : null,
  }
}

const CAP_SCALES = [
  { unit: 'T', size: 1e12 },
  { unit: 'Md', size: 1e9 },
  { unit: 'M', size: 1e6 },
] as const

const COMPACT = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: 0, maximumFractionDigits: 2 })

/** Arrondi à 3 chiffres significatifs : 5,167 → 5,17 ; 84,31 → 84,3 ; 843,2 → 843. */
function threeSignificant(n: number): number {
  if (n === 0) return 0
  const decimals = Math.max(0, 2 - Math.floor(Math.log10(Math.abs(n))))
  const factor = 10 ** decimals
  return Math.round(n * factor) / factor
}

function capSymbol(currency: string | null | undefined): string {
  if (!currency) return ''
  const code = accountsCurrency(currency)
  const symbol = SYMBOLS[code]
  return symbol && symbol !== code ? symbol : ` ${code}`
}

/**
 * Capitalisation compacte (spec screener-table, « Capitalisation compacte ») : 3 chiffres significatifs au plus,
 * sans zéro final, puis l'unité (M, Md, T) collée au symbole de la devise des comptes (« 5,17 T$ », « 950 M¥ »).
 * Une devise sans symbole s'écrit avec son code (« 84,3 Md CHF ») ; une devise inconnue donne l'unité seule.
 */
export function formatCap(value: number | null | undefined, currency: string | null | undefined): { number: string; unit: string } | null {
  if (value == null || !Number.isFinite(value)) return null
  // Plus grande échelle atteinte (M par défaut), puis l'échelle supérieure si l'arrondi atteint 1 000 (999,6 Md → 1 T).
  let i = CAP_SCALES.findIndex((s) => Math.abs(value) >= s.size)
  if (i === -1) i = CAP_SCALES.length - 1
  let rounded = threeSignificant(value / CAP_SCALES[i].size)
  if (Math.abs(rounded) >= 1000 && i > 0) {
    i -= 1
    rounded = threeSignificant(value / CAP_SCALES[i].size)
  }
  const number = COMPACT.formatToParts(rounded)
    .map((p) => (p.type === 'group' ? THIN_SPACE : p.type === 'minusSign' ? MINUS : p.value))
    .join('')
  return { number, unit: CAP_SCALES[i].unit + capSymbol(currency) }
}

// --- Saisie des bornes du Screener (spec stock-screener) ----------------------------------------

/** Espaces (y compris insécables et fines) et « € » retirés, minuscules, virgule et vrai moins normalisés. */
function normalizeInput(text: string): string {
  return text.replace(/[\s\u00a0\u2009\u202f€]/g, '').toLowerCase().replace(',', '.').replace('\u2212', '-')
}

const CAP_UNITS: Record<string, number> = {
  m: 1e6, mio: 1e6,
  md: 1e9, mds: 1e9, mrd: 1e9, b: 1e9, bn: 1e9,
  t: 1e12, tn: 1e12,
}
const CAP_INPUT = /^([+-]?\d+(?:\.\d+)?)(m|mio|md|mds|mrd|b|bn|t|tn)?$/
const BOUND_INPUT = /^([+-]?\d+(?:\.\d+)?)%?$/

/**
 * Capitalisation saisie → montant en euros, ou `null` si illisible. Sans unité, le nombre est en milliards.
 * « B » et « Bn » valent le *billion* anglais (10⁹) ; le mot français « billion » (10¹²) n'est pas reconnu.
 */
export function parseCap(text: string): number | null {
  const match = CAP_INPUT.exec(normalizeInput(text))
  if (!match) return null
  return Math.round(Number(match[1]) * CAP_UNITS[match[2] ?? 'md'])
}

/** Borne d'un pourcentage ou d'un ratio → nombre, ou `null` si illisible ; un « % » final est ignoré. */
export function parseBound(text: string): number | null {
  const match = BOUND_INPUT.exec(normalizeInput(text))
  return match ? Number(match[1]) : null
}
