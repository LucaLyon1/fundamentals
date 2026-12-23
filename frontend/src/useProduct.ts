import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ApiError, backtestCommentary, diagnoseProduct, fetchProductConfig, optimizeProduct, priceProduct, productContribution,
  runBacktest, runMonteCarlo,
  type BacktestHorizon, type OptimizeResponse, type BacktestResponse, type MonteCarloPaths, type MonteCarloResult, type ProductConfig,
  type ProductParams,
} from './api'
import {
  defaultDraft, draftErrors, freeLetter, loadProduct, loadVariants, MAX_UNDERLYINGS, productRequest, saveProduct, saveVariants,
  VARIANT_LETTERS, type ProductDraft, type ProductState, type UnderlyingPick, type Variant, type VariantLetter,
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
  // Sous-jacents reçus d'un autre onglet avant que les défauts du moteur soient lus (aucun produit enregistré).
  const [pending, setPending] = useState<UnderlyingPick[] | null>(null)

  useEffect(() => {
    if (!active || config) return
    const controller = new AbortController()
    fetchProductConfig(controller.signal).then((c) => { setConfig(c); setConfigError(null) }).catch((e: Error) => {
      if (e.name !== 'AbortError') setConfigError(e.message)
    })
    return () => controller.abort()
  }, [active, config, attempt])

  // Sans produit enregistré, le produit par défaut, dès que les défauts du moteur sont connus.
  const state = stored ?? (config ? { underlyings: pending ?? [], draft: defaultDraft(config) } : null)

  const update = useCallback((next: ProductState) => {
    setStored(next)
    saveProduct(next)
  }, [])

  useEffect(() => {
    if (!stored && pending && config) update({ underlyings: pending, draft: defaultDraft(config) })
  }, [stored, pending, config, update])

  const underlyings = stored?.underlyings ?? pending ?? []
  /** Remplace les sous-jacents en gardant le mécanisme et les paramètres (spec product-builder). */
  const setUnderlyings = (next: UnderlyingPick[]) => (stored ? update({ ...stored, underlyings: next }) : setPending(next))

  const add = (pick: UnderlyingPick): AddOutcome => {
    if (underlyings.some((u) => u.ticker === pick.ticker)) return 'duplicate'
    if (underlyings.length >= MAX_UNDERLYINGS) return 'full'
    setUnderlyings([...underlyings, pick])
    return 'added'
  }
  const remove = (ticker: string) => state && update({ ...state, underlyings: state.underlyings.filter((u) => u.ticker !== ticker) })
  const setDraft = (draft: ProductDraft) => state && update({ ...state, draft })
  /** Dividende saisi d'un sous-jacent, en texte ; vide : retour à l'estimation (spec product-builder). */
  const setDividend = (ticker: string, dividendPct: string) => state && update({
    ...state, underlyings: state.underlyings.map((u) => (u.ticker === ticker ? { ...u, dividendPct } : u)),
  })
  const reset = () => config && update({ underlyings: [], draft: defaultDraft(config) })
  const replace = (next: ProductState) => update(next)

  return {
    config, configError, retryConfig: () => setAttempt((n) => n + 1), state, underlyings, add, remove, setDraft, reset,
    replace, setUnderlyings, setDividend,
  }
}

/** Variantes gardées (spec product-comparison) : conservées dans le navigateur, hors du produit en cours. */
export function useVariants() {
  const [variants, setVariants] = useState<Variant[]>(() => loadVariants())
  const store = (next: Variant[]) => {
    const sorted = VARIANT_LETTERS.flatMap((l) => next.find((v) => v.letter === l) ?? [])
    setVariants(sorted)
    saveVariants(sorted)
  }
  /** Garde le produit sous la première lettre libre ; `null` à trois variantes. */
  const keep = (state: ProductState): VariantLetter | null => {
    const letter = freeLetter(variants)
    if (letter) store([...variants, { letter, state }])
    return letter
  }
  const remove = (letter: VariantLetter) => store(variants.filter((v) => v.letter !== letter))
  return { variants, keep, remove }
}

type ProductCall<T> = (tickers: string[], params: ProductParams, signal?: AbortSignal) => Promise<T>

/**
 * Appel de l'API sur le produit en cours : 400 ms après la dernière modification valide, la requête précédente
 * annulée. `stale` : le résultat affiché ne correspond plus au formulaire
 * (calcul en cours, saisie invalide ou pas encore envoyée).
 */
function useProductCall<T>(state: ProductState | null, config: ProductConfig | null, call: ProductCall<T>) {
  const errors = useMemo(() => (state && config ? draftErrors(state.draft, config) : {}), [state, config])
  const key = productRequest(state, config)
  const sent = useDebounced(key, PRICE_DEBOUNCE_MS)
  const [attempt, setAttempt] = useState(0)
  // Dernière réponse et dernier échec, chacun avec la requête qui l'a produit : le calcul est en cours tant que la
  // requête envoyée (texte et tentative) n'a ni l'une ni l'autre.
  const [data, setData] = useState<{ key: string; attempt: number; value: T } | null>(null)
  const [failure, setFailure] = useState<{ key: string; attempt: number; message: string } | null>(null)

  useEffect(() => {
    if (sent == null) return
    const current = new AbortController()
    const { tickers, params } = JSON.parse(sent)
    call(tickers, params, current.signal)
      .then((value) => setData({ key: sent, attempt, value }))
      .catch((e: Error) => {
        if (e.name !== 'AbortError') {
          setFailure({ key: sent, attempt, message: e instanceof ApiError ? e.message : 'Calcul impossible.' })
        }
      })
    return () => current.abort()
  }, [sent, attempt, call])

  const settled = (r: { key: string; attempt: number } | null) => r != null && r.key === sent && r.attempt === attempt
  const loading = sent != null && !settled(data) && !settled(failure)
  const error = failure && settled(failure) ? failure.message : null

  return {
    value: data?.value ?? null,
    errors,
    error,
    loading,
    stale: data != null && (loading || data.key !== key),
    retry: () => setAttempt((n) => n + 1),
  }
}

/** Calcul du produit du sous-onglet Produit (spec product-builder). */
export function useProductPrice(state: ProductState | null, config: ProductConfig | null) {
  const { value, ...rest } = useProductCall(state, config, priceProduct)
  return { price: value, ...rest }
}

/** Apport de chaque valeur (spec basket-contribution) : recalculé avec le produit, à côté de son prix. */
export function useContribution(state: ProductState | null, config: ProductConfig | null) {
  const { value, stale, loading } = useProductCall(state, config, productContribution)
  return value && !stale && !loading ? value : null
}

/** Diagnostic du produit (spec product-diagnosis) : monté avec son sous-onglet, il n'est demandé que là. */
export function useProductDiagnosis(state: ProductState | null, config: ProductConfig | null) {
  const { value, ...rest } = useProductCall(state, config, diagnoseProduct)
  return { diagnosis: value, ...rest }
}

/**
 * Monte Carlo à la demande (spec product-monte-carlo) : le dernier résultat et l'empreinte du produit simulé vivent au
 * niveau de l'application, pas dans le navigateur. Une empreinte différente du produit courant marque le résultat périmé.
 */
export function useMonteCarlo(state: ProductState | null, config: ProductConfig | null) {
  const [paths, setPaths] = useState<MonteCarloPaths>(20000)
  const [running, setRunning] = useState<{ startedAt: number } | null>(null)
  // Produit au lancement, gardé avec le résultat : le panneau affiche les paramètres simulés (spec product-monte-carlo).
  const [result, setResult] = useState<{ key: string; value: MonteCarloResult; state: ProductState } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const key = productRequest(state, config)

  const run = () => {
    if (key == null || state == null || running) return
    const launched = state
    const { tickers, params } = JSON.parse(key)
    setRunning({ startedAt: Date.now() })
    setError(null)
    runMonteCarlo(tickers, params, paths)
      .then((value) => setResult({ key, value, state: launched }))
      .catch((e: Error) => setError(e instanceof ApiError ? e.message : 'Simulation impossible.'))
      .finally(() => setRunning(null))
  }

  return {
    paths, setPaths, run, running, error, ready: key != null,
    result: result?.value ?? null,
    simulated: result?.state ?? null,
    stale: result != null && result.key !== key,
  }
}

export type MonteCarloState = ReturnType<typeof useMonteCarlo>

/** Commentaire IA du backtest : en cours, rédigé, ou indisponible (sans clé, en échec). */
export type BacktestCommentary = { status: 'loading' } | { status: 'ready'; text: string } | { status: 'unavailable' }

/**
 * Backtest roulé à la demande (spec product-backtest), au niveau de l'application comme le Monte Carlo : la clé (produit
 * et horizon) marque le résultat périmé. Le commentaire IA est demandé une fois les chiffres reçus.
 */
export function useBacktest(state: ProductState | null, config: ProductConfig | null) {
  const [horizon, setHorizon] = useState<BacktestHorizon>(10)
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<{ key: string; value: BacktestResponse } | null>(null)
  const [commentary, setCommentary] = useState<{ key: string; value: BacktestCommentary } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const product = productRequest(state, config)
  const key = product == null ? null : JSON.stringify({ product, horizon })

  const run = () => {
    if (key == null || product == null || running) return
    const { tickers, params } = JSON.parse(product)
    setRunning(true)
    setError(null)
    runBacktest(tickers, params, horizon)
      .then((value) => {
        setResult({ key, value })
        if (!value.result) return
        setCommentary({ key, value: { status: 'loading' } })
        backtestCommentary(tickers, params, horizon)
          .then((c): BacktestCommentary => (c.available && c.text ? { status: 'ready', text: c.text } : { status: 'unavailable' }))
          .catch((): BacktestCommentary => ({ status: 'unavailable' }))
          // Un commentaire d'un lancement précédent n'écrase pas celui du suivant.
          .then((value) => setCommentary((current) => (current?.key === key ? { key, value } : current)))
      })
      .catch((e: Error) => setError(e instanceof ApiError ? e.message : 'Backtest impossible.'))
      .finally(() => setRunning(false))
  }

  return {
    horizon, setHorizon, run, running, error, ready: key != null,
    result: result?.value ?? null,
    commentary: commentary != null && commentary.key === result?.key ? commentary.value : null,
    stale: result != null && result.key !== key,
  }
}

export type BacktestState = ReturnType<typeof useBacktest>

/** Optimiseur (spec product-optimizer) : objectif saisi, dernier résultat et produit sur lequel il porte. */
export function useOptimizer(state: ProductState | null, config: ProductConfig | null) {
  const [objective, setObjective] = useState('')
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<{ key: string; value: OptimizeResponse } | null>(null)
  const [applied, setApplied] = useState<string | null>(null)  // produit obtenu par « Appliquer au produit »
  const [error, setError] = useState<string | null>(null)
  const key = productRequest(state, config)

  const run = () => {
    if (key == null || running || !objective.trim()) return
    const { tickers, params } = JSON.parse(key)
    setRunning(true)
    setError(null)
    setApplied(null)
    optimizeProduct(tickers, params, objective.trim())
      .then((value) => setResult({ key, value }))
      .catch((e: Error) => setError(e instanceof ApiError ? e.message : 'Optimisation impossible.'))
      .finally(() => setRunning(false))
  }

  return {
    objective, setObjective, run, running, error, ready: key != null,
    result: result?.value ?? null,
    stale: result != null && result.key !== key && applied !== key,
    applied: applied != null && applied === key,
    /** À appeler avec la clé du produit appliqué, une fois le brouillon changé. */
    markApplied: setApplied,
  }
}

export type OptimizerState = ReturnType<typeof useOptimizer>
