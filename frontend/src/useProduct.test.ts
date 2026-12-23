/** Produit en cours de l'onglet Structuration (spec product-builder, « Produit conservé »). */
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { EMPTY_VALUES, STORAGE_KEY, type ProductState } from './product'
import { backtestResult, mockApi, monteCarloResult, PRODUCT_CONFIG } from './test-utils'
import { useBacktest, useMonteCarlo, useProduct } from './useProduct'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

const pick = (ticker: string) => ({ ticker, name: `${ticker} SA`, exchange: 'Paris' })

async function mounted() {
  mockApi({ '/api/products/config': PRODUCT_CONFIG })
  const hook = renderHook(() => useProduct(true))
  await waitFor(() => expect(hook.result.current.state).not.toBeNull())
  return hook
}

describe('produit conservé', () => {
  it('rechargement : mêmes sous-jacents et paramètres', async () => {
    // Scénario « Rechargement ».
    const first = await mounted()
    for (const t of ['ASML.AS', 'SAP.DE', 'MC.PA']) act(() => { first.result.current.add(pick(t)) })
    const draft = first.result.current.state!.draft
    act(() => first.result.current.setDraft({ ...draft, values: { ...draft.values, maturityMonths: '48' } }))
    first.unmount()

    const again = renderHook(() => useProduct(false))  // relu du navigateur, avant même les défauts du moteur
    expect(again.result.current.state!.underlyings.map((u) => u.ticker)).toEqual(['ASML.AS', 'SAP.DE', 'MC.PA'])
    expect(again.result.current.state!.draft.values.maturityMonths).toBe('48')
  })

  it('valeur illisible ou d’une autre forme : produit par défaut', async () => {
    localStorage.setItem(STORAGE_KEY, '{pas du json')
    let hook = await mounted()
    expect(hook.result.current.state).toEqual({ underlyings: [], draft: expect.objectContaining({ archetype: 'autocall_phoenix' }) })
    expect(hook.result.current.state!.draft.values.maturityMonths).toBe('36')
    hook.unmount()
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings: [pick('ASML.AS')], draft: { archetype: 'bonus' } }))
    hook = await mounted()
    expect(hook.result.current.state!.underlyings).toEqual([])
  })

  it('doublon et dixième valeur refusés ; « Nouveau produit » revient aux défauts, sans sous-jacent', async () => {
    const { result } = await mounted()
    let outcome = ''
    act(() => { outcome = result.current.add(pick('ASML.AS')) })
    expect(outcome).toBe('added')
    act(() => { outcome = result.current.add(pick('ASML.AS')) })
    expect(outcome).toBe('duplicate')
    for (let i = 0; i < 9; i++) act(() => { result.current.add(pick(`T${i}`)) })
    act(() => { outcome = result.current.add(pick('T9')) })
    expect(outcome).toBe('full')
    expect(result.current.state!.underlyings).toHaveLength(10)
    act(() => result.current.reset())
    expect(result.current.state!.underlyings).toEqual([])
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).underlyings).toEqual([])
  })
})

const product = (protection: string, coupon = ''): ProductState => ({
  underlyings: [pick('ASML.AS')],
  draft: {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: { ...EMPTY_VALUES, maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0',
      couponBarrierPct: '70', protectionBarrierPct: protection, couponRateAnnualPct: coupon },
  },
})

describe('Monte Carlo', () => {
  it('état simulé : celui du lancement, même après un changement du produit', async () => {
    mockApi({ '/api/products/monte-carlo': monteCarloResult(['ASML.AS']) })
    const hook = renderHook(({ state }) => useMonteCarlo(state, PRODUCT_CONFIG), { initialProps: { state: product('60') } })
    act(() => hook.result.current.run())
    await waitFor(() => expect(hook.result.current.result).not.toBeNull())
    hook.rerender({ state: product('65') })
    expect(hook.result.current.stale).toBe(true)
    expect(hook.result.current.simulated!.draft.values.protectionBarrierPct).toBe('60')
  })
})

describe('Backtest', () => {
  it('périmé après un changement de coupon ou d’horizon ; commentaire demandé une fois par lancement', async () => {
    const fetchMock = mockApi({
      '/api/products/backtest': backtestResult(['ASML.AS']),
      '/api/products/backtest/commentary': { available: true, text: 'Le produit roulé perd face au panier.' },
    })
    const hook = renderHook(({ state }) => useBacktest(state, PRODUCT_CONFIG), { initialProps: { state: product('60') } })
    expect(hook.result.current.horizon).toBe(10)
    act(() => hook.result.current.run())
    await waitFor(() => expect(hook.result.current.commentary).toEqual({ status: 'ready', text: 'Le produit roulé perd face au panier.' }))
    const commentaryCalls = fetchMock.mock.calls.filter(([url]) => url === '/api/products/backtest/commentary')
    expect(commentaryCalls).toHaveLength(1)
    expect(JSON.parse(commentaryCalls[0][1]!.body as string).horizon).toBe(10)
    expect(hook.result.current.stale).toBe(false)
    hook.rerender({ state: product('60', '7') })
    expect(hook.result.current.stale).toBe(true)
    hook.rerender({ state: product('60') })
    expect(hook.result.current.stale).toBe(false)
    act(() => hook.result.current.setHorizon(20))
    expect(hook.result.current.stale).toBe(true)
  })

  it('commentaire indisponible quand le serveur le dit', async () => {
    mockApi({
      '/api/products/backtest': backtestResult(['ASML.AS']),
      '/api/products/backtest/commentary': { available: false, text: null },
    })
    const hook = renderHook(() => useBacktest(product('60'), PRODUCT_CONFIG))
    act(() => hook.result.current.run())
    await waitFor(() => expect(hook.result.current.commentary).toEqual({ status: 'unavailable' }))
  })
})
