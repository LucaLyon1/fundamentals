/** Formats de l'onglet Macro (spec macro-dashboard, design de add-macro-dashboard) : fonctions pures. */
import type { EconomySeries, MarketUnit } from './api'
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

type EconomyFormat = Pick<EconomySeries, 'frequency' | 'unit'>

/** Valeur d'un indicateur : % à 1 décimale (2 pour un taux directeur), milliers signés, points à 1 décimale. */
export function formatEconomyValue(s: EconomyFormat, value: number | null): string {
  if (value == null) return ABSENT
  if (s.unit === 'thousands') return withUnit(formatNumber(Math.round(value), 0, true), 'k')
  if (s.unit === 'points') return formatNumber(value, 1) ?? ABSENT
  return formatPercent(value, s.frequency === 'policy' ? 2 : 1) ?? ABSENT
}

/** Écart entre deux publications : pb pour un taux directeur, points de % (« pt ») pour un %, milliers, points. */
export function formatEconomyChange(s: EconomyFormat, value: number | null): string {
  if (value == null) return ABSENT
  if (s.frequency === 'policy') return withUnit(formatNumber(Math.round(value), 0, true), 'pb')
  if (s.unit === 'thousands') return withUnit(formatNumber(Math.round(value), 0, true), 'k')
  return withUnit(formatNumber(value, 1, true), 'pt')
}

/** Période : « oct 26 » (mensuel), « T3 26 » (trimestriel), « depuis le 29 oct 26 » (taux directeur). */
export function formatPeriod(s: Pick<EconomySeries, 'frequency'>, iso: string | null): string {
  if (!iso) return ABSENT
  const [year, month] = iso.split('-')
  if (s.frequency === 'policy') return `depuis le ${formatDate(iso)!.replace(/^0/, '')}`
  if (s.frequency === 'quarterly') return `T${Math.ceil(Number(month) / 3)} ${year.slice(-2)}`
  return `${MONTHS[Number(month) - 1]} ${year.slice(-2)}`
}
