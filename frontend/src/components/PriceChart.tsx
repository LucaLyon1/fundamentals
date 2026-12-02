import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import type { PricePoint } from '../api'
import { monthTicks, niceTicks, paddedDomain, periodChange } from '../chart'
import { formatDate, formatNumber, formatPercent } from '../format'

const HEIGHT = 280
const PAD = { top: 16, right: 84, bottom: 28, left: 56 }
const DEFAULT_WIDTH = 800

/**
 * Cours de clôture sur 6 mois (spec stock-page) : ligne 2 px verte ou rouge selon la période, lavis à 10 %,
 * point final étiqueté, grille horizontale 1 px, mois en abscisse. Réticule calé sur la séance la plus
 * proche au survol ; au clavier, les flèches passent de séance en séance. Vue en tableau repliable.
 */
export function PriceChart({ history, currency }: { history: PricePoint[]; currency: string | null }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(DEFAULT_WIDTH)
  const [active, setActive] = useState<number | null>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(320, entry.contentRect.width)))
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const change = periodChange(history)
  const code = currency ? ` ${currency}` : ''

  if (history.length < 2) {
    return (
      <section className="panel chart-panel">
        <h2 className="section-title">Cours sur 6 mois</h2>
        <p className="empty">Historique indisponible jusqu’au prochain rafraîchissement du marché</p>
      </section>
    )
  }

  const closes = history.map((p) => p.close)
  const min = Math.min(...closes)
  const max = Math.max(...closes)
  const [lo, hi] = paddedDomain(min, max)
  const plotW = width - PAD.left - PAD.right
  const plotH = HEIGHT - PAD.top - PAD.bottom
  const x = (i: number) => PAD.left + (i / (history.length - 1)) * plotW
  const y = (v: number) => PAD.top + (1 - (v - lo) / (hi - lo)) * plotH

  const line = history.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.close).toFixed(1)}`).join('')
  const area = `${line}L${x(history.length - 1).toFixed(1)},${PAD.top + plotH}L${PAD.left},${PAD.top + plotH}Z`
  const direction = (change ?? 0) >= 0 ? 'up' : 'down'
  const last = history.length - 1
  const first = history[0]
  const end = history[last]

  const nearest = (clientX: number, rect: DOMRect) => {
    const ratio = (clientX - rect.left - PAD.left) / plotW
    return Math.min(last, Math.max(0, Math.round(ratio * last)))
  }
  const onPointerMove = (e: PointerEvent<SVGSVGElement>) => setActive(nearest(e.clientX, e.currentTarget.getBoundingClientRect()))
  const onKeyDown = (e: KeyboardEvent<SVGSVGElement>) => {
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault()
      const step = e.key === 'ArrowLeft' ? -1 : 1
      setActive((a) => Math.min(last, Math.max(0, (a ?? last) + step)))
    } else if (e.key === 'Escape') setActive(null)
  }

  const point = active != null ? history[active] : null
  const summary = `Cours de clôture sur 6 mois, de ${formatNumber(first.close, 2)} à ${formatNumber(end.close, 2)}${code}, ${formatPercent(change, 1, true)}`

  return (
    <section className="panel chart-panel">
      <h2 className="section-title">
        Cours sur 6 mois{' '}
        <span className={`num ${direction === 'up' ? 'tone-very-good' : 'tone-very-bad'}`}>
          {formatPercent(change, 1, true)} sur 6 mois
        </span>
      </h2>
      <div className="chart" ref={containerRef}>
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={summary}
          tabIndex={0}
          className={`price-chart ${direction}`}
          onPointerMove={onPointerMove}
          onPointerLeave={() => setActive(null)}
          onFocus={() => setActive(last)}
          onBlur={() => setActive(null)}
          onKeyDown={onKeyDown}
        >
          {niceTicks(min, max).map((t) => (
            <g key={t} className="grid">
              <line x1={PAD.left} x2={PAD.left + plotW} y1={y(t)} y2={y(t)} />
              <text x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{formatNumber(t, t % 1 ? 1 : 0)}</text>
            </g>
          ))}
          {monthTicks(history.map((p) => p.date)).map((t) => (
            <text key={t.index} className="axis-x" x={x(t.index)} y={HEIGHT - 8} textAnchor="middle">{t.label}</text>
          ))}
          <path className="area" d={area} />
          <path className="line" d={line} />
          <circle className="end" cx={x(last)} cy={y(end.close)} r={4} />
          <text className="end-label" x={x(last) + 8} y={y(end.close)} dy="0.32em">{formatNumber(end.close, 2)}</text>
          {point && active != null && (
            <g className="crosshair">
              <line x1={x(active)} x2={x(active)} y1={PAD.top} y2={PAD.top + plotH} />
              <circle cx={x(active)} cy={y(point.close)} r={4} />
            </g>
          )}
        </svg>
        {point && active != null && (
          <div className="tooltip chart-tooltip" role="status"
            style={{ left: Math.min(x(active) + 12, width - 150), top: Math.max(0, y(point.close) - 52) }}>
            <span className="num">{formatDate(point.date)}</span>
            <strong className="num">{formatNumber(point.close, 2)}{code}</strong>
          </div>
        )}
      </div>
      <details className="chart-data">
        <summary>Voir les données</summary>
        <table>
          <thead><tr><th scope="col">Date</th><th scope="col" className="num">Clôture{code}</th></tr></thead>
          <tbody>
            {[...history].reverse().map((p) => (
              <tr key={p.date}><td className="num">{formatDate(p.date)}</td><td className="num">{formatNumber(p.close, 2)}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  )
}
