/** Sous-onglets Diagnostic et Monte Carlo de l'onglet Structuration, et bouton Rapport du sous-onglet Produit (specs
 * product-diagnosis, product-monte-carlo, product-report). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { MonteCarloResult, ProductDiagnosis, ProductParams } from '../api'
import App from '../App'
import { STORAGE_KEY, type ProductState } from '../product'
import {
  MARKETS, mockApi, monteCarloResult, PRODUCT_CONFIG, productDiagnosis, productPrice, productStats, productUnderlying,
} from '../test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const pick = (ticker: string) => ({ ticker, name: `${ticker} SA`, exchange: 'Paris' })
const THREE = [pick('ASML.AS'), pick('SAP.DE'), pick('MC.PA')]

interface Body { tickers: string[]; params: ProductParams; paths?: number; horizon?: number | 'max' }

/** Ouvre un sous-onglet de Structuration sur un produit enregistré. */
function open(path: string, underlyings: ProductState['underlyings'], handlers: {
  diagnosis?: (b: Body) => ProductDiagnosis
  monteCarlo?: (b: Body) => MonteCarloResult | Promise<MonteCarloResult>
  report?: (b: Body) => Response | Promise<Response>
  basketMode?: string
} = {}) {
  const draft = {
    archetype: 'autocall_phoenix', basketMode: handlers.basketMode ?? 'worst_of', observationFrequency: 'quarterly',
    autocallStepDownFrequency: 'observation', memoryCoupon: true, barrierObservation: 'european',
    values: {
      maturityMonths: '36', autocallBarrierPct: '100', autocallStepDownPct: '0', couponBarrierPct: '70',
      protectionBarrierPct: '60', couponRateAnnualPct: '',
    },
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ underlyings, draft }))
  window.history.replaceState(null, '', path)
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
    '/api/products/diagnosis': post('diagnosis', handlers.diagnosis ?? ((b) => productDiagnosis(b.tickers))),
    '/api/products/monte-carlo': post('monte-carlo', handlers.monteCarlo ?? ((b) => monteCarloResult(b.tickers, b.paths))),
    '/api/products/report': post('report', handlers.report ?? (() => pdf())),
  })
  render(<App />)
  return sent
}

/** Réponse PDF du rapport, avec son nom de fichier. */
const pdf = (name = 'Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf') => new Response(new Blob(['%PDF-1.4']), {
  status: 200, headers: { 'Content-Type': 'application/pdf', 'Content-Disposition': `attachment; filename="${name}"` },
})

/** Téléchargement du PDF observé sans navigation : rend les noms des fichiers enregistrés. */
function stubDownload(): string[] {
  const saved: string[] = []
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:rapport'), revokeObjectURL: vi.fn() }))
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(this.download)
  })
  return saved
}

/** Espaces typographiques de format.ts (fine, insécable) ramenées à des espaces simples. */
const plain = (text: string | null) => (text ?? '').replace(/[  ]/g, ' ')
const region = (name: string) => screen.getByRole('region', { name })

describe('sous-onglet Diagnostic', () => {
  it('sans sous-jacent : renvoie au sous-onglet Produit', async () => {
    // Scénario « Produit sans sous-jacent ».
    const sent = open('/structuration/diagnostic', [])
    expect(await screen.findByText('Ajoutez au moins un sous-jacent dans le sous-onglet Produit.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Aller au sous-onglet Produit' })).toHaveAttribute('href', '/structuration')
    expect(sent.filter((s) => s.url === 'diagnosis')).toHaveLength(0)
  })

  it('produit impossible à calculer : la raison du calcul', async () => {
    open('/structuration/diagnostic', THREE, {
      diagnosis: (b) => productDiagnosis(b.tickers, { error: 'données manquantes pour MC.PA', basket: null, riskWorstOf: null, stats: null }),
    })
    expect(await screen.findByText('Produit impossible à calculer : données manquantes pour MC.PA.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Aller au sous-onglet Produit' })).toBeInTheDocument()
  })

  it('worst-of : Panier, Risque worst-of puis Produit, dans l’ordre de lecture', async () => {
    // Scénarios « Panier de trois valeurs », « Potentiel inconnu », « Valeur la plus volatile », « Effet du worst-of ».
    open('/structuration/diagnostic', THREE)
    await screen.findByRole('region', { name: 'Panier' })
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent))
      .toEqual(['Profil du produit', 'Panier', 'Risque worst-of', 'Produit'])
    const basket = region('Panier')
    expect(within(basket).getByText('Panier moyennement volatil et moyennement corrélé.')).toBeInTheDocument()
    expect(within(basket).getByText('2 secteurs : Technology, Consumer Cyclical')).toBeInTheDocument()
    expect(within(basket).getByText('Rendements quotidiens · 1 an')).toBeInTheDocument()
    expect(within(basket).getByText('sur 2 valeurs')).toBeInTheDocument()
    expect(within(basket).getAllByRole('row')).toHaveLength(4)
    const risk = region('Risque worst-of')
    expect(plain(within(risk).getByText('Risque moyen des valeurs').nextSibling!.textContent)).toBe('10,2 %')
    expect(plain(within(risk).getByText(/la moins performante sous la protection/).nextSibling!.textContent)).toBe('21,7 %')
    expect(plain(within(risk).getAllByRole('row')[1].textContent)).toContain('50,0 %')
    // Un seul tableau : trois valeurs, puis les trois comparaisons en pied, sous « Sous la protection ».
    expect(within(risk).getAllByRole('table')).toHaveLength(1)
    expect(within(risk).getAllByRole('row')).toHaveLength(7)
    expect(within(risk).getByText(
      'La moins performante finit sous la protection 2 fois sur 10 ; une valeur prise seule, 1 fois sur 10.',
    )).toBeInTheDocument()
  })

  it('produit : durée de vie en chiffre clé, probabilités complémentaires, échéancier', async () => {
    // Scénarios « Phoenix souvent rappelé », « Probabilités complémentaires », « Somme des rappels ».
    open('/structuration/diagnostic', THREE)
    const product = await screen.findByRole('region', { name: 'Produit' })
    expect(within(product).getByText('1,4 an')).toBeInTheDocument()
    expect(within(product).getByText('17 mois')).toBeInTheDocument()
    expect(within(product).getByText('Rappelé avant l’échéance 7 fois sur 10 ; perte en capital 1 fois sur 10.')).toBeInTheDocument()
    expect(plain(within(product).getByText('Rappel anticipé').nextSibling!.textContent)).toBe('72,0 %')
    expect(plain(within(product).getByText('Aller à l’échéance').nextSibling!.textContent)).toBe('28,0 %')
    expect(plain(within(product).getByText('Coupon au pair').nextSibling!.textContent)).toBe('8,40 % par an')
    const rows = within(product).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(12)
    expect(plain(rows[11].textContent)).toContain('Échéance')
    // Échéancier en graphique : deux barres par observation, la dernière barre de rappel évidée (arrivée à l'échéance).
    const chart = within(product).getByRole('img', { name: /12 observations/ })
    expect(chart.querySelectorAll('.sched-recall')).toHaveLength(12)
    expect(chart.querySelectorAll('.sched-coupon')).toHaveLength(12)
    expect(chart.querySelectorAll('.sched-recall.is-maturity')).toHaveLength(1)
    await userEvent.hover(chart.querySelectorAll('.sched-hit')[2])
    const tip = within(product).getByRole('status')
    expect(plain(tip.textContent)).toMatch(/^Observation 3 · mois 9Barrière de rappel 100 % · de coupon 70 %Rappel/)
    expect(within(product).getByText(/5 000 trajectoires/)).toBeInTheDocument()
  })

  it('shark fin : participation, désactivation, sans rappel, coupons ni protection', async () => {
    // Scénario « Indicateurs d'un shark fin ».
    open('/structuration/diagnostic', THREE, { diagnosis: (b) => {
      const d = productDiagnosis(b.tickers)
      return { ...d,
        terms: { ...d.terms, archetype: 'shark_fin', observationFrequency: null, autocallBarrierPct: null, couponBarrierPct: null,
          memoryCoupon: null, protectionBarrierPct: null, capitalProtectionFloorPct: 100, knockOutBarrierPct: 130, rebatePct: 5 },
        stats: productStats({ fairCouponPct: null, fairParticipationPct: 74, referenceCouponPct: null, earlyRecallProbability: null,
          protectionBreachProbability: null, couponRatio: null, knockOutProbability: 31.5, lossProbability: 0, meanLossPct: null,
          observations: [{ index: 1, month: 36, maturity: true, autocallBarrierPct: null, couponBarrierPct: null,
            recallProbability: null, couponProbability: null }] }) }
    } })
    const product = await screen.findByRole('region', { name: 'Produit' })
    expect(plain(within(product).getByText('Participation au pair').nextSibling!.textContent)).toBe('74,00 %')
    expect(plain(within(product).getByText('Barrière désactivante touchée').nextSibling!.textContent)).toBe('31,5 %')
    expect(within(product).getByText('Perte en capital moins d’une fois sur 10.')).toBeInTheDocument()
    for (const gone of ['Rappel anticipé', 'Part des coupons versés', 'Protection franchie', 'Coupon au pair']) {
      expect(within(product).queryByText(gone)).toBeNull()
    }
    expect(within(product).getByText(/à la participation au pair/)).toBeInTheDocument()
  })

  it('discount : prix juste, échéancier d’une ligne avec le cap, sans graphique', async () => {
    // Scénarios « Échéancier d'un discount » et « Prix juste identique ».
    open('/structuration/diagnostic', THREE, { diagnosis: (b) => {
      const d = productDiagnosis(b.tickers)
      return { ...d,
        terms: { ...d.terms, archetype: 'discount_certificate', maturityMonths: 12, observationFrequency: null, autocallBarrierPct: null,
          couponBarrierPct: null, memoryCoupon: null, protectionBarrierPct: null, capPct: 100 },
        stats: productStats({ fairCouponPct: null, fairPricePct: 92, referenceCouponPct: null, earlyRecallProbability: null,
          protectionBreachProbability: null, couponRatio: null, expectedLifeYears: 1,
          observations: [{ index: 1, month: 12, maturity: true, autocallBarrierPct: null, couponBarrierPct: null,
            recallProbability: null, couponProbability: null }] }) }
    } })
    const product = await screen.findByRole('region', { name: 'Produit' })
    expect(plain(within(product).getByText('Prix juste').nextSibling!.textContent)).toBe('92,00 %')
    expect(within(product).queryByRole('img', { name: /observation/ })).toBeNull()
    const table = within(product).getByRole('table')
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['N°', 'Mois', 'Paiement'])
    expect(within(table).getAllByRole('row').slice(1).map((r) => plain(r.textContent))).toEqual(['112Échéance · cap 100 %'])
  })

  it('sous-onglet Produit : même graphique d’échéancier, probabilités du Diagnostic', async () => {
    const sent = open('/structuration', THREE)
    const result = await screen.findByRole('region', { name: 'Résultat' })
    const chart = await within(result).findByRole('img', { name: /12 observations/ })
    expect(chart.querySelectorAll('.sched-recall')).toHaveLength(12)
    expect(within(result).getByText('Arrivée à l’échéance')).toBeInTheDocument()
    expect(sent.filter((s) => s.url === 'diagnosis')).toHaveLength(1)
  })

  it('profil : verdict, facteurs nommés avec valeur et note, valeurs colorées dans les sections', async () => {
    // Scénarios « Worst-of volatile et peu corrélé », « Facteurs nommés », « Volatilité élevée colorée ».
    open('/structuration/diagnostic', THREE, {
      diagnosis: (b) => productDiagnosis(b.tickers, {
        profile: {
          label: 'aggressive', score: 6, factors: [
            { id: 'volatility', value: 39.8, level: 2 }, { id: 'correlation', value: 0.04, level: 2 },
            { id: 'loss', value: 56.4, level: 2 },
          ],
        },
      }),
    })
    const profile = await screen.findByRole('region', { name: 'Profil du produit' })
    expect(within(profile).getByText('Agressif')).toHaveClass('tone-very-bad')
    expect(within(profile).getByText('6 points sur 6')).toBeInTheDocument()
    const factors = within(profile).getAllByRole('listitem').map((li) => plain(li.textContent))
    expect(factors).toEqual([
      'Volatilité 1 an moyenne39,8 %élevée', 'Corrélation moyenne0,04risque élevé', 'Perte en capital56,4 %élevée',
    ])
    expect(within(region('Panier')).getByText('Panier volatil et peu corrélé.')).toBeInTheDocument()
    expect(within(region('Panier')).getByText('Vol. 1 an moyenne').nextSibling).toHaveClass('tone-very-bad')
    expect(within(region('Panier')).getByText('Corrélation moyenne').nextSibling).toHaveClass('tone-very-bad')
    expect(within(region('Produit')).getByText('Perte en capital').nextSibling).toHaveClass('tone-very-bad')
  })

  it('panier équipondéré : corrélation forte notée risque élevé, barre inversée, constat par la valeur', async () => {
    // Scénario « Panier équipondéré corrélé ».
    open('/structuration/diagnostic', THREE, {
      diagnosis: (b) => {
        const d = productDiagnosis(b.tickers)
        return productDiagnosis(b.tickers, {
          terms: { ...d.terms, basketMode: 'equally_weighted' }, riskWorstOf: null,
          profile: { label: 'balanced', score: 3, factors: [
            { id: 'volatility', value: 31.2, level: 1 }, { id: 'correlation', value: 0.7, level: 2 }, { id: 'loss', value: 9.5, level: 0 },
          ] },
        })
      },
    })
    const profile = await screen.findByRole('region', { name: 'Profil du produit' })
    const corr = within(profile).getAllByRole('listitem')[1]
    expect(plain(corr.textContent)).toBe('Corrélation moyenne0,70risque élevé')
    expect([...corr.querySelectorAll('.diag-zone')].map((z) => z.className.replace('diag-zone ', '')))
      .toEqual(['tone-good', 'tone-neutral', 'tone-very-bad'])
    expect(within(region('Panier')).getByText('Panier moyennement volatil et très corrélé.')).toBeInTheDocument()
  })

  it('volatilité de chaque sous-jacent colorée aux seuils du profil', async () => {
    open('/structuration/diagnostic', THREE, {
      diagnosis: (b) => productDiagnosis(b.tickers, {
        underlyings: [20, 30, 40].map((v, i) => ({ ...productDiagnosis(b.tickers).underlyings[i], vol252: v })),
      }),
    })
    const basket = await screen.findByRole('region', { name: 'Panier' })
    const cells = within(basket).getAllByText(/^(20|30|40),0.%$/).map((c) => c.className)
    expect(cells).toEqual([expect.stringContaining('tone-good'), expect.stringContaining('tone-neutral'),
      expect.stringContaining('tone-very-bad')])
  })

  it('panier équipondéré : pas de section Risque worst-of', async () => {
    // Scénario « Panier équipondéré ».
    open('/structuration/diagnostic', THREE, {
      basketMode: 'equally_weighted', diagnosis: (b) => productDiagnosis(b.tickers, { riskWorstOf: null }),
    })
    await screen.findByRole('region', { name: 'Produit' })
    expect(screen.queryByRole('region', { name: 'Risque worst-of' })).not.toBeInTheDocument()
  })

  it('panier avec un indice : « 1 secteur : Technology · 1 indice », ligne de l\'indice', async () => {
    // Scénarios « Panier avec un indice » et « Ligne d'un indice ».
    open('/structuration/diagnostic', [pick('^STOXX50E'), pick('ASML.AS')], {
      diagnosis: (b) => {
        const d = productDiagnosis(b.tickers)
        return {
          ...d, basket: { ...d.basket!, sectors: ['Technology'], indexCount: 1 },
          underlyings: [productUnderlying('^STOXX50E', { kind: 'index', sector: null, peg: null, upsidePct: null,
            dividendYield: 3, dividendSource: 'override' }), productUnderlying('ASML.AS')],
        }
      },
    })
    const basket = await screen.findByRole('region', { name: 'Panier' })
    expect(within(basket).getByText('1 secteur : Technology · 1 indice')).toBeInTheDocument()
    const cells = within(within(basket).getAllByRole('row')[1]).getAllByRole('cell').map((c) => plain(c.textContent))
    expect(cells).toEqual(['Indice', '28,4 %', '—', '3,0 %Saisi', '—'])
  })

  it('une seule valeur : corrélation « — »', async () => {
    // Scénario « Un seul sous-jacent ».
    open('/structuration/diagnostic', [pick('TTE.PA')])
    const basket = await screen.findByRole('region', { name: 'Panier' })
    expect(within(basket).getByText('Corrélation moyenne').nextSibling!.textContent).toBe('—')
    expect(within(basket).getByText('1 secteur : Technology')).toBeInTheDocument()
    expect(within(basket).getByText('Panier moyennement volatil.')).toBeInTheDocument()
  })
})

describe('sous-onglet Monte Carlo', () => {
  it('ouverture : 20 000 trajectoires proposées, rien de lancé', async () => {
    // Scénario « Ouverture du sous-onglet ».
    const sent = open('/structuration/monte-carlo', THREE)
    const choice = await screen.findByRole('group', { name: 'Nombre de trajectoires' })
    expect(within(choice).getByRole('button', { pressed: true }).textContent).toMatch(/^20.000 trajectoires$/)
    expect(screen.getByRole('button', { name: 'Lancer la simulation' })).toBeEnabled()
    expect(screen.queryByRole('heading', { name: /trajectoires/ })).not.toBeInTheDocument()
    expect(sent.filter((s) => s.url === 'monte-carlo')).toHaveLength(0)
  })

  it('lancement : calcul en cours, puis résultat ; nombre choisi envoyé', async () => {
    // Scénario « Simulation de 20 000 trajectoires ».
    let finish: (r: MonteCarloResult) => void = () => {}
    const sent = open('/structuration/monte-carlo', THREE, {
      monteCarlo: () => new Promise<MonteCarloResult>((resolve) => { finish = resolve }),
    })
    await userEvent.click(await screen.findByRole('button', { name: /^50.000 trajectoires$/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Lancer la simulation' }))
    expect(screen.getByRole('button', { name: 'Simulation en cours…' })).toBeDisabled()
    expect(sent.find((s) => s.url === 'monte-carlo')!.body.paths).toBe(50000)
    finish(monteCarloResult(['ASML.AS', 'SAP.DE', 'MC.PA'], 50000))
    const title = await screen.findByRole('heading', { name: /trajectoires/ })
    expect(plain(title.textContent)).toBe('50 000 trajectoires · calculées en 3,4 s')
    expect(screen.getByText('1,4 an')).toBeInTheDocument()
    expect(screen.getAllByRole('img')).toHaveLength(4)
  })

  it('capital protégé : participation au pair et sa convergence, sans rappel ni durée de vie', async () => {
    // Scénario « Monte Carlo d'un capital protégé ».
    open('/structuration/monte-carlo', THREE, { monteCarlo: (b) => {
      const r = monteCarloResult(b.tickers, 20000)
      const maturity = [{ index: 1, month: 36, maturity: true, autocallBarrierPct: null, couponBarrierPct: null }]
      return { ...r,
        terms: { ...r.terms, archetype: 'capital_protected_note', observationFrequency: null, autocallBarrierPct: null,
          couponBarrierPct: null, memoryCoupon: null, protectionBarrierPct: null, capitalProtectionFloorPct: 100 },
        schedule: maturity,
        stats: productStats({ fairCouponPct: null, fairParticipationPct: 62, referenceCouponPct: null, earlyRecallProbability: null,
          expectedLifeYears: 3, observations: maturity.map((m) => ({ ...m, recallProbability: null, couponProbability: null })) }),
        figures: { ...r.figures!, convergence: [61.2, 61.8, 62.1, 62].map((v, i) => ({ paths: 5000 * (i + 1), fairCouponPct: v })),
          life: [{ index: 1, month: 36, probability: 100 }], sample: [[120], [95]] } }
    } })
    await userEvent.click(await screen.findByRole('button', { name: 'Lancer la simulation' }))
    await screen.findByRole('heading', { name: /trajectoires/ })
    expect(plain(screen.getByText('Participation au pair').nextSibling!.textContent)).toBe('62,00 %')
    expect(screen.queryByText('Rappel anticipé')).toBeNull()
    expect(screen.getByRole('img', { name: /^Convergence de la participation au pair : 62,00/ })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Durée de vie' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Trajectoires du panier' })).toBeNull()
  })

  it('produit modifié après la simulation : résultat atténué, marqué périmé, relance proposée', async () => {
    // Scénario « Barrière modifiée ».
    open('/structuration/monte-carlo', THREE)
    await userEvent.click(await screen.findByRole('button', { name: 'Lancer la simulation' }))
    await screen.findByRole('heading', { name: /trajectoires/ })
    await userEvent.click(screen.getByRole('link', { name: 'Produit' }))
    const protection = await screen.findByLabelText('Barrière de protection')
    await userEvent.clear(protection)
    await userEvent.type(protection, '55')
    await userEvent.click(screen.getByRole('link', { name: 'Monte Carlo' }))
    expect(await screen.findByText('Produit modifié depuis la simulation')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Relancer la simulation' })).toBeEnabled()
    await waitFor(() => expect(screen.getByRole('heading', { name: /trajectoires/ }).closest('.product-mc-result'))
      .toHaveClass('is-stale'))
  })
})

describe('bouton Rapport du sous-onglet Produit', () => {
  it('en bas du sous-onglet Produit : génération, puis fichier téléchargé sous son nom', async () => {
    // Scénario « Téléchargement ».
    let finish: (r: Response) => void = () => {}
    const sent = open('/structuration', THREE, { report: () => new Promise<Response>((r) => { finish = r }) })
    const saved = stubDownload()
    const button = await screen.findByRole('button', { name: 'Rapport' })
    expect(screen.getByText('PDF A4 du produit, mise en page provisoire ; backtest sur 10 ans')).toBeInTheDocument()
    await userEvent.click(button)
    expect(screen.getByRole('button', { name: 'Génération en cours…' })).toBeDisabled()
    expect(sent.find((s) => s.url === 'report')!.body.paths).toBeUndefined()
    expect(sent.find((s) => s.url === 'report')!.body.horizon).toBe(10)  // horizon du sous-onglet Backtest
    finish(pdf())
    expect(await screen.findByRole('button', { name: 'Rapport' })).toBeEnabled()
    expect(saved).toEqual(['Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf'])
    expect(screen.queryByRole('link', { name: 'Rapport' })).not.toBeInTheDocument()  // plus de sous-onglet Rapport
  })

  it('après un Monte Carlo du produit : la simulation entre au rapport', async () => {
    const sent = open('/structuration/monte-carlo', THREE)
    stubDownload()
    await userEvent.click(await screen.findByRole('button', { name: 'Lancer la simulation' }))
    await screen.findByRole('heading', { name: /trajectoires/ })
    await userEvent.click(screen.getByRole('link', { name: 'Produit' }))
    expect(plain(screen.getByText(/mise en page provisoire/).textContent))
      .toBe('PDF A4 du produit, mise en page provisoire ; avec le Monte Carlo de 20 000 trajectoires ; backtest sur 10 ans')
    await userEvent.click(screen.getByRole('button', { name: 'Rapport' }))
    await waitFor(() => expect(sent.find((s) => s.url === 'report')?.body.paths).toBe(20000))
  })

  it('navigateur de rendu absent : le message du serveur', async () => {
    // Scénario « Navigateur de rendu absent ».
    const detail = 'Génération du PDF indisponible : Chromium introuvable : lancer « python -m playwright install --only-shell chromium » dans le venv du backend'
    open('/structuration', THREE, {
      report: () => new Response(JSON.stringify({ detail }), { status: 503, headers: { 'Content-Type': 'application/json' } }),
    })
    await userEvent.click(await screen.findByRole('button', { name: 'Rapport' }))
    expect((await screen.findByText(/^PDF indisponible/)).textContent).toBe(`PDF indisponible : ${detail}`)
    expect(screen.getByRole('button', { name: 'Rapport' })).toBeEnabled()
  })

  it('sans sous-jacent : bouton inactif et la raison', async () => {
    open('/structuration', [])
    expect(await screen.findByRole('button', { name: 'Rapport' })).toBeDisabled()
    expect(screen.getByText('Ajoutez au moins un sous-jacent pour générer le rapport.')).toBeInTheDocument()
  })
})
