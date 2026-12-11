/** Produit en cours de l'onglet Structuration (spec product-builder, « Produit conservé »). */
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { STORAGE_KEY } from './product'
import { mockApi, PRODUCT_CONFIG } from './test-utils'
import { useProduct } from './useProduct'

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
