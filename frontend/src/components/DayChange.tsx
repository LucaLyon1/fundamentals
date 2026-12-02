import { formatPercent } from '../format'

/** Seuils de DESIGN.md : stable sous ±0,1 %, mouvement fort à partir de 3 % en valeur absolue. */
export const STABLE_BAND = 0.1
export const STRONG_MOVE = 3

/** Variation du jour : ▲ vert, ▼ rouge, ou stable en Texte 2 ; pastille teintée pour un mouvement fort.
 * `emphasize` à false : pas de pastille (variations longues de l'onglet Macro, où 3 % n'a rien d'exceptionnel). */
export function DayChange({ pct, emphasize = true }: { pct: number; emphasize?: boolean }) {
  const direction = pct > STABLE_BAND ? 'up' : pct < -STABLE_BAND ? 'down' : 'flat'
  const strong = emphasize && Math.abs(pct) >= STRONG_MOVE
  return (
    <span className={`change ${direction}${strong ? ' strong' : ''}`}>
      {direction !== 'flat' && <span aria-hidden="true">{direction === 'up' ? '▲ ' : '▼ '}</span>}
      {formatPercent(pct, 1, true)}
    </span>
  )
}
