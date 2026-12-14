import { useEffect, useRef, useState } from 'react'
import type { ScreenerPoint } from '../api'
import { formatNumber, formatPercent } from '../format'
import { MAX_UNDERLYINGS } from '../product'
import { isPicked, type Selection } from './Selection'

const HEIGHT = 420
const PAD = { top: 24, right: 24, bottom: 40, left: 56 }
const DEFAULT_WIDTH = 960
const PEG_MAX = 4

type Plotted = ScreenerPoint & { peg: number; vol252: number }

function median(values: number[]): number {
  const s = [...values].sort((a, b) => a - b)
  const mid = s.length >> 1
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2
}

/** « 120 valeurs sur 150 · PEG négatif ou inconnu écarté » (spec stock-screener, « Valeurs absentes de la carte »). */
export function mapCount(shown: number, total: number): string {
  const n = `${shown} valeur${shown > 1 ? 's' : ''}`
  return shown < total ? `${n} sur ${total} · PEG négatif ou inconnu écarté` : n
}

/**
 * Carte PEG × volatilité 1 an des valeurs retenues (spec stock-screener) : PEG de 0 à 4 en abscisse (au-delà, au
 * bord droit, cercle vide), volatilité en ordonnée ; repères PEG 1 et médiane des points. Un point se survole ou
 * prend le focus (Tab, dans l'ordre du PEG) ; clic ou Entrée le coche pour la structuration.
 */
export function ScreenerMap({ points, selection }: { points: ScreenerPoint[]; selection?: Selection }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(DEFAULT_WIDTH)
  const [active, setActive] = useState<Plotted | null>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(480, entry.contentRect.width)))
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const plotted = points
    .filter((p): p is Plotted => p.peg != null && p.peg > 0 && p.vol252 != null)
    .sort((a, b) => a.peg - b.peg)
  const count = <p className="micro screener-map-count">{mapCount(plotted.length, points.length)}</p>
  if (plotted.length === 0) return <>{count}<p className="empty">Aucune valeur à placer sur la carte</p></>

  const vols = plotted.map((p) => p.vol252)
  const yMax = Math.max(10, Math.ceil(Math.max(...vols) / 10) * 10)
  const yStep = yMax > 60 ? 20 : 10
  const mid = median(vols)
  const plotW = width - PAD.left - PAD.right
  const plotH = HEIGHT - PAD.top - PAD.bottom
  const x = (peg: number) => PAD.left + (Math.min(peg, PEG_MAX) / PEG_MAX) * plotW
  const y = (vol: number) => PAD.top + (1 - vol / yMax) * plotH
  const offScale = plotted.some((p) => p.peg > PEG_MAX)
  const full = (selection?.picks.length ?? 0) >= MAX_UNDERLYINGS

  const toggle = (p: Plotted) => selection?.toggle({ ticker: p.ticker, name: p.name, exchange: null })
  const label = (p: Plotted) =>
    `${p.name} (${p.ticker}) · PEG ${formatNumber(p.peg, 2)}${p.peg > PEG_MAX ? ' hors échelle' : ''} · Vol. 1 an ${formatPercent(p.vol252, 1)}`

  return (
    <section className="screener-map" aria-label="Carte PEG × volatilité 1 an">
      {count}
      <div className="chart" ref={containerRef}>
        <svg width={width} height={HEIGHT} className="price-chart map-chart">
          {Array.from({ length: yMax / yStep + 1 }, (_, i) => i * yStep).map((t) => (
            <g key={`y${t}`} className="grid">
              <line x1={PAD.left} x2={PAD.left + plotW} y1={y(t)} y2={y(t)} />
              <text x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{t}</text>
            </g>
          ))}
          {[0, 1, 2, 3, 4].map((t) => (
            <text key={`x${t}`} x={x(t)} y={PAD.top + plotH + 18} textAnchor="middle">{t === PEG_MAX && offScale ? '4 et +' : t}</text>
          ))}
          <text x={PAD.left + plotW} y={HEIGHT - 4} textAnchor="end">PEG</text>
          <text x={0} y={PAD.top - 10}>Vol. 1 an (%)</text>
          <g className="map-ref">
            <line x1={x(1)} x2={x(1)} y1={PAD.top} y2={PAD.top + plotH} />
            <text x={x(1) + 6} y={PAD.top + 10}>PEG 1</text>
            <line x1={PAD.left} x2={PAD.left + plotW} y1={y(mid)} y2={y(mid)} />
            <text x={PAD.left + plotW} y={y(mid) - 6} textAnchor="end">Médiane {formatPercent(mid, 0)}</text>
          </g>
          {plotted.map((p) => {
            const picked = selection ? isPicked(selection, p.ticker) : false
            const disabled = !selection || (full && !picked)
            return (
              <g key={p.ticker} role="checkbox" aria-checked={picked} aria-disabled={disabled || undefined}
                aria-label={label(p)} tabIndex={0}
                className={`map-point${picked ? ' is-picked' : ''}${p.peg > PEG_MAX ? ' off-scale' : ''}`}
                transform={`translate(${x(p.peg).toFixed(1)},${y(p.vol252).toFixed(1)})`}
                onPointerEnter={() => setActive(p)} onPointerLeave={() => setActive(null)}
                onFocus={() => setActive(p)} onBlur={() => setActive(null)}
                onClick={() => !disabled && toggle(p)}
                onKeyDown={(e) => {
                  if ((e.key === 'Enter' || e.key === ' ') && !disabled) { e.preventDefault(); toggle(p) }
                  else if (e.key === 'Escape') setActive(null)
                }}>
                <circle className="hit" r={9} />
                <circle className="dot" r={picked ? 6 : 4} />
              </g>
            )
          })}
        </svg>
        {active && (
          <div className="tooltip chart-tooltip" role="status"
            style={{ left: Math.min(x(active.peg) + 12, width - 220), top: Math.max(0, y(active.vol252) - 72) }}>
            <strong>{active.name}</strong>
            <span className="num">{active.ticker}</span>
            <span className="num">PEG {formatNumber(active.peg, 2)}{active.peg > PEG_MAX && ' (hors échelle)'} · Vol. 1 an {formatPercent(active.vol252, 1)}</span>
            {full && !(selection && isPicked(selection, active.ticker)) && <span className="micro">Dix sous-jacents au plus</span>}
          </div>
        )}
      </div>
      {offScale && <p className="micro">Cercle vide : PEG au-delà de 4, placé au bord droit.</p>}
    </section>
  )
}
