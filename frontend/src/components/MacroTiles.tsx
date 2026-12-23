/** Cartes de l'onglet Macro (spec macro-dashboard) : série de marché (VIX, écart high yield) et valorisation. */
import { useId, type ReactNode } from 'react'
import type { EconomySeries, MacroPoint, MarketSeries, ValuationSeries } from '../api'
import { stressTone, valuationTone, type Tone } from '../colorScale'
import { ABSENT, formatDate } from '../format'
import { MACRO_HELP } from '../help'
import {
  formatEconomyChange, formatEconomyValue, formatMarketChange, formatMarketLevel, formatPercentile, formatPeriod, formatQuartilePosition, formatValuation,
} from '../macroFormat'
import { useTooltip } from '../useTooltip'
import { Sparkline, type Level } from './Sparkline'

/** État d'affichage d'une tuile : `loading` (jamais récupérée, rafraîchissement en cours), `empty` (jamais récupérée),
 * `ready` (valeurs `ok` ou `stale`, dont la date dit l'âge). */
type TileState = 'loading' | 'empty' | 'ready'

function tileState(s: { dataStatus: string }, refreshing: boolean): TileState {
  if (s.dataStatus !== 'unavailable') return 'ready'
  return refreshing ? 'loading' : 'empty'
}

const Skeleton = ({ className = '' }: { className?: string }) => <span className={`skeleton ${className}`} aria-label="Chargement" />

/** Valeur d'une tuile : squelette en chargement, « — » sans donnée. */
function Value({ state, children }: { state: TileState; children: ReactNode }) {
  if (state === 'loading') return <Skeleton />
  if (state === 'empty' || children == null) return <span className="absent">{ABSENT}</span>
  return <>{children}</>
}

/** Libellé focalisable qui ouvre l'infobulle de la série (pourquoi, calcul et source). */
function TileLabel({ id, label, seriesId }: { id: string; label: string; seriesId: string }) {
  const tip = useTooltip<HTMLHeadingElement>()
  const help = MACRO_HELP[seriesId]
  return (
    <h4 ref={tip.anchorRef} id={id} className="tile-label" onMouseEnter={tip.open} onMouseLeave={tip.close}>
      <span tabIndex={0} aria-describedby={tip.id} onFocus={tip.open} onBlur={tip.close} onKeyDown={tip.onKeyDown}>
        {label}
      </span>
      {help && (
        <span role="tooltip" id={tip.id} className="tooltip" hidden={!tip.style} style={tip.style ?? undefined}>
          <strong>Pourquoi c’est important</strong>
          <span>{help.why}</span>
          <strong>Calcul et source</strong>
          <span>{help.choices}</span>
        </span>
      )}
    </h4>
  )
}

function Curve({ state, points, label, height, reference, levels }: {
  state: TileState; points: MacroPoint[]; label: string; height: number; reference?: number | null; levels?: Level[]
}) {
  if (state === 'loading') return <Skeleton className="tile-curve-skeleton" />
  if (state === 'empty') return <span className="tile-curve-empty" />
  return <Sparkline points={points} label={label} height={height} fluid reference={reference} levels={levels} />
}

/** Années sous une courbe d'historique long, au pas qui en garde sept au plus ; placées au point de leur date. */
function TimeAxis({ points, gutter }: { points: MacroPoint[]; gutter: boolean }) {
  const first = Number(points[0].date.slice(0, 4))
  const last = Number(points[points.length - 1].date.slice(0, 4))
  const step = [1, 2, 5, 10, 20, 25, 50].find((s) => (last - first) / s <= 7) ?? 50
  const years: number[] = []
  for (let y = Math.floor(first / step) * step + step; y <= last; y += step) years.push(y)
  return (
    <div className={`tile-axis micro num${gutter ? ' has-gutter' : ''}`} aria-hidden="true">
      {years.map((y) => {
        const i = points.findIndex((p) => p.date >= `${y}`)
        return <span key={y} style={{ left: `${(i / (points.length - 1)) * 100}%` }}>{y}</span>
      })}
    </div>
  )
}

/** Carte ; son ton (`data-tone`) colore le chiffre, la courbe et le liseré du haut. */
function Tile({ seriesId, tone, children }: {
  seriesId: string; tone: Tone | null; children: (labelId: string) => ReactNode
}) {
  const labelId = useId()
  return (
    <article className="macro-tile" aria-labelledby={labelId} data-series={seriesId} data-tone={tone ?? undefined}>
      {children(labelId)}
    </article>
  )
}

/** Paire du pied de tuile : période ou nom en micro, valeur à côté. */
function Pair({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="tile-pair">
      <dt className="micro">{term}</dt>
      <dd className="num">{children}</dd>
    </div>
  )
}

// --- Tuile de marché ------------------------------------------------------------------

export function MarketTile({ s, refreshing }: { s: MarketSeries; refreshing: boolean }) {
  const state = tileState(s, refreshing)
  const level = (v: number) => formatMarketLevel(s.unit, v)
  // VIX et écarts de crédit : variations signées, sans couleur ; leur hausse n'est ni bonne ni mauvaise en soi.
  const change = (v: number | null) => (v == null ? null : formatMarketChange(s.unit, v))
  const h = s.history
  return (
    <Tile seriesId={s.id} tone={state === 'ready' ? stressTone(s.id, s.last) : null}>
      {(labelId) => (
        <>
          <TileLabel id={labelId} label={s.label} seriesId={s.id} />
          <div className="tile-main">
            <span className="tile-value num"><Value state={state}>{s.last == null ? null : level(s.last)}</Value></span>
            <span className="tile-side num"><Value state={state}>{change(s.change1d)}</Value></span>
          </div>
          <Curve state={state} points={h} height={32}
            label={h.length > 1 ? `Tendance sur 1 an : de ${level(h[0].value)} à ${level(h[h.length - 1].value)}` : ''} />
          <div className="tile-foot">
            <dl className="tile-pairs">
              <Pair term="1 an"><Value state={state}>{change(s.change1y)}</Value></Pair>
            </dl>
            {s.dataStatus === 'stale' && <span className="micro tile-date num">au {formatDate(s.lastDate)}</span>}
          </div>
        </>
      )}
    </Tile>
  )
}

// --- Tuile d'économie (vue composée) ----------------------------------------------------------

/** Dernière publication, sa période, l'historique et l'écart à la publication précédente ; sans ton. */
export function EconomyTile({ s, refreshing }: { s: EconomySeries; refreshing: boolean }) {
  const state = tileState(s, refreshing)
  const value = (v: number) => formatEconomyValue(s, v)
  const h = s.history
  return (
    <Tile seriesId={s.id} tone={null}>
      {(labelId) => (
        <>
          <TileLabel id={labelId} label={s.label} seriesId={s.id} />
          <div className="tile-main">
            <span className="tile-value num"><Value state={state}>{s.last == null ? null : value(s.last)}</Value></span>
            <span className="micro tile-side num"><Value state={state}>{s.period ? formatPeriod(s, s.period) : null}</Value></span>
          </div>
          <Curve state={state} points={h} height={32}
            label={h.length > 1 ? `Historique : de ${value(h[0].value)} à ${value(h[h.length - 1].value)}` : ''} />
          <div className="tile-foot">
            <dl className="tile-pairs">
              <Pair term="Écart"><Value state={state}>{s.change == null ? null : formatEconomyChange(s, s.change)}</Value></Pair>
            </dl>
          </div>
        </>
      )}
    </Tile>
  )
}

// --- Tuile de valorisation ------------------------------------------------------------------

/** Jauge de 0 à 100 qui place le centile, avec un trait à 50, sur un dégradé du bon marché (vert) au cher (rouge). */
function PercentileGauge({ percentile }: { percentile: number }) {
  return (
    <span className="tile-gauge" aria-hidden="true">
      <span className="tile-gauge-mid" />
      <span className="tile-gauge-mark" style={{ left: `${percentile}%` }} />
    </span>
  )
}

/** Repères D1, Q1, médiane, Q3 et D9 de la courbe ; sans seuils, la médiane seule, en tirets. */
function thresholdLevels(s: ValuationSeries): Level[] | undefined {
  const all: [number | null, string, Level['kind']][] = [
    [s.decile1, 'D1', 'decile'], [s.quartile1, 'Q1', 'quartile'], [s.median, 'Médiane', 'median'],
    [s.quartile3, 'Q3', 'quartile'], [s.decile9, 'D9', 'decile'],
  ]
  if (all.some(([v]) => v == null)) return undefined
  return all.map(([v, name, kind]) => ({ value: v!, label: `${name} ${formatValuation(s, v)}`, kind }))
}

export function ValuationTile({ s, refreshing }: { s: ValuationSeries; refreshing: boolean }) {
  const state = tileState(s, refreshing)
  const value = (v: number | null) => (v == null ? null : formatValuation(s, v))
  const since = s.since?.slice(0, 4)
  const h = s.history
  const levels = thresholdLevels(s)
  const position = formatQuartilePosition(s.last, s)
  return (
    <Tile seriesId={s.id} tone={state === 'ready' ? valuationTone(s.percentile) : null}>
      {(labelId) => (
        <>
          <TileLabel id={labelId} label={s.label} seriesId={s.id} />
          <div className="tile-main">
            <span className="tile-value num"><Value state={state}>{value(s.last)}</Value></span>
            <span className="micro tile-side num"><Value state={state}>{s.period ? formatPeriod(s, s.period) : null}</Value></span>
          </div>
          <div className="tile-gauge-slot">
            {state === 'loading' && <Skeleton className="tile-gauge-skeleton" />}
            {state === 'ready' && s.percentile != null && <PercentileGauge percentile={s.percentile} />}
          </div>
          <p className="tile-gauge-legend micro">
            <Value state={state}>{s.percentile == null ? null : `${formatPercentile(s.percentile)}${since ? ` depuis ${since}` : ''}`}</Value>
          </p>
          {state === 'ready' && position && <p className="tile-position micro">{position}</p>}
          <Curve state={state} points={h} height={40} reference={levels ? null : s.median} levels={levels}
            label={h.length > 1 ? `Historique depuis ${since} : de ${value(h[0].value)} à ${value(h[h.length - 1].value)}, médiane ${value(s.median)}` : ''} />
          {state === 'ready' && h.length > 1 && <TimeAxis points={h} gutter={levels != null} />}
        </>
      )}
    </Tile>
  )
}
