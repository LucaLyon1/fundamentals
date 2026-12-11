/** Sous-onglet Produit de l'onglet Structuration (spec product-builder) : sous-jacents, formulaire, résultat. */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ProductParams, ProductPrice, SearchResult } from '../api'
import App from '../App'
import { STORAGE_KEY, type ProductState } from '../product'
import { MARKETS, mockApi, PRODUCT_CONFIG, productPrice, productUnderlying } from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const pick = (ticker: string, exchange = 'Paris') => ({ ticker, name: `${ticker} SA`, exchange })
const ASML: SearchResult = { ticker: 'ASML.AS', name: 'ASML Holding N.V.', exchange: 'Amsterdam', inUniverse: true }

interface Sent { tickers: string[]; params: ProductParams; signal: AbortSignal | null | undefined }

/** Ouvre `/structuration` sur un produit enregistré ; `price` répond à chaque calcul (corps reçu en argument). */
function open(stored: Partial<ProductState> | null, price: (body: Sent) => ProductPrice | Promise<ProductPrice> =
  (b) => productPrice(b.tickers)) {
  if (stored) {
    const draft = {
      archetype: 'autocall_phoenix', basketMode: 'worst_of', observationFrequency: 'quarterly',
      autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
      values: {
        maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
        protectionBarrierPct: '60', couponRateAnnualPct: '',
      },
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings: [], draft, ...stored }))
  }
  window.history.replaceState(null, '', '/structuration')
  const sent: Sent[] = []
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    '/api/products/config': PRODUCT_CONFIG,
    '/api/search': [ASML],
    '/api/products/price': (_: string, init?: RequestInit) => {
      const body = { ...JSON.parse(String(init!.body)), signal: init!.signal } as Sent
      sent.push(body)
      return price(body)
    },
  })
  render(<App />)
  return { fetchMock, sent }
}

const field = (label: string) => screen.getByLabelText(label)
const result = () => screen.getByRole('region', { name: 'Résultat' })
/** Espaces typographiques de format.ts (fine, insécable) ramenées à des espaces simples. */
const plain = (text: string | null) => (text ?? '').replace(/[\u00a0\u2009]/g, ' ')
const rows = () => within(screen.getByRole('region', { name: 'Sous-jacents' })).queryAllByRole('row').slice(1)

describe('sous-jacents', () => {
  it('ajout par la recherche, en dernière ligne ; doublon signalé', async () => {
    // Scénarios « Ajout d'une valeur » et « Doublon ».
    open({ underlyings: [pick('SAP.DE', 'XETRA')] })
    const search = await screen.findByRole('combobox', { name: 'Ajouter une valeur' })
    await userEvent.type(search, 'asml')
    await userEvent.click(await screen.findByRole('option', { name: /ASML Holding/ }))
    expect(rows().map((r) => within(r).getByRole('rowheader').textContent)).toEqual(
      [expect.stringContaining('SAP.DE · XETRA'), expect.stringContaining('ASML.AS · Amsterdam')])
    await userEvent.type(search, 'asml')
    await userEvent.click(await screen.findByRole('option', { name: /ASML Holding/ }))
    expect(rows()).toHaveLength(2)
    expect(screen.getByText('ASML.AS est déjà dans la liste')).toBeInTheDocument()
  })

  it('dix valeurs : le champ est inactif et dit la limite', async () => {
    // Scénario « Dix valeurs ».
    open({ underlyings: Array.from({ length: 10 }, (_, i) => pick(`T${i}.PA`)) })
    const search = await screen.findByRole('combobox', { name: 'Ajouter une valeur' })
    expect(search).toBeDisabled()
    expect(search).toHaveAttribute('placeholder', '10 sous-jacents au plus')
  })

  it('ligne d’une valeur : données, PEG coloré, vol. 1 an historique, dividende à 0 % ; retrait', async () => {
    // Scénarios « Valeur de l'univers » et « Ligne d'un sous-jacent ».
    open({ underlyings: [pick('ASML.AS', 'Amsterdam'), pick('SAP.DE', 'XETRA')] }, (b) => productPrice(b.tickers, {
      underlyings: [productUnderlying('ASML.AS', { name: 'ASML Holding N.V.', peg: 0.8, dividendYield: null }),
        productUnderlying('SAP.DE', { upsidePct: null, sector: null })],
    }))
    await waitFor(() => expect(within(rows()[0]).getByText('ASML Holding N.V.')).toBeInTheDocument())
    const head = within(screen.getByRole('region', { name: 'Sous-jacents' })).getAllByRole('columnheader').map((h) => h.textContent)
    expect(head).toEqual(['Société', 'Devise', 'Secteur', 'Niveau initial', 'PEG', 'Vol. 1 an (historique)', 'DIV%', 'Potentiel', 'Retirer'])
    const cells = within(rows()[0]).getAllByRole('cell').map((c) => plain(c.textContent))
    expect(cells.slice(0, 7)).toEqual(['EUR', 'Technology', '100,00', '0,8', '28,4 %', '0,0 %', '+12,0 %'])
    expect(within(rows()[0]).getByText('0,8')).toHaveClass('tone-very-good')
    expect(within(rows()[1]).getAllByText('—')).toHaveLength(2)  // secteur et potentiel inconnus
    await userEvent.click(screen.getByRole('button', { name: 'Retirer ASML.AS' }))
    expect(rows()).toHaveLength(1)
  })

  it('valeur hors univers en échec : « Données indisponibles », réessai, raison dans le résultat', async () => {
    // Scénario « Récupération en échec ».
    let failing = true
    const { sent } = open({ underlyings: [pick('ASML.AS'), pick('HO.PA')] }, (b) => productPrice(b.tickers, failing ? {
      underlyings: [productUnderlying('ASML.AS'), productUnderlying('HO.PA', { status: 'unavailable', inUniverse: false })],
      error: 'données manquantes pour HO.PA', fairCouponPct: null,
    } : {}))
    const retry = await screen.findByRole('button', { name: 'Réessayer' })
    expect(within(rows()[1]).getByText(/Données indisponibles/)).toBeInTheDocument()
    expect(within(result()).getByText('Produit impossible à calculer : données manquantes pour HO.PA.')).toBeInTheDocument()
    expect(within(result()).queryByText(/par an/)).toBeNull()
    failing = false
    await userEvent.click(retry)
    await waitFor(() => expect(within(result()).getByText('8,40 % par an')).toBeInTheDocument())
    expect(sent).toHaveLength(2)
  })
})

describe('formulaire', () => {
  it('Phoenix par défaut : 36 mois, trimestrielle, rappel 100 %, coupon 70 % à mémoire, protection 60 % à maturité', async () => {
    // Scénarios « Formulaire d'un Phoenix » et « Un seul sous-jacent ».
    open(null)
    await screen.findByRole('heading', { name: 'Mécanisme' })
    expect(screen.getByRole('button', { name: 'Autocall Phoenix' })).toHaveAttribute('aria-pressed', 'true')
    expect(field('Maturité')).toHaveValue('36')
    expect(screen.getByRole('combobox', { name: 'Fréquence d’observation' })).toHaveValue('quarterly')
    expect(field('Barrière de rappel')).toHaveValue('100')
    expect(field('Dégressivité')).toHaveValue('0')
    expect(screen.getByRole('combobox', { name: 'Fréquence de la dégressivité' })).toHaveValue('observation')
    expect(field('Barrière de coupon')).toHaveValue('70')
    expect(screen.getByRole('checkbox', { name: 'Effet mémoire' })).toBeChecked()
    expect(field('Barrière de protection')).toHaveValue('60')
    expect(screen.getByRole('combobox', { name: 'Observation de la protection' })).toHaveValue('european')
    expect(field('Coupon annuel')).toHaveValue('')
    expect(screen.queryByRole('group', { name: 'Panier' })).toBeNull()  // aucun sous-jacent
  })

  it('un seul sous-jacent : pas de mode de panier, produit sur la valeur seule', async () => {
    // Scénario « Un seul sous-jacent » ; « Passage en équipondéré » : voir le passage à l'Athena.
    const { sent } = open({ underlyings: [pick('TTE.PA')] })
    await waitFor(() => expect(sent).toHaveLength(1))
    expect(screen.queryByRole('group', { name: 'Panier' })).toBeNull()
    expect(sent[0].params.basketMode).toBe('single')
  })

  it('passage à l’Athena : barrière de coupon et mémoire retirées, fréquence annuelle, autres paramètres gardés', async () => {
    // Scénarios « Passage à l'Athena » et « Libellé du coupon de l'Athena ».
    const { sent } = open({ underlyings: [pick('ASML.AS'), pick('SAP.DE'), pick('MC.PA')] })
    await screen.findByRole('heading', { name: 'Mécanisme' })
    await userEvent.click(screen.getByRole('button', { name: 'Équipondéré' }))
    await userEvent.clear(field('Maturité'))
    await userEvent.type(field('Maturité'), '48')
    await userEvent.click(screen.getByRole('button', { name: 'Athena' }))
    expect(screen.queryByLabelText('Barrière de coupon')).toBeNull()
    expect(screen.queryByRole('checkbox', { name: 'Effet mémoire' })).toBeNull()
    expect(screen.getByRole('combobox', { name: 'Fréquence d’observation' })).toHaveValue('annual')
    expect(field('Maturité')).toHaveValue('48')
    expect(screen.getByText('Versé in fine, cumulé, au rappel ou à l’échéance')).toBeInTheDocument()
    await waitFor(() => expect(sent.at(-1)!.params).toMatchObject(
      { archetype: 'athena', basketMode: 'equally_weighted', maturityMonths: 48, observationFrequency: 'annual' }))
    expect(sent.at(-1)!.params).not.toHaveProperty('couponBarrierPct')
  })

  it('maturité de 20 mois en semestriel : erreur sous le champ, pas de calcul, dernier résultat périmé', async () => {
    // Scénario « Maturité incompatible ».
    const { sent } = open({ underlyings: [pick('ASML.AS')] })
    await waitFor(() => expect(within(result()).getByText('8,40 % par an')).toBeInTheDocument())
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Fréquence d’observation' }), 'semi_annual')
    await userEvent.clear(field('Maturité'))
    await userEvent.type(field('Maturité'), '20')
    expect(screen.getByText('Un multiple de 6 mois')).toBeInTheDocument()
    expect(field('Maturité')).toHaveAttribute('aria-invalid', 'true')
    const before = sent.length
    await act(() => new Promise((r) => setTimeout(r, 500)))
    expect(sent.length).toBe(before)
    expect(result()).toHaveClass('is-stale')
  })

  it('barrière de coupon au-dessus du rappel ; maturité hors bornes', async () => {
    // Scénarios « Barrière de coupon trop haute » et « Paramètre hors bornes » (côté formulaire).
    open({ underlyings: [pick('ASML.AS')] })
    await screen.findByRole('heading', { name: 'Mécanisme' })
    await userEvent.clear(field('Barrière de coupon'))
    await userEvent.type(field('Barrière de coupon'), '105')
    expect(screen.getByText('Ne peut dépasser la barrière de rappel')).toBeInTheDocument()
    await userEvent.clear(field('Maturité'))
    await userEvent.type(field('Maturité'), '120')
    expect(screen.getByText('De 12 à 96 mois')).toBeInTheDocument()
  })
})

describe('résultat', () => {
  it('Phoenix mensuel au pair de 8,40 % : « 8,40 % par an », « soit 0,70 % par mois », taux et mention', async () => {
    // Scénarios « Coupon au pair mensuel » et « Mention présente ».
    open({ underlyings: [pick('ASML.AS')] }, (b) => {
      const p = productPrice(b.tickers)
      return { ...p, terms: { ...p.terms, observationFrequency: 'monthly' } }
    })
    await waitFor(() => expect(within(result()).getByText('8,40 % par an')).toBeInTheDocument())
    expect(within(result()).getByText('soit 0,70 % par mois')).toBeInTheDocument()
    expect(within(result()).getByText('Taux sans risque · Taux de dépôt de la BCE')).toBeInTheDocument()
    expect(within(result()).getByText(/^Simulation indicative sur paramètres historiques/)).toBeInTheDocument()
  })

  it('coupon saisi de 8 % : coupon au pair et valeur du produit en % du nominal', async () => {
    // Scénario « Coupon saisi ».
    const { sent } = open({ underlyings: [pick('ASML.AS')] }, (b) => {
      const p = productPrice(b.tickers, { valueAtCouponPct: b.params.couponRateAnnualPct ? 99.12 : null })
      return { ...p, terms: { ...p.terms, couponRateAnnualPct: b.params.couponRateAnnualPct ?? null } }
    })
    await screen.findByRole('heading', { name: 'Mécanisme' })
    await userEvent.type(field('Coupon annuel'), '8')
    await waitFor(() => expect(within(result()).getByText('Valeur avec un coupon de 8,00 %')).toBeInTheDocument())
    expect(within(result()).getByText('99,12 % du nominal')).toBeInTheDocument()
    expect(within(result()).getByText('8,40 % par an')).toBeInTheDocument()
    expect(sent.at(-1)!.params.couponRateAnnualPct).toBe(8)
  })

  it('calcul 400 ms après la saisie, requête précédente annulée, ancien résultat atténué', async () => {
    const pending: ((p: ProductPrice) => void)[] = []
    const { sent } = open({ underlyings: [pick('ASML.AS')] }, (b) => new Promise((resolve) => {
      pending.push(() => resolve(productPrice(b.tickers)))
    }))
    await waitFor(() => expect(sent).toHaveLength(1))
    act(() => pending[0](productPrice(['ASML.AS'])))
    await waitFor(() => expect(within(result()).getByText('8,40 % par an')).toBeInTheDocument())
    await userEvent.clear(field('Barrière de rappel'))
    await userEvent.type(field('Barrière de rappel'), '95')
    expect(result()).toHaveClass('is-stale')
    await waitFor(() => expect(sent).toHaveLength(2))  // une seule requête pour « 9 » puis « 95 »
    expect(sent[1].params.autocallBarrierPct).toBe(95)
    await userEvent.clear(field('Barrière de rappel'))
    await userEvent.type(field('Barrière de rappel'), '90')
    await waitFor(() => expect(sent).toHaveLength(3))
    expect(sent[1].signal!.aborted).toBe(true)
  })

  it('pas de coupon au pair, corrélation inconnue : la raison, sans coupon', async () => {
    // Scénarios « Pas de coupon au pair » et « Corrélation inconnue ».
    let answer: Partial<ProductPrice> = { noFairValue: true, fairCouponPct: null }
    const { sent } = open({ underlyings: [pick('ASML.AS'), pick('SAP.DE')] }, (b) => productPrice(b.tickers, answer))
    await waitFor(() => expect(within(result()).getByText('Aucun coupon positif ne ramène le produit au pair.')).toBeInTheDocument())
    expect(within(result()).queryByText(/par an/)).toBeNull()
    answer = { error: 'corrélation impossible à estimer entre ASML.AS et SAP.DE : moins de 60 rendements communs', fairCouponPct: null }
    await userEvent.click(screen.getByRole('button', { name: 'Équipondéré' }))
    await waitFor(() => expect(sent).toHaveLength(2))
    expect(await within(result()).findByText(/corrélation impossible à estimer entre ASML.AS et SAP.DE/)).toBeInTheDocument()
  })

  it('échéancier d’une Athena annuelle de 3 ans : deux rappels puis l’échéance avec la protection', async () => {
    // Scénario « Échéancier d'une Athena annuelle de 3 ans ».
    open({ underlyings: [pick('ASML.AS')] }, (b) => {
      const p = productPrice(b.tickers)
      return {
        ...p, terms: { ...p.terms, archetype: 'athena', observationFrequency: 'annual', couponBarrierPct: null, memoryCoupon: null },
        schedule: [12, 24, 36].map((month, i) => ({ index: i + 1, month, maturity: i === 2, autocallBarrierPct: i === 2 ? null : 100, couponBarrierPct: null })),
      }
    })
    await waitFor(() => expect(within(result()).getByText('Échéancier · 3 observations')).toBeInTheDocument())
    const table = within(result()).getByRole('table')
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['N°', 'Mois', 'Rappel'])
    expect(within(table).getAllByRole('row').slice(1).map((r) => plain(r.textContent))).toEqual(
      ['112100 %', '224100 %', '336Échéance · protection 60 % à maturité'])
  })
})
