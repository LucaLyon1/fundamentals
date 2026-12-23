/** Sous-onglet Backtest de l'onglet Structuration (spec product-backtest). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { BacktestResponse, ProductParams } from '../api'
import App from '../App'
import { STORAGE_KEY, type ProductState } from '../product'
import { backtestResult, MARKETS, mockApi, PRODUCT_CONFIG, productPrice } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const pick = (ticker: string) => ({ ticker, name: `${ticker} SA`, exchange: 'Paris' })
const TWO = [pick('ASML.AS'), pick('SAP.DE')]
const plain = (text: string | null) => (text ?? '').replace(/[\u202f\u00a0]/g, ' ')

interface Body { tickers: string[]; params: ProductParams; horizon: number | 'max' }

function open(underlyings: ProductState['underlyings'], handlers: {
  backtest?: (b: Body) => BacktestResponse
  commentary?: (b: Body) => unknown
} = {}) {
  const draft = {
    archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '',
    },
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings, draft }))
  window.history.replaceState(null, '', '/structuration/backtest')
  const sent: { url: string; body: Body }[] = []
  const post = (url: string, reply: (b: Body) => unknown) => (_: string, init?: RequestInit) => {
    const body = JSON.parse(String(init!.body)) as Body
    sent.push({ url, body })
    return reply(body)
  }
  mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/products/price': post('price', (b) => productPrice(b.tickers)),
    '/api/products/backtest': post('backtest', handlers.backtest ?? ((b) => backtestResult(b.tickers))),
    '/api/products/backtest/commentary': post('commentary', handlers.commentary
      ?? (() => ({ available: true, text: 'Sur six ans, le produit roulé rend −3,41 % par an.' }))),
  })
  render(<App />)
  return sent
}

describe('sous-onglet Backtest', () => {
  it('ouverture : 10 ans proposés, aucun calcul', async () => {
    // Scénario « Ouverture du sous-onglet ».
    const sent = open(TWO)
    const choice = await screen.findByRole('group', { name: 'Horizon' })
    expect(within(choice).getByRole('button', { pressed: true })).toHaveTextContent('10 ans')
    expect(screen.getByRole('button', { name: 'Lancer le backtest' })).toBeEnabled()
    expect(sent.filter((s) => s.url === 'backtest')).toHaveLength(0)
  })

  it('produit incalculable : bouton inactif, la raison en infobulle', async () => {
    // Scénario « Produit incalculable ».
    open([])
    const run = await screen.findByRole('button', { name: 'Lancer le backtest' })
    expect(run).toBeDisabled()
    expect(run).toHaveAttribute('title', 'Ajoutez au moins un sous-jacent dans le sous-onglet Produit.')
  })

  it('résultat : indicateurs face au panier, référence, courbe, rolls, commentaire et avertissements', async () => {
    // Scénarios « Coupon non saisi », « Produit lancé il y a huit mois », « Commentaire rédigé », « Résultat affiché ».
    const sent = open(TWO)
    await userEvent.click(await screen.findByRole('button', { name: '20 ans' }))
    await userEvent.click(screen.getByRole('button', { name: 'Lancer le backtest' }))
    expect(sent.find((s) => s.url === 'backtest')!.body.horizon).toBe(20)
    const title = await screen.findByRole('heading', { name: /Produit roulé du/ })
    expect(plain(title.textContent)).toBe('Produit roulé du 23 dec 16 au 23 dec 22')
    expect(plain(screen.getByText('Rendement annualisé').nextSibling!.textContent)).toBe('−3,41 %')
    expect(plain(screen.getByText(/^panier détenu : \+1,98/).textContent)).toBe('panier détenu : +1,98 %')
    expect(plain(screen.getByText(/Coupon appliqué/).textContent)).toMatch(/^Coupon appliqué : 9,40 % par an \(au pair\)/)
    const chart = screen.getByRole('img', { name: /Valeur du produit roulé, 81,2 à la fin/ })
    // Un point par fin de roll terminé, coloré selon l'issue ; le roll en cours n'en a pas.
    expect([...chart.querySelectorAll('circle.value-end')].map((c) => c.getAttribute('class')))
      .toEqual(['value-end outcome-called', 'value-end outcome-loss'])
    const rows = within(within(screen.getByRole('region', { name: 'Rolls' })).getByRole('table')).getAllByRole('row').slice(1) as HTMLTableRowElement[]
    expect(rows.map((r) => plain(r.cells[1].textContent).trim())).toEqual(['Rappelé (obs. 1)', 'Échu avec perte', 'En cours'])
    expect(plain(rows[2].cells[2].textContent)).toBe('panier à 96,4 % de son niveau initial')
    expect(await screen.findByText('Sur six ans, le produit roulé rend −3,41 % par an.')).toBeInTheDocument()
    expect(screen.getByText(/Rédigé par l’IA/)).toBeInTheDocument()
    expect(screen.getByText(/biais du\s+survivant/)).toBeInTheDocument()
    expect(sent.filter((s) => s.url === 'commentary')).toHaveLength(1)
  })

  it('commentaire indisponible : l’écran reste complet', async () => {
    // Scénario « Clé API absente ».
    open(TWO, { commentary: () => ({ available: false, text: null }) })
    await userEvent.click(await screen.findByRole('button', { name: 'Lancer le backtest' }))
    expect(await screen.findByText('Commentaire IA indisponible.')).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Rolls' })).getByRole('table')).toBeInTheDocument()
  })

  it('historique plus court et refus motivé', async () => {
    // Scénarios « Historique plus court que l'horizon » et « Aucun roll terminé ».
    let refuse = false
    open(TWO, { backtest: (b) => refuse
      ? backtestResult(b.tickers, { result: null, referenceSource: null,
        error: 'historique commun trop court pour le backtest : depuis le 02/01/2023, aucun produit de 3 ans n’arrive à son terme' })
      : backtestResult(b.tickers, { result: { ...backtestResult(b.tickers).result!, historyStart: '2016-12-23' } }) })
    await userEvent.click(await screen.findByRole('button', { name: 'Lancer le backtest' }))
    expect(plain((await screen.findByRole('heading', { name: /Produit roulé/ })).textContent))
      .toContain('historique disponible depuis le 23 dec 16')
    refuse = true
    await userEvent.click(screen.getByRole('button', { name: '5 ans' }))
    await userEvent.click(screen.getByRole('button', { name: 'Relancer le backtest' }))
    expect(await screen.findByText(/Backtest impossible : historique commun trop court/)).toBeInTheDocument()
  })

  it('résultat périmé après un changement d’horizon', async () => {
    // Scénario « Coupon modifié » (même mécanisme, déclenché ici par l'horizon).
    open(TWO)
    await userEvent.click(await screen.findByRole('button', { name: 'Lancer le backtest' }))
    await screen.findByRole('heading', { name: /Produit roulé/ })
    await userEvent.click(screen.getByRole('button', { name: '5 ans' }))
    expect(screen.getByText('Produit modifié depuis le backtest')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Relancer le backtest' })).toBeEnabled()
  })

  it('durée de vie moyenne, pertes en crise, bandes du graphique et crises traversées', async () => {
    // Scénarios « Durée de vie » et « Crises traversées ».
    open(TWO)
    await userEvent.click(await screen.findByRole('button', { name: 'Lancer le backtest' }))
    const life = (await screen.findByText('Durée de vie moyenne')).parentElement!
    expect(plain(life.textContent)).toContain('2,0 ans24 mois, sur 2 rolls terminés')
    expect(plain(screen.getByText('Pertes en crise').parentElement!.textContent)).toContain('1 sur 1rolls en vie pendant une crise · hors crise : 0 sur 1')
    expect(document.querySelectorAll('.crisis-band')).toHaveLength(2)
    const table = within(screen.getByRole('region', { name: 'Crises traversées' })).getByRole('table')
    const covid = within(table).getByRole('row', { name: /Covid-19/ })
    expect(plain(covid.textContent)).toBe('Covid-1919 fev 20 → 23 mar 20−33,90 %1173,8 %−25,80 %−6,30 %')
    expect(within(table).getByRole('row', { name: /Inflation/ })).toHaveTextContent('roll en cours')
  })
})
