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
  /**
   * Seuils historiques en repères horizontaux (D1, Q1, médiane, Q3, D9), compris dans l'échelle, avec des zones
   * ombrées entre eux. Leurs libellés sont en HTML, dans une gouttière à droite du tracé, pour ne pas être déformés.
   */
  levels?: Level[]
}

export interface Level {
  value: number
  /** « Q3 20,4 » : libellé court suivi de la valeur. */
  label: string
  kind: 'median' | 'quartile' | 'decile'
}

/** Écart minimal entre deux libellés de seuil, en % de la hauteur : ils ne se chevauchent pas. */
const LABEL_GAP = 11

/** Positions verticales des libellés, en % : à hauteur de leur repère, écartées au besoin, dans le cadre. */
function labelTops(tops: number[], gap = LABEL_GAP): number[] {
  const order = tops.map((t, i) => [t, i] as const).sort((a, b) => a[0] - b[0])
  const placed: number[] = []
  for (const [t] of order) placed.push(Math.max(t, placed.length ? placed[placed.length - 1] + gap : 0))
  // Débordement en bas : on remonte l'ensemble, sans passer au-dessus du cadre.
  const overflow = placed.length ? placed[placed.length - 1] - 100 : 0
  const shifted = overflow > 0 ? placed.map((t) => Math.max(0, t - overflow)) : placed
  const out = new Array<number>(tops.length)
  order.forEach(([, i], k) => { out[i] = shifted[k] })
  return out
}

/**
 * Petite courbe sans axe (spec macro-dashboard) : trait en Texte 2 et point final. En mode fluide, une aire en dégradé
 * sous le trait ; trait, point et aire prennent la couleur `--tone` de la carte qui la contient, s'il y en a une.
 */
export function Sparkline({ points, label, width = WIDTH, height = HEIGHT, fluid = false, reference = null, levels }: Props) {
  const gradientId = useId()
  if (points.length < 2) return null
  const values = points.map((p) => p.value)
  const scale = [...values, ...(reference == null ? [] : [reference]), ...(levels ?? []).map((l) => l.value)]
  const min = Math.min(...scale)
  const span = Math.max(...scale) - min || 1
  const x = (i: number) => PAD + (i / (points.length - 1)) * (width - 2 * PAD)
  const y = (v: number) => height - PAD - ((v - min) / span) * (height - 2 * PAD)
  const path = values.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join('')
  const last = values.length - 1
  const sorted = [...(levels ?? [])].sort((a, b) => a.value - b.value)
  const svg = (
    <svg className={`sparkline${fluid ? ' fluid' : ''}`} width={fluid ? '100%' : width} height={height}
      viewBox={`0 0 ${width} ${height}`} preserveAspectRatio={fluid ? 'none' : undefined} role="img" aria-label={label}>
      {sorted.slice(1).map((l, i) => (
        // Zones entre deux seuils : plus soutenues au centre (Q1 à Q3) qu'aux extrêmes (D1 à Q1, Q3 à D9).
        <rect key={`band-${l.kind}-${l.value}`} className={`sparkline-band${l.kind === 'decile' || sorted[i].kind === 'decile' ? '' : ' inner'}`}
          x={PAD} width={width - 2 * PAD} y={y(l.value)} height={Math.max(0, y(sorted[i].value) - y(l.value))} />
      ))}
      {sorted.map((l) => (
        <line key={`level-${l.kind}-${l.value}`} className={l.kind === 'median' ? 'sparkline-ref' : 'sparkline-level'}
          x1={PAD} x2={width - PAD} y1={y(l.value)} y2={y(l.value)} />
      ))}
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
  if (!sorted.length) return svg
  const tops = labelTops(sorted.map((l) => (y(l.value) / height) * 100))
  return (
    <div className="sparkline-levels">
      {svg}
      <ul className="sparkline-level-labels" aria-label="Seuils historiques">
        {sorted.map((l, i) => (
          <li key={l.label} className={`micro num level-${l.kind}`} style={{ top: `${tops[i]}%` }}>{l.label}</li>
        ))}
      </ul>
    </div>
  )
}
