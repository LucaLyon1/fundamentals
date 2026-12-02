/** Fonctions pures du graphique de cours : variation, graduations et repères de mois. */
import type { PricePoint } from './api'

/** Variation en % entre la première et la dernière clôture. */
export function periodChange(history: PricePoint[]): number | null {
  if (history.length < 2 || history[0].close <= 0) return null
  return (history[history.length - 1].close / history[0].close - 1) * 100
}

const STEPS = [1, 2, 2.5, 5]

/** Plage de l'axe des cours : les cours extrêmes, élargis de 5 % de l'écart de chaque côté. */
export function paddedDomain(min: number, max: number): [number, number] {
  const pad = (max - min) * 0.05 || Math.abs(max) * 0.05 || 1
  return [min - pad, max + pad]
}

/**
 * Graduations « rondes » (pas de 1, 2, 2,5 ou 5 × 10ⁿ) comprises dans la plage élargie des cours : le plus
 * petit pas qui en donne au plus `maxTicks`. La marge de 5 % permet d'obtenir 4 à 6 graduations même quand
 * aucun pas rond ne tombe juste dans [min, max].
 */
export function niceTicks(rawMin: number, rawMax: number, maxTicks = 6): number[] {
  if (!Number.isFinite(rawMin) || !Number.isFinite(rawMax)) return []
  const [min, max] = paddedDomain(rawMin, rawMax)
  const span = max - min
  let magnitude = 10 ** Math.floor(Math.log10(span / maxTicks))
  for (;;) {
    for (const s of STEPS) {
      const step = s * magnitude
      const first = Math.ceil(min / step)
      const last = Math.floor(max / step)
      if (last - first + 1 <= maxTicks) {
        // Arrondi pour éviter 0,30000000000000004.
        return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toPrecision(12)))
      }
    }
    magnitude *= 10
  }
}

const MONTH = new Intl.DateTimeFormat('fr-FR', { month: 'short', timeZone: 'UTC' })

/** Repères de l'axe des dates : première séance de chaque mois (index dans la série, libellé « juin », « juil. »). */
export function monthTicks(dates: string[]): { index: number; label: string }[] {
  const ticks: { index: number; label: string }[] = []
  dates.forEach((d, i) => {
    if (i > 0 && d.slice(0, 7) === dates[i - 1].slice(0, 7)) return
    if (i === 0) return // le premier mois est souvent partiel : pas de repère au bord gauche
    ticks.push({ index: i, label: MONTH.format(new Date(`${d}T00:00:00Z`)) })
  })
  return ticks
}
