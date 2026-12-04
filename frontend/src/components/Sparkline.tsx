import { useId } from 'react'
import type { MacroPoint } from '../api'

const WIDTH = 96
const HEIGHT = 24
const PAD = 3 // le point final (rayon 1,5) ne doit pas être rogné

interface Props {
  points: MacroPoint[]
  /** Résumé de la courbe pour les lecteurs d'écran. */
  label: string
  width?: number
  height?: number
  /** Prend la largeur de son conteneur : le tracé s'étire, le trait et le point final gardent leur taille. */
  fluid?: boolean
  /** Repère horizontal en tirets (médiane historique), compris dans l'échelle. */
  reference?: number | null
}

/**
 * Petite courbe sans axe (spec macro-dashboard) : trait en Texte 2 et point final. En mode fluide, une aire en dégradé
 * sous le trait ; trait, point et aire prennent la couleur `--tone` de la carte qui la contient, s'il y en a une.
 */
export function Sparkline({ points, label, width = WIDTH, height = HEIGHT, fluid = false, reference = null }: Props) {
  const gradientId = useId()
  if (points.length < 2) return null
  const values = points.map((p) => p.value)
  const scale = reference == null ? values : [...values, reference]
  const min = Math.min(...scale)
  const span = Math.max(...scale) - min || 1
  const x = (i: number) => PAD + (i / (points.length - 1)) * (width - 2 * PAD)
  const y = (v: number) => height - PAD - ((v - min) / span) * (height - 2 * PAD)
  const path = values.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join('')
  const last = values.length - 1
  return (
    <svg className={`sparkline${fluid ? ' fluid' : ''}`} width={fluid ? '100%' : width} height={height}
      viewBox={`0 0 ${width} ${height}`} preserveAspectRatio={fluid ? 'none' : undefined} role="img" aria-label={label}>
      {reference != null && (
        <line className="sparkline-ref" x1={PAD} x2={width - PAD} y1={y(reference)} y2={y(reference)} />
      )}
      {fluid && (
        <>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" className="sparkline-area-top" />
              <stop offset="1" className="sparkline-area-bottom" />
            </linearGradient>
          </defs>
          <path className="sparkline-area" fill={`url(#${gradientId})`}
            d={`${path}L${x(last).toFixed(1)},${height}L${x(0).toFixed(1)},${height}Z`} />
        </>
      )}
      <path className="sparkline-line" d={path} />
      {fluid
        // Segment de longueur nulle à bout rond : un disque que l'étirement du tracé ne déforme pas.
        ? <path className="sparkline-end" d={`M${x(last).toFixed(1)},${y(values[last]).toFixed(1)}h0`} />
        : <circle cx={x(last)} cy={y(values[last])} r={1.5} />}
    </svg>
  )
}
