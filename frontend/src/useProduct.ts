import { useCallback, useEffect, useMemo, useState } from 'react'
import { ApiError, fetchProductConfig, priceProduct, type ProductConfig, type ProductPrice } from './api'
import {
  defaultDraft, draftErrors, loadProduct, MAX_UNDERLYINGS, saveProduct, toParams, type ProductDraft, type ProductState,
  type UnderlyingPick,
} from './product'
import { useDebounced } from './useScreener'

export const PRICE_DEBOUNCE_MS = 400

export type AddOutcome = 'added' | 'duplicate' | 'full'

/**
 * Produit en cours de l'onglet Structuration (spec product-builder) : vit au niveau de l'application, conservé au
 * changement d'onglet et dans le navigateur. Les bornes et défauts du moteur sont lus une fois, à la première ouverture.
 */
export function useProduct(active: boolean) {
  const [config, setConfig] = useState<ProductConfig | null>(null)
  const [configError, setConfigError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [stored, setStored] = useState<ProductState | null>(() => loadProduct())

  useEffect(() => {
    if (!active || config) return
    const controller = new AbortController()
    fetchProductConfig(controller.signal).then((c) => { setConfig(c); setConfigError(null) }).catch((e: Error) => {
      if (e.name !== 'AbortError') setConfigError(e.message)
    })
    return () => controller.abort()
  }, [active, config, attempt])

  // Sans produit enregistré, le produit par défaut, dès que les défauts du moteur sont connus.
  const state = stored ?? (config ? { underlyings: [], draft: defaultDraft(config) } : null)

  const update = useCallback((next: ProductState) => {
    setStored(next)
    saveProduct(next)
  }, [])

  const add = (pick: UnderlyingPick): AddOutcome => {
    if (!state) return 'full'
    if (state.underlyings.some((u) => u.ticker === pick.ticker)) return 'duplicate'
    if (state.underlyings.length >= MAX_UNDERLYINGS) return 'full'
    update({ ...state, underlyings: [...state.underlyings, pick] })
    return 'added'
  }
  const remove = (ticker: string) => state && update({ ...state, underlyings: state.underlyings.filter((u) => u.ticker !== ticker) })
  const setDraft = (draft: ProductDraft) => state && update({ ...state, draft })
  const reset = () => config && update({ underlyings: [], draft: defaultDraft(config) })

  return {
    config, configError, retryConfig: () => setAttempt((n) => n + 1), state, add, remove, setDraft, reset,
  }
}

/**
 * Calcul du produit : 400 ms après la dernière modification valide, la requête précédente annulée. `stale` : le
 * résultat affiché ne correspond plus au formulaire (calcul en cours, saisie invalide ou pas encore envoyée).
 */
export function useProductPrice(state: ProductState | null, config: ProductConfig | null) {
  const errors = useMemo(() => (state && config ? draftErrors(state.draft, config) : {}), [state, config])
  const valid = state != null && state.underlyings.length > 0 && Object.keys(errors).length === 0
  const key = valid ? JSON.stringify({
    tickers: state.underlyings.map((u) => u.ticker), params: toParams(state.draft, state.underlyings.length),
  }) : null
  const sent = useDebounced(key, PRICE_DEBOUNCE_MS)
  const [attempt, setAttempt] = useState(0)
  // Dernière réponse et dernier échec, chacun avec la requête qui l'a produit : le calcul est en cours tant que la
  // requête envoyée (texte et tentative) n'a ni l'une ni l'autre.
  const [data, setData] = useState<{ key: string; attempt: number; price: ProductPrice } | null>(null)
  const [failure, setFailure] = useState<{ key: string; attempt: number; message: string } | null>(null)

  useEffect(() => {
    if (sent == null) return
    const current = new AbortController()
    const { tickers, params } = JSON.parse(sent)
    priceProduct(tickers, params, current.signal)
      .then((price) => setData({ key: sent, attempt, price }))
      .catch((e: Error) => {
        if (e.name !== 'AbortError') {
          setFailure({ key: sent, attempt, message: e instanceof ApiError ? e.message : 'Calcul impossible.' })
        }
      })
    return () => current.abort()
  }, [sent, attempt])

  const settled = (r: { key: string; attempt: number } | null) => r != null && r.key === sent && r.attempt === attempt
  const loading = sent != null && !settled(data) && !settled(failure)
  const error = failure && settled(failure) ? failure.message : null

  return {
    price: data?.price ?? null,
    errors,
    error,
    loading,
    stale: data != null && (loading || data.key !== key),
    retry: () => setAttempt((n) => n + 1),
  }
}
