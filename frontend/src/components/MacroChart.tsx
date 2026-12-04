import { useEffect, useId, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { niceTicks } from '../chart'
import { ABSENT } from '../format'

/** Style d'une courbe : les trois états de la courbe des taux. */
export type CurveStyle = 'today' | 'month' | 'year'

export interface ChartSeries {
  label: string
  /** `x` : libellé de catégorie (maturité). */
  points: { x: string; value: number }[]
  style: CurveStyle
}

interface Props {
  /** Résumé pour les lecteurs d'écran. */
  label: string
  /** Les abscisses, dans l'ordre. */
  categories: string[]
  /** En-tête de la première colonne du tableau (« Maturité »). */
  xHeader: string
  series: ChartSeries[]
  format: (value: number) => string
  /** Rafraîchissement en cours : un squelette tant qu'aucune courbe n'est tracée. */
  loading?: boolean
}

/** Taille avant la première mesure (et dans les tests, sans `ResizeObserver`). */
const DEFAULT = { width: 640, height: 200 }
const PAD = { top: 12, right: 24, bottom: 24, left: 44 }

/**
 * Graphique de l'onglet Macro (courbe des taux) : courbes sur une même échelle et sur toute la taille de leur carte,
 * légende, réticule au survol et au clavier (flèches, Début, Fin), infobulle de l'abscisse avec chaque courbe, vue en
 * tableau repliable. Une courbe de moins de 2 points n'est pas tracée et la note la nomme.
 */
export function MacroChart({ label, categories: xs, xHeader, series, format, loading = false }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const tableId = useId()
  const [size, setSize] = useState(DEFAULT)
  const [active, setActive] = useState<number | null>(null)
  const [showData, setShowData] = useState(false)

  const drawn = series.filter((s) => s.points.length >= 2)
  const ready = drawn.length > 0 && xs.length >= 2

  useEffect(() => {
    const el = containerRef.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(([entry]) => setSize({
      width: Math.max(280, entry.contentRect.width), height: Math.max(160, entry.contentRect.height),
    }))
    observer.observe(el)
    return () => observer.disconnect()
  }, [ready])

  if (!ready) {
    return loading
      ? <span className="skeleton macro-chart-skeleton" aria-label="Chargement" />
      : <p className="micro macro-chart-note">Données indisponibles</p>
  }

  const { width, height } = size
  const missing = series.filter((s) => s.points.length < 2).map((s) => s.label)
  const grid = drawn.map((s) => {
    const byX = new Map(s.points.map((p) => [p.x, p.value]))
    return xs.map((v) => byX.get(v))
  })
  const values = grid.flat().filter((v): v is number => v != null)
  const ticks = niceTicks(Math.min(...values), Math.max(...values), 5)
  const lo = Math.min(ticks[0], ...values)
  const hi = Math.max(ticks[ticks.length - 1], ...values)
  const plotW = width - PAD.left - PAD.right
  const plotH = height - PAD.top - PAD.bottom
  const last = xs.length - 1
  const px = (i: number) => PAD.left + (i / last) * plotW
  const py = (v: number) => PAD.top + (1 - (v - lo) / (hi - lo || 1)) * plotH

  // Une maturité sans valeur coupe la courbe : un trou, pas un raccourci.
  const path = (row: (number | undefined)[]) => {
    let d = ''
    let open = false
    row.forEach((v, i) => {
      if (v == null) { open = false; return }
      d += `${open ? 'L' : 'M'}${px(i).toFixed(1)},${py(v).toFixed(1)}`
      open = true
    })
    return d
  }

  const nearest = (clientX: number, rect: DOMRect) =>
    Math.min(last, Math.max(0, Math.round(((clientX - rect.left - PAD.left) / plotW) * last)))
  const onPointerMove = (e: PointerEvent<SVGSVGElement>) => setActive(nearest(e.clientX, e.currentTarget.getBoundingClientRect()))
  const onKeyDown = (e: KeyboardEvent<SVGSVGElement>) => {
    const moves: Record<string, (a: number) => number> = {
      ArrowLeft: (a) => a - 1, ArrowRight: (a) => a + 1, Home: () => 0, End: () => last,
    }
    if (moves[e.key]) {
      e.preventDefault()
      setActive((a) => Math.min(last, Math.max(0, moves[e.key](a ?? last))))
    } else if (e.key === 'Escape') setActive(null)
  }

  return (
    <div className="macro-chart">
      <ul className="macro-chart-legend micro">
        {drawn.map((s) => <li key={s.label}><span className={`swatch s-${s.style}`} aria-hidden="true" />{s.label}</li>)}
      </ul>
      <div className="chart" ref={containerRef}>
        <svg width={width} height={height} role="img" aria-label={label} tabIndex={0} className="macro-chart-svg"
          onPointerMove={onPointerMove} onPointerLeave={() => setActive(null)}
          onFocus={() => setActive(last)} onBlur={() => setActive(null)} onKeyDown={onKeyDown}>
          {ticks.map((t) => (
            <g key={t} className="grid">
              <line x1={PAD.left} x2={PAD.left + plotW} y1={py(t)} y2={py(t)} />
              <text x={PAD.left - 8} y={py(t)} dy="0.32em" textAnchor="end">{format(t)}</text>
            </g>
          ))}
          {xs.map((v, i) => (
            <text key={v} className="axis-x" x={px(i)} y={height - 6} textAnchor="middle">{v}</text>
          ))}
          {drawn.map((s, k) => (
            <g key={s.label} className={`curve s-${s.style}`}>
              <path d={path(grid[k])} />
              {s.style === 'today' && grid[k].map((v, i) => (v == null ? null : <circle key={i} cx={px(i)} cy={py(v)} r={3} />))}
            </g>
          ))}
          {active != null && (
            <g className="crosshair">
              <line x1={px(active)} x2={px(active)} y1={PAD.top} y2={PAD.top + plotH} />
              {grid.map((row, k) => (row[active] == null ? null
                : <circle key={k} className={`s-${drawn[k].style}`} cx={px(active)} cy={py(row[active]!)} r={3.5} />))}
            </g>
          )}
        </svg>
        {active != null && (
          <div className="tooltip chart-tooltip macro-chart-tooltip" role="status"
            style={{ left: Math.min(px(active) + 12, width - 180), top: PAD.top }}>
            <span className="num">{xs[active]}</span>
            {drawn.map((s, k) => (
              <span key={s.label} className="num">{s.label} {grid[k][active] == null ? ABSENT : format(grid[k][active]!)}</span>
            ))}
          </div>
        )}
      </div>
      {missing.length > 0 && <p className="micro macro-chart-note">Non représenté : {missing.join(', ')}</p>}
      <button type="button" className="macro-chart-toggle micro" aria-expanded={showData} aria-controls={tableId}
        onClick={() => setShowData((v) => !v)}>
        {showData ? 'Masquer les données' : 'Voir les données'}
      </button>
      {showData && (
        <div className="chart-data" id={tableId}>
          <table>
            <thead>
              <tr>
                <th scope="col">{xHeader}</th>
                {drawn.map((s) => <th key={s.label} scope="col" className="num">{s.label}</th>)}
              </tr>
            </thead>
            <tbody>
              {xs.map((v, i) => (
                <tr key={v}>
                  <th scope="row" className="num">{v}</th>
                  {grid.map((row, k) => <td key={k} className="num">{row[i] == null ? ABSENT : format(row[i]!)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
