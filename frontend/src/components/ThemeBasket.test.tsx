/** Panier thématique du sous-onglet Produit (spec theme-basket). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ThemeResult } from '../api'
import App from '../App'
import { STORAGE_KEY } from '../product'
import { MARKETS, mockApi, PRODUCT_CONFIG, productPrice } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const OIL: ThemeResult = {
  available: true, reason: null, understood: 'Majors pétrolières.', picks: [
    { ticker: 'TTE.PA', name: 'TotalEnergies SE', sector: 'Energy', currency: 'EUR', marketCapEur: 130e9, reason: 'major intégrée' },
    { ticker: 'SHEL.L', name: 'Shell plc', sector: 'Energy', currency: 'GBP', marketCapEur: 190e9, reason: 'major intégrée' },
  ],
}

function open(answer: ThemeResult) {
  const draft = {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '',
    },
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings: [{ ticker: 'TTE.PA', name: 'TotalEnergies', exchange: 'Paris' }], draft }))
  window.history.replaceState(null, '', '/structuration')
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': (_: string, init?: RequestInit) => productPrice(JSON.parse(String(init!.body)).tickers),
    '/api/products/theme': answer,
  })
  render(<App />)
  return fetchMock
}

describe('Panier thématique', () => {
  it('propose des valeurs du thème et ajoute celle choisie', async () => {
    const fetchMock = open(OIL)
    const user = userEvent.setup()
    await user.type(await screen.findByRole('textbox', { name: 'Thème' }), 'pétrole')
    await user.click(screen.getByRole('button', { name: 'Proposer' }))
    const zone = screen.getByRole('region', { name: 'Panier thématique' })
    expect(await within(zone).findByText('Majors pétrolières.')).toBeInTheDocument()
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/products/theme')!
    expect(JSON.parse(String(call[1]!.body))).toEqual({ text: 'pétrole' })
    // TotalEnergies est déjà dans le panier ; Shell s'ajoute.
    const rows = within(zone).getAllByRole('row').slice(1)
    expect(within(rows[0]).getByText('Dans le panier')).toBeInTheDocument()
    expect(within(rows[1]).getByText('190,0')).toBeInTheDocument()
    await user.click(within(zone).getByRole('button', { name: 'Ajouter SHEL.L' }))
    expect(within(rows[1]).getByText('Dans le panier')).toBeInTheDocument()
  })

  it('dit pourquoi l’agent est indisponible', async () => {
    open({ available: false, reason: 'clé API Anthropic absente', understood: null, picks: [] })
    const user = userEvent.setup()
    await user.type(await screen.findByRole('textbox', { name: 'Thème' }), 'luxe')
    await user.click(screen.getByRole('button', { name: 'Proposer' }))
    expect(await screen.findByText('Agent IA indisponible : clé API Anthropic absente')).toBeInTheDocument()
  })
})
