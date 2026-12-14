import { useEffect, useRef, useState } from 'react'
import { ApiError, productSensitivity, type ProductAxis, type ProductSensitivity, type SensitivityColumn } from '../api'
import { ABSENT, formatNumber, formatPercent } from '../format'
import { PRODUCT_DISCLAIMER } from '../product'

/** Libellés des axes ; la barrière de coupon n'existe que pour le Phoenix. */
const AXIS_LABELS: Record<SensitivityColumn, string> = {
  protection_barrier_pct: 'Barrière de protection', coupon_barrier_pct: 'Barrière de coupon',
  autocall_barrier_pct: 'Barrière de rappel', autocall_step_down_pct: 'Dégressivité', maturity_months: 'Maturité',
  vol: 'Volatilité',
}
const MAX_TINT = 28 // même plafond que la grille du Terminal

const pct = (v: number | null, decimals = 2) => formatPercent(v, decimals) ?? ABSENT
const signed = (v: number) => (v === 0 ? '0' : `${v > 0 ? '+' : '−'}${formatNumber(Math.abs(v), 0)} pts`)
function heading(axis: SensitivityColumn, v: number): string {
  if (axis === 'vol') return signed(v)
  if (axis === 'maturity_months') return v % 12 ? `${v} mois` : `${v / 12} an${v >= 24 ? 's' : ''}`
  if (axis === 'autocall_step_down_pct') return `${formatNumber(v, Number.isInteger(v) ? 0 : 1)} pts`
  return pct(v, Number.isInteger(v) ? 0 : 1)
}
/** « 4 ans », « volatilité +2 pts », « barrière de rappel 90 % ». */
const columnPhrase = (axis: SensitivityColumn, v: number) =>
  axis === 'maturity_months' ? heading(axis, v) : `${AXIS_LABELS[axis].toLowerCase()} ${heading(axis, v)}`

/**
 * Modale de sensibilité (spec product-sensitivity) : matrice 5 × 5 du coupon au pair, le paramètre cliqué en lignes et
 * un axe au choix en colonnes. Échap, « × » ou un clic sur le fond la ferment ; l'appelant rend alors le focus.
 */
export function SensitivityDialog({ request, row, phoenix, onClose }: {
  request: string; row: ProductAxis; phoenix: boolean; onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const [column, setColumn] = useState<SensitivityColumn>(row === 'maturity_months' ? 'protection_barrier_pct' : 'maturity_months')
  const [attempt, setAttempt] = useState(0)
  // Réponse de la dernière requête, et dernière matrice reçue, gardée pendant un recalcul.
  const [answer, setAnswer] = useState<{ key: string; error: string | null } | null>(null)
  const [out, setOut] = useState<ProductSensitivity | null>(null)
  const key = `${request}|${row}|${column}|${attempt}`
  const loading = answer?.key !== key
  const error = loading ? null : answer.error
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '') // environnement sans `showModal` (tests)
  }, [])
  useEffect(() => {
    const { tickers, params } = JSON.parse(request)
    const controller = new AbortController()
    productSensitivity(tickers, params, row, column, controller.signal)
      .then((r) => { setOut(r); setAnswer({ key, error: null }) })
      .catch((e: Error) => {
        if (!controller.signal.aborted) setAnswer({ key, error: e instanceof ApiError ? e.message : 'Calcul impossible.' })
      })
    return () => controller.abort()
  }, [request, row, column, key])
  const axes = (Object.keys(AXIS_LABELS) as SensitivityColumn[])
    .filter((a) => a !== row && (phoenix || a !== 'coupon_barrier_pct'))
  const g = out?.grid
  const values = g ? g.cells.flat().map((c) => c.fairPct).filter((v): v is number => v != null) : []
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  const tint = (v: number | null) => (v == null ? undefined
    : `color-mix(in srgb, var(--series-1) ${Math.round(((v - lo) / (hi - lo || 1)) * MAX_TINT)}%, var(--panel))`)
  const titleId = `sensitivity-${row}`
  return (
    <dialog ref={ref} className="term-zoom product-sensitivity" aria-labelledby={titleId} onClose={onClose}
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div className="term-zoom-body">
        <header className="term-card-head">
          <h3 id={titleId} className="term-card-title">Sensibilité · {AXIS_LABELS[row]}</h3>
          <button type="button" className="screen-action" aria-label="Fermer" title="Fermer" onClick={onClose}>×</button>
        </header>
        <label className="product-sensitivity-axis micro">
          Colonnes
          <select className="criterion-select product-select" aria-label="Axe des colonnes" value={column}
            onChange={(e) => setColumn(e.target.value as SensitivityColumn)}>
            {axes.map((a) => <option key={a} value={a}>{AXIS_LABELS[a]}</option>)}
          </select>
        </label>
        {error && (
          <p className="topbar-error" role="alert">
            Matrice indisponible : {error}{' '}
            <button type="button" className="filter-trigger" onClick={() => setAttempt((n) => n + 1)}>Réessayer</button>
          </p>
        )}
        {out?.error && <p className="micro" role="status">Matrice impossible : {out.error}.</p>}
        {!g && loading && <p className="micro" role="status">Calcul…</p>}
        {g && (
          <div className={`term-table-wrap product-sensitivity-grid${loading ? ' is-stale' : ''}`} aria-busy={loading}>
            <table className="term-table term-heat">
              <thead>
                <tr>
                  <th scope="col">{AXIS_LABELS[g.row]}</th>
                  {g.columns.map((c) => <th key={c} scope="col" className="num">{heading(g.column, c)}</th>)}
                </tr>
              </thead>
              <tbody>
                {g.rows.map((r, i) => (
                  <tr key={r}>
                    <th scope="row" className="num">{heading(g.row, r)}</th>
                    {g.cells[i].map((cell, j) => {
                      const product = r === g.productRow && g.columns[j] === g.productColumn
                      const where = `${AXIS_LABELS[g.row]} ${heading(g.row, r)} · ${columnPhrase(g.column, g.columns[j])}`
                      const title = cell.reason ?? (cell.fairPct == null
                        ? `${where} : aucun coupon positif ne ramène au pair`
                        : `${where} : coupon au pair ${pct(cell.fairPct)} par an, perte en capital ${pct(cell.lossProbability, 0)}`)
                      return (
                        <td key={g.columns[j]} className={`num term-heat-cell${product ? ' is-product' : ''}`}
                          style={{ background: tint(cell.fairPct) }} aria-current={product ? 'true' : undefined} title={title}>
                          <span className="term-heat-value">{cell.fairPct == null ? ABSENT : pct(cell.fairPct)}</span>
                          {cell.fairPct != null && <span className="micro term-heat-loss">perte {pct(cell.lossProbability, 0)}</span>}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="micro">
          Coupon annuel au pair et, dessous, probabilité de perte en capital. Case encadrée : le produit saisi ;
          un tiret : combinaison impossible ou sans coupon positif au pair (le motif au survol).
        </p>
        <p className="micro product-disclaimer">{PRODUCT_DISCLAIMER}</p>
      </div>
    </dialog>
  )
}
