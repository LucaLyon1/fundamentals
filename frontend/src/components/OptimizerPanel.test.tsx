/** Sous-onglet Optimisation de l'onglet Structuration (spec product-optimizer). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { OptimizeResponse, OptPoint, ProductParams } from '../api'
import App from '../App'
import { STORAGE_KEY } from '../product'
import { MARKETS, mockApi, PRODUCT_CONFIG, productPrice } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const plain = (text: string | null) => (text ?? '').replace(/[\u202f\u00a0]/g, ' ')
interface Body { tickers: string[]; params: ProductParams; objective: string }

const point = (protection: number, fair: number, loss: number): OptPoint => ({
  params: { protection_barrier_pct: protection }, fairPct: fair, lossProbability: loss, earlyRecallProbability: 55,
  expectedLifeYears: 1.6, violation: 0,
})
const ANSWER: OptimizeResponse = {
  available: true, reason: null, understood: 'Maximiser le coupon au pair, protection de 60 à 100 %, perte au plus 10 %.',
  unsupported: ['volatilité'], metric: 'fair', direction: 'max', axes: { protection_barrier_pct: [60, 65, 70] },
  constraints: [{ metric: 'loss_probability', op: 'max', value: 10 }], error: null,
  result: {
    current: point(60, 8.4, 9.9), best: point(65, 9.1, 8.7), met: true, alternatives: [point(70, 8.9, 7.5)],
    tried: 9, feasible: 3,
  },
}

function open(reply: (b: Body) => unknown = () => ANSWER) {
  const draft = {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '',
    },
  }
  const underlyings = [{ ticker: 'ASML.AS', name: 'ASML', exchange: 'Amsterdam' }]
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings, draft }))
  window.history.replaceState(null, '', '/structuration/optimisation')
  const sent: Body[] = []
  mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': (_: string, init?: RequestInit) => productPrice(JSON.parse(String(init!.body)).tickers),
    '/api/products/optimize': (_: string, init?: RequestInit) => {
      const body = JSON.parse(String(init!.body)) as Body
      sent.push(body)
      return reply(body)
    },
  })
  render(<App />)
  return sent
}

async function optimize(user = userEvent.setup()) {
  await user.type(await screen.findByLabelText('Objectif'), 'maximiser le coupon, moins de 10 % de perte')
  await user.click(screen.getByRole('button', { name: 'Optimiser' }))
  return user
}

describe('sous-onglet Optimisation', () => {
  it('ouverture : champ vide avec un exemple, bouton inactif, aucun calcul', async () => {
    // Scénario « Ouverture du sous-onglet ».
    const sent = open()
    const field = await screen.findByLabelText('Objectif')
    expect(field).toHaveValue('')
    expect(field.getAttribute('placeholder')).toMatch(/^Ex\. :/)
    expect(screen.getByRole('button', { name: 'Optimiser' })).toBeDisabled()
    expect(sent).toEqual([])
  })

  it('proposition : avant → après, indicateurs face au produit, alternatives et décomptes', async () => {
    // Scénario « Proposition ».
    const sent = open()
    await optimize()
    expect(await screen.findByText(/Compris :/)).toBeInTheDocument()
    expect(sent[0].objective).toBe('maximiser le coupon, moins de 10 % de perte')
    expect(sent[0].tickers).toEqual(['ASML.AS'])
    expect(screen.getByText(/Non couvert :/).parentElement).toHaveTextContent('volatilité')
    expect(plain(screen.getByText(/Barrière de protection :/).textContent)).toBe('Barrière de protection : 60 % → 65 %')
    const metrics = screen.getAllByRole('table')[0]
    const coupon = within(metrics).getByRole('row', { name: /Coupon au pair/ })
    expect(plain(coupon.textContent)).toContain('8,40 % par an9,10 % par an')
    expect(plain(within(metrics).getByRole('row', { name: /Probabilité de perte/ }).textContent)).toContain('9,9 %8,7 %')
    expect(within(screen.getByRole('list', { name: 'Contraintes' })).getByRole('listitem')).toHaveTextContent('respectée')
    expect(screen.getAllByRole('button', { name: 'Appliquer' })).toHaveLength(1)
    expect(screen.getByText(/9 combinaisons essayées, 3 respectent/)).toBeInTheDocument()
  })

  it('contraintes impossibles : la plus proche, marquée, avec l’écart', async () => {
    // Scénario « Perte inatteignable ».
    open(() => ({
      ...ANSWER, constraints: [{ metric: 'loss_probability', op: 'max', value: 1 }],
      result: { ...ANSWER.result!, met: false, feasible: 0, best: { ...point(100, 3.2, 4.5), violation: 3.5 } },
    }))
    await optimize()
    expect(await screen.findByRole('heading', { name: /Aucune combinaison ne respecte les contraintes/ }))
      .toHaveTextContent('contraintes non respectées')
    expect(plain(screen.getByRole('list', { name: 'Contraintes' }).textContent)).toContain('au plus 1,0 % : 4,5 % · écart 3,5 pts')
  })

  it('application : le formulaire reçoit 65 %, confirmation, puis marque si le produit change ensuite', async () => {
    // Scénario « Application ».
    open()
    const user = await optimize()
    await user.click(await screen.findByRole('button', { name: 'Appliquer au produit' }))
    expect(screen.getByRole('status')).toHaveTextContent('Appliqué au produit. Voir le produit')
    expect(screen.queryByText('Produit modifié depuis l’optimisation')).not.toBeInTheDocument()
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY)!)
    expect(stored.draft.values.protectionBarrierPct).toBe('65')
    await user.click(screen.getByRole('link', { name: 'Voir le produit' }))
    const field = await screen.findByLabelText(/Barrière de protection/)
    expect(field).toHaveValue('65')
    await user.clear(field)
    await user.type(field, '55')
    await user.click(screen.getByRole('link', { name: 'Optimisation' }))
    expect(await screen.findByText('Produit modifié depuis l’optimisation')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Relancer' })).toBeEnabled()
  })

  it('clé absente : « Agent IA indisponible » et la raison', async () => {
    // Scénario « Clé absente ».
    open(() => ({ ...ANSWER, available: false, reason: 'clé API Anthropic absente', understood: null, result: null }))
    await optimize()
    expect(await screen.findByRole('alert')).toHaveTextContent('Agent IA indisponible : clé API Anthropic absente')
  })
})
