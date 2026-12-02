import type { MacroPoint } from '../api'

const WIDTH = 96
const HEIGHT = 24
const PAD = 3 // le point final (rayon 1,5) ne doit pas être rogné

/**
 * Petite courbe sans axe (spec macro-dashboard) : trait neutre en Texte 2 et point final. Une courbe n'est ni
 * bonne ni mauvaise, elle n'est donc pas colorée (DESIGN.md). `label` résume la courbe pour les lecteurs d'écran.
 */
export function Sparkline({ points, label }: { points: MacroPoint[]; label: string }) {
  if (points.length < 2) return null
  const values = points.map((p) => p.value)
  const min = Math.min(...values)
  const span = Math.max(...values) - min || 1
  const x = (i: number) => PAD + (i / (points.length - 1)) * (WIDTH - 2 * PAD)
  const y = (v: number) => HEIGHT - PAD - ((v - min) / span) * (HEIGHT - 2 * PAD)
  const path = values.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join('')
  const last = values.length - 1
  return (
    <svg className="sparkline" width={WIDTH} height={HEIGHT} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={label}>
      <path d={path} />
      <circle cx={x(last)} cy={y(values[last])} r={1.5} />
    </svg>
  )
}
