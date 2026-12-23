import { useState } from 'react'
import { ApiError, fetchProductReport, type BacktestHorizon, type ProductConfig } from '../api'
import { formatNumber } from '../format'
import { productRequest, type ProductState } from '../product'
import type { MonteCarloState } from '../useProduct'

/** Enregistre le fichier sous son nom, par un lien de téléchargement éphémère. */
function save(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.append(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

/** Bouton « Rapport » en bas du sous-onglet Produit (spec product-report) : génère et télécharge le PDF du produit. */
export function ReportButton({ state, config, mc, horizon }: {
  state: ProductState; config: ProductConfig; mc: MonteCarloState
  /** Horizon choisi dans le sous-onglet Backtest : le rapport rejoue le produit dessus (spec product-backtest). */
  horizon: BacktestHorizon
}) {
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Sur le sous-onglet Produit lui-même, la raison ne renvoie pas ailleurs.
  const gate = state.underlyings.length === 0 ? 'Ajoutez au moins un sous-jacent pour générer le rapport.'
    : productRequest(state, config) == null ? 'Corrigez les paramètres du produit pour générer le rapport.' : null
  // Le Monte Carlo n'entre au rapport que s'il porte sur le produit en cours.
  const mcPaths = mc.result && !mc.stale && !mc.result.error ? mc.result.paths : null

  const generate = () => {
    const key = productRequest(state, config)
    if (key == null || generating) return
    const { tickers, params } = JSON.parse(key)
    setGenerating(true)
    setError(null)
    fetchProductReport(tickers, params, mcPaths, horizon)
      .then(({ blob, fileName }) => save(blob, fileName))
      .catch((e: Error) => setError(e instanceof ApiError ? e.message : 'Génération impossible.'))
      .finally(() => setGenerating(false))
  }

  return (
    <div className="product-report">
      <div className="product-report-actions">
        <button type="button" className="filter-trigger is-on product-run" disabled={gate != null || generating}
          onClick={generate}>{generating ? 'Génération en cours…' : 'Rapport'}</button>
        <span className="micro">
          {gate ?? `PDF A4 du produit, mise en page provisoire${mcPaths != null
            ? ` ; avec le Monte Carlo de ${formatNumber(mcPaths, 0)} trajectoires` : ''} ; backtest sur ${
            horizon === 'max' ? 'tout l’historique' : `${horizon} ans`}`}
        </span>
      </div>
      {error && <p className="topbar-error" role="alert">PDF indisponible : {error}</p>}
    </div>
  )
}
