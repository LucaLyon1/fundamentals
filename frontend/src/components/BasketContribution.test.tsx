/** Apport des valeurs du sous-onglet Produit (spec basket-contribution). */
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ContributionResult } from '../api'
import App from '../App'
import { STORAGE_KEY } from '../product'
import { MARKETS, mockApi, PRODUCT_CONFIG, productPrice } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const pick = (ticker: string, name: string) => ({ ticker, name, exchange: 'Paris' })
const plain = (text: string | null) => (text ?? '').replace(/[\u202f\u00a0]/g, ' ')

function open(answer: (tickers: string[]) => ContributionResult) {
  const draft = {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '',
    },
  }
  const underlyings = [pick('TTE.PA', 'TotalEnergies'), pick('SHEL.L', 'Shell'), pick('BP.L', 'BP')]
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings, draft }))
  window.history.replaceState(null, '', '/structuration')
  const body = (init?: RequestInit) => JSON.parse(String(init!.body)) as { tickers: string[] }
  mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': (_: string, init?: RequestInit) => productPrice(body(init).tickers),
    '/api/products/contribution': (_: string, init?: RequestInit) => answer(body(init).tickers),
  })
  render(<App />)
}

const result = (tickers: string[]): ContributionResult => ({
  error: null, measure: 'coupon', fairPct: 17.62, lossProbability: 26.4,
  rows: tickers.map((t) => ({ ticker: t, fairPct: t === 'SHEL.L' ? 17.35 : 14.6, lossProbability: t === 'SHEL.L' ? 24.7 : 21.9,
    negligible: t === 'SHEL.L' && tickers.length === 3 })),
})

describe('apport des valeurs', () => {
  it('valeur sans apport : chiffres sans elle, puis « Retirer » la retire du produit', async () => {
    // Scénarios « Valeur sans apport » et « Retrait ».
    open(result)
    const note = await screen.findByRole('status', { name: 'Apport des valeurs' })
    expect(plain(note.textContent)).toContain('Shell n’apporte presque rien au produit : sans cette valeur, coupon au pair 17,35 % '
      + 'au lieu de 17,62 % (−0,27 pt), perte en capital 24,7 % au lieu de 26,4 %.')
    await userEvent.click(screen.getByRole('button', { name: 'Retirer Shell' }))
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).underlyings.map((u: { ticker: string }) => u.ticker))
      .toEqual(['TTE.PA', 'BP.L'])
    expect(screen.queryByRole('status', { name: 'Apport des valeurs' })).not.toBeInTheDocument()
  })

  it('chaque valeur compte : aucune note', async () => {
    open((tickers) => ({ ...result(tickers), rows: result(tickers).rows.map((r) => ({ ...r, negligible: false })) }))
    await screen.findByRole('button', { name: 'Retirer TTE.PA' })
    await new Promise((r) => setTimeout(r, 600))
    expect(screen.queryByRole('status', { name: 'Apport des valeurs' })).not.toBeInTheDocument()
  })
})
