/** Formats de l'onglet Macro (spec macro-dashboard, design de add-macro-dashboard) : fonctions pures. */
import type { EconomySeries, MarketSeries, MarketUnit, ValuationSeries } from './api'
import { ABSENT, formatDate, formatNumber, formatPercent, MONTHS } from './format'

const NBSP = ' ' // avant l'unité, comme avant le signe % de format.ts

const withUnit = (n: string | null, unit: string) => (n == null ? ABSENT : `${n}${NBSP}${unit}`)

/** Niveau d'une série de marché : cours à 4 décimales sous 10 (EUR/USD 1,0921), 2 au-delà ; taux en % ;
 * écart de taux en pb entiers (FRED le publie en points de %). */
export function formatMarketLevel(unit: MarketUnit, value: number | null): string {
  if (value == null) return ABSENT
  if (unit === 'rate') return withUnit(formatNumber(value, 2), '%')
  if (unit === 'spread') return withUnit(formatNumber(Math.round(value * 100), 0), 'pb')
  return formatNumber(value, Math.abs(value) < 10 ? 4 : 2) ?? ABSENT
}

/** Variation non colorée : VIX en % à 1 décimale, taux et écarts en pb entiers, toujours signée. Les variations
 * de cours passent par `DayChange` (couleur et flèche). */
export function formatMarketChange(unit: MarketUnit, value: number | null): string {
  if (value == null) return ABSENT
  if (unit === 'rate' || unit === 'spread') return withUnit(formatNumber(Math.round(value), 0, true), 'pb')
  return formatPercent(value, 1, true) ?? ABSENT
}

type EconomyFormat = Pick<EconomySeries, 'frequency' | 'unit'> & { last?: number | null }

/** Points (confiance, règle de Sahm) : 2 décimales sous 10 (Sahm 0,37), 1 au-delà (Michigan 51,3). */
const pointDecimals = (v: number | null | undefined) => (Math.abs(v ?? 10) < 10 ? 2 : 1)

/** Valeur d'un indicateur : % à 1 décimale (2 pour un taux directeur), milliers signés, points, milliards de dollars
 * entiers (« 5 774 Md$ »), indice à 2 décimales (NFCI −0,41). */
export function formatEconomyValue(s: EconomyFormat, value: number | null): string {
  if (value == null) return ABSENT
  if (s.unit === 'thousands') return withUnit(formatNumber(Math.round(value), 0, true), 'k')
  if (s.unit === 'points') return formatNumber(value, pointDecimals(value)) ?? ABSENT
  if (s.unit === 'billions') return withUnit(formatNumber(Math.round(value), 0), 'Md$')
  if (s.unit === 'index') return formatNumber(value, 2) ?? ABSENT
  return formatPercent(value, s.frequency === 'policy' ? 2 : 1) ?? ABSENT
}

/** Écart entre deux publications : pb pour un taux directeur, points de % (« pt ») pour un %, milliers, points,
 * milliards de dollars (« +24 Md$ »), indice sans unité (« +0,01 »). */
export function formatEconomyChange(s: EconomyFormat, value: number | null): string {
  if (value == null) return ABSENT
  if (s.frequency === 'policy') return withUnit(formatNumber(Math.round(value), 0, true), 'pb')
  if (s.unit === 'thousands') return withUnit(formatNumber(Math.round(value), 0, true), 'k')
  if (s.unit === 'billions') return withUnit(formatNumber(Math.round(value), 0, true), 'Md$')
  if (s.unit === 'index') return formatNumber(value, 2, true) ?? ABSENT
  if (s.unit === 'points') return withUnit(formatNumber(value, pointDecimals(s.last), true), 'pt')
  return withUnit(formatNumber(value, 1, true), 'pt')
}

/** Période : « oct 26 » (mensuel), « T3 26 » (trimestriel), « 27 nov 26 » (hebdomadaire),
 * « depuis le 29 oct 26 » (taux directeur). */
export function formatPeriod(s: Pick<EconomySeries, 'frequency'>, iso: string | null): string {
  if (!iso) return ABSENT
  const [year, month] = iso.split('-')
  if (s.frequency === 'policy') return `depuis le ${formatDate(iso)!.replace(/^0/, '')}`
  if (s.frequency === 'weekly') return formatDate(iso)!
  if (s.frequency === 'quarterly') return `T${Math.ceil(Number(month) / 3)} ${year.slice(-2)}`
  return `${MONTHS[Number(month) - 1]} ${year.slice(-2)}`
}

// --- Valorisation -------------------------------------------------------------------

/** Valeur d'un indicateur de valorisation, aux décimales envoyées par l'API : « 39,4 », « 252,4 % », « 0,328 ». */
export function formatValuation(s: Pick<ValuationSeries, 'unit' | 'decimals'>, value: number | null): string {
  if (value == null) return ABSENT
  return (s.unit === 'percent' ? formatPercent(value, s.decimals) : formatNumber(value, s.decimals)) ?? ABSENT
}

/** « 97e centile », « 1er centile ». */
export function formatPercentile(p: number | null): string {
  if (p == null) return ABSENT
  return `${p}${p === 1 ? 'er' : 'e'} centile`
}

type Thresholds = Pick<ValuationSeries, 'decile1' | 'quartile1' | 'median' | 'quartile3' | 'decile9'>

/**
 * Position d'une valeur dans les quartiles de l'historique (spec macro-dashboard) : « 4e quartile · décile supérieur »,
 * « 2e quartile ». Bornes : Q1, la médiane et Q3 ouvrent leur quartile ; D9 et au-delà, D1 et en deçà, sont des
 * déciles extrêmes. `null` sans seuils.
 */
export function formatQuartilePosition(value: number | null, t: Thresholds): string | null {
  const { decile1, quartile1, median, quartile3, decile9 } = t
  if (value == null || decile1 == null || quartile1 == null || median == null || quartile3 == null || decile9 == null) {
    return null
  }
  const quartile = value < quartile1 ? '1er' : value < median ? '2e' : value < quartile3 ? '3e' : '4e'
  const decile = value >= decile9 ? ' · décile supérieur' : value <= decile1 ? ' · décile inférieur' : ''
  return `${quartile} quartile${decile}`
}

// --- Courbe des taux ----------------------------------------------------------------

/** Maturités de la courbe des taux, dans l'ordre des abscisses. La pente 10 ans – 2 ans n'en est pas une. */
export const MATURITIES = [
  { id: 'us3m', label: '3 mois' }, { id: 'us2y', label: '2 ans' }, { id: 'us5y', label: '5 ans' },
  { id: 'us10y', label: '10 ans' }, { id: 'us30y', label: '30 ans' },
] as const

/** Niveau de chaque maturité il y a 1 mois ou 1 an : niveau actuel diminué de sa variation (pb → %). `null` si l'un
 * des deux manque, ou si la maturité est absente. */
export function pastCurve(series: MarketSeries[], key: 'change1m' | 'change1y'): (number | null)[] {
  const byId = new Map(series.map((s) => [s.id, s]))
  return MATURITIES.map(({ id }) => {
    const s = byId.get(id)
    const change = s?.[key]
    return s?.last == null || change == null ? null : s.last - change / 100
  })
}
