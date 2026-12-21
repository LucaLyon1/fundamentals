/** Onglet Screener dans l'application complète (specs stock-screener, index-tabs, index-navigation, stock-page). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import {
  MARKETS, mockApi, screenerBodies, screenerStock, serveIndex, serveScreener, stock, stockPage,
} from './test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

// 30 valeurs des trois marchés : SAP en tête des capitalisations ; ROE connu pour une valeur sur deux.
const MARKET_OF = ['us', 'europe', 'asia']
const STOCKS = Array.from({ length: 30 }, (_, i) => screenerStock({
  ticker: i === 0 ? 'SAP.DE' : `S${i}`, name: i === 0 ? 'SAP SE' : `Société ${i}`,
  market: i === 0 ? 'europe' : MARKET_OF[i % 3], indices: i === 0 ? ['eurostoxx50'] : ['sp100'],
  marketCapEur: i === 0 ? 1.21e12 : 1e11 - i * 1e9, pe: 5 + i, dividendYield: i % 5,
  returnOnEquity: i % 2 === 0 ? i : null, operatingMargin: 10 + i, recommendationLabel: 'buy', recommendationScore: 2,
  upsidePct: 10,
}))

const INDEX_STOCKS = [stock({ ticker: 'AAPL', name: 'Apple Inc.' })]

function openAt(path: string) {
  window.history.replaceState(null, '', path)
  const fetchMock = mockApi({
    '/api/markets': MARKETS,
    '/api/screener': serveScreener(STOCKS),
    '/api/markets/us/indices/sp100/stocks': serveIndex('us', 'sp100', INDEX_STOCKS),
    '/api/markets/europe/indices/eurostoxx50/stocks': serveIndex('europe', 'eurostoxx50', INDEX_STOCKS),
    '/api/markets/europe/indices/ftse100/stocks': serveIndex('europe', 'ftse100', INDEX_STOCKS),
    '/api/stocks/SAP.DE': stockPage({ market: 'europe', indices: ['eurostoxx50'], stock: stock({ ticker: 'SAP.DE', name: 'SAP SE' }) }),
  })
  render(<App />)
  return fetchMock
}

const nav = () => screen.getByRole('navigation', { name: 'Navigation principale' })
const builder = () => screen.getByRole('region', { name: 'Critères' })
const table = () => document.querySelector('table.screener-table') as HTMLTableElement
const rows = () => [...table().querySelectorAll<HTMLElement>('tbody tr')]
const headers = () => [...table().querySelectorAll('thead th:not(.pick)')].map((th) => th.querySelector('.sort-button')!.textContent!.replace(/ [↑↓]$/, ''))
const lastBody = (fetchMock: ReturnType<typeof mockApi>) => screenerBodies(fetchMock).at(-1)!

async function openScreener() {
  const fetchMock = openAt('/screener')
  await waitFor(() => expect(table()).not.toBeNull())
  await waitFor(() => expect(rows().length).toBe(20))
  return fetchMock
}

async function addCriterion(choice?: string) {
  await userEvent.click(within(builder()).getByRole('button', { name: '+ Ajouter un critère' }))
  const selects = within(builder()).getAllByRole('combobox', { name: 'Indicateur' })
  if (choice) await userEvent.selectOptions(selects.at(-1)!, choice)
}

describe('onglet Screener', () => {
  it('ouverture directe : sept onglets, Screener courant, univers et plus fortes capitalisations', async () => {
    await openScreener()
    expect(within(nav()).getAllByRole('link').map((l) => l.textContent)).toEqual(['Dashboard', 'Secteurs', 'Calendrier corporate', 'Screener', 'Macro', 'News', 'Structuration'])
    expect(within(nav()).getByRole('link', { name: 'Screener' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { name: 'Tous les marchés · 30 valeurs' })).toBeInTheDocument()
    expect(within(builder()).queryAllByRole('combobox', { name: 'Indicateur' })).toHaveLength(0)
    expect(within(rows()[0]).getByText('SAP SE')).toBeInTheDocument()
  })

  it('zones : ni synthèse ni filtres simples, en-tête d’écran juste après la barre supérieure, sélecteurs masqués', async () => {
    const fetchMock = await openScreener()
    expect(screen.queryByRole('region', { name: 'Synthèse de l’indice' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Recherche et filtres' })).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Marché' })).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Indice' })).not.toBeInTheDocument()
    const topbar = document.querySelector('header.topbar')!
    // En-tête d'écran juste après la barre supérieure (spec index-tabs, « Ordre des zones »).
    expect(topbar.nextElementSibling?.firstElementChild).toBe(screen.getByRole('heading', { level: 1, name: 'Screener' }).parentElement)
    // La liste de l'indice n'est pas interrogée sur le Screener.
    expect(fetchMock.mock.calls.some((c) => (c[0] as string).includes('/indices/'))).toBe(false)
  })

  it('le FTSE 100 choisi est retrouvé en revenant au Dashboard', async () => {
    openAt('/')
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Marché' })).not.toBeDisabled())
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Marché' }), 'europe')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Indice' }), 'ftse100')
    await waitFor(() => expect(nav()).toBeInTheDocument())
    await userEvent.click(within(nav()).getByRole('link', { name: 'Screener' }))
    await waitFor(() => expect(table()).not.toBeNull())
    expect(screen.queryByRole('combobox', { name: 'Indice' })).not.toBeInTheDocument()
    await userEvent.click(within(nav()).getByRole('link', { name: 'Dashboard' }))
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Indice' })).toHaveValue('ftse100'))
  })

  it('fraîcheur de l’univers dans la barre supérieure', async () => {
    await openScreener()
    expect(screen.getByText(/Univers mis à jour le/)).toHaveTextContent('Univers mis à jour le 30 nov 26 10:15')
  })
})

describe('constructeur de critères', () => {
  it('ajout d’un critère : ROE ≥ 15 %', async () => {
    const fetchMock = await openScreener()
    await addCriterion('returnOnEquity')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de ROE' }), '15')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([{ kind: 'range', metric: 'returnOnEquity', min: 15 }]))
    await waitFor(() => expect(rows()).toHaveLength(7)) // ROE de 16 à 28, une valeur sur deux
  })

  it('bascule en « Au moins une »', async () => {
    const fetchMock = await openScreener()
    await addCriterion('pe')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Maximum de PER' }), '6')
    await addCriterion('dividendYield')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de Rendement du dividende' }), '4')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toHaveLength(2))
    await userEvent.click(within(builder()).getByRole('button', { name: 'Au moins une' }))
    expect(within(builder()).getByRole('button', { name: 'Au moins une' })).toHaveAttribute('aria-pressed', 'true')
    await waitFor(() => expect(lastBody(fetchMock).match).toBe('any'))
  })

  it('capitalisation en milliards d’euros, avec la valeur comprise sous le champ', async () => {
    const fetchMock = await openScreener()
    await addCriterion() // « Cap. » par défaut
    const min = within(builder()).getByRole('textbox', { name: 'Minimum de Capitalisation (€)' })
    await userEvent.type(min, '50')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([{ kind: 'range', metric: 'marketCapEur', min: 50e9 }]))
    expect(within(builder()).getByText('= 50 Md€')).toBeInTheDocument()
    await userEvent.clear(min)
    await userEvent.type(min, '1,2 T')
    expect(within(builder()).getByText('= 1,2 T€')).toBeInTheDocument()
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([{ kind: 'range', metric: 'marketCapEur', min: 1.2e12 }]))
  })

  it('saisie illisible signalée avec les formats attendus', async () => {
    await openScreener()
    await addCriterion()
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de Capitalisation (€)' }), '12 kg')
    expect(within(builder()).getByRole('alert')).toHaveTextContent('Format attendu : 50, 50,5 Md, 1,2 T ou 800 M')
  })

  it('bornes inversées signalées sur la ligne, critère non envoyé', async () => {
    const fetchMock = await openScreener()
    await addCriterion('pe')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de PER' }), '20')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Maximum de PER' }), '10')
    expect(within(builder()).getByRole('alert')).toHaveTextContent('Le minimum dépasse le maximum')
    await new Promise((r) => setTimeout(r, 400))
    expect(screenerBodies(fetchMock).some((b) => b.criteria.some((c) => c.kind === 'range' && c.metric === 'pe' && c.max === 10))).toBe(false)
  })

  it('une saisie n’est envoyée que 300 ms après la dernière frappe', async () => {
    const fetchMock = await openScreener()
    await addCriterion()
    const before = screenerBodies(fetchMock).length
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de Capitalisation (€)' }), '150')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([{ kind: 'range', metric: 'marketCapEur', min: 150e9 }]))
    expect(screenerBodies(fetchMock).length).toBe(before + 1) // ni « 1 », ni « 15 »
  })

  it('retrait d’un critère et réinitialisation', async () => {
    const fetchMock = await openScreener()
    await addCriterion('pe')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Maximum de PER' }), '10')
    await addCriterion('returnOnEquity')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de ROE' }), '5')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toHaveLength(2))
    await userEvent.click(within(builder()).getByRole('button', { name: 'Retirer le critère PER' }))
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([{ kind: 'range', metric: 'returnOnEquity', min: 5 }]))
    expect(within(builder()).getByRole('button', { name: '+ Ajouter un critère' })).toHaveFocus()
    await userEvent.click(within(builder()).getByRole('button', { name: 'Réinitialiser' }))
    expect(within(builder()).queryAllByRole('combobox', { name: 'Indicateur' })).toHaveLength(0)
    await waitFor(() => expect(lastBody(fetchMock)).toMatchObject({ match: 'all', criteria: [] }))
  })

  it('critère de liste : menu à cases', async () => {
    const fetchMock = await openScreener()
    await addCriterion('market')
    await userEvent.click(within(builder()).getByRole('button', { name: /^Marché : choisir/ }))
    // L'optgroup « Marché » du choix d'indicateur est aussi un groupe : on prend le panneau du menu.
    const group = within(builder()).getAllByRole('group', { name: 'Marché' }).find((g) => g.tagName === 'DIV')!
    await userEvent.click(within(group).getByLabelText('Europe'))
    await userEvent.click(within(group).getByLabelText('Asie'))
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([{ kind: 'list', field: 'market', values: ['asia', 'europe'] }]))
    expect(within(builder()).getByRole('button', { name: /^Marché · 2/ })).toBeInTheDocument()
    await waitFor(() => expect(rows().every((r) => /Europe|Asie/.test(r.querySelectorAll('td:not(.pick)')[1].textContent!))).toBe(true))
  })

  it('le choix ajouté prend le focus (clavier)', async () => {
    await openScreener()
    await addCriterion()
    expect(within(builder()).getByRole('combobox', { name: 'Indicateur' })).toHaveFocus()
  })
})

describe('résultats du Screener', () => {
  it('colonnes fixes, colonne d’un critère après Cap., colonnes de fin', async () => {
    await openScreener()
    expect(headers()).toEqual(['Société', 'Marché', 'Secteur', 'Cap.', 'PER', 'PEG', 'Vol. 1 an', 'DIV%', 'Consensus', 'Potentiel'])
    await addCriterion('operatingMargin')
    expect(headers()).toEqual(['Société', 'Marché', 'Secteur', 'Cap.', 'Marge op.', 'PER', 'PEG', 'Vol. 1 an', 'DIV%', 'Consensus', 'Potentiel'])
  })

  it('critère sur le PEG : colonne parmi celles des critères, pas répétée après PER', async () => {
    await openScreener()
    await addCriterion('peg')
    expect(headers()).toEqual(['Société', 'Marché', 'Secteur', 'Cap.', 'PEG', 'PER', 'Vol. 1 an', 'DIV%', 'Consensus', 'Potentiel'])
  })

  it('sélection : survit à un critère qui écarte la valeur cochée', async () => {
    // Scénario « Critère qui écarte une valeur cochée » : SAP (ROE 0) sort des résultats avec ROE ≥ 15 %.
    await openScreener()
    await userEvent.click(within(rows()[0]).getByRole('checkbox', { name: 'Sélectionner SAP SE' }))
    const bar = () => screen.getByRole('region', { name: 'Sélection à structurer' })
    expect(bar()).toHaveTextContent('1 valeur sélectionnée · SAP.DE')
    await addCriterion('returnOnEquity')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de ROE' }), '15')
    await waitFor(() => expect(rows()).toHaveLength(7))
    expect(rows().some((r) => r.textContent!.includes('SAP SE'))).toBe(false)
    expect(bar()).toHaveTextContent('1 valeur sélectionnée · SAP.DE')
  })

  it('carte PEG × Vol : points demandés, clic qui coche, vue conservée au retour de Macro', async () => {
    // Scénarios « Sélection depuis la carte » et « Retour sur la carte ».
    window.history.replaceState(null, '', '/screener')
    const fetchMock = mockApi({
      '/api/markets': MARKETS,
      '/api/screener': serveScreener(STOCKS.map((s, i) => ({ ...s, peg: i % 4 === 3 ? null : 0.5 + i / 10, vol252: 18 + i }))),
    })
    render(<App />)
    await waitFor(() => expect(rows().length).toBe(20))
    await userEvent.click(screen.getByRole('button', { name: 'Carte PEG × Vol' }))
    const sap = await screen.findByRole('checkbox', { name: /^SAP SE \(SAP\.DE\)/ })
    expect(lastBody(fetchMock).view).toBe('points')
    expect(screen.getByText('23 valeurs sur 30 · PEG négatif ou inconnu écarté')).toBeInTheDocument()
    expect(table()).toBeNull()

    await userEvent.click(sap)
    expect(screen.getByRole('region', { name: 'Sélection à structurer' })).toHaveTextContent('1 valeur sélectionnée · SAP.DE')
    expect(sap).toHaveAttribute('aria-checked', 'true')

    await userEvent.click(within(nav()).getByRole('link', { name: 'Macro' }))
    await userEvent.click(within(nav()).getByRole('link', { name: 'Screener' }))
    expect(await screen.findByRole('checkbox', { name: /^SAP SE \(SAP\.DE\)/ })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByRole('button', { name: 'Carte PEG × Vol' })).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(screen.getByRole('button', { name: 'Tableau' }))
    await waitFor(() => expect(rows().length).toBe(20))
    expect(lastBody(fetchMock).view).toBe('rows')
  })

  it('tri par une colonne, puis sens inversé', async () => {
    const fetchMock = await openScreener()
    await userEvent.click(within(table()).getByRole('button', { name: 'PER' }))
    await waitFor(() => expect(lastBody(fetchMock)).toMatchObject({ sort: 'pe', order: 'asc' }))
    await userEvent.click(within(table()).getByRole('button', { name: 'PER' }))
    await waitFor(() => expect(lastBody(fetchMock)).toMatchObject({ sort: 'pe', order: 'desc' }))
  })

  it('note de conversion', async () => {
    await openScreener()
    expect(screen.getByText(/^Montants en euros/)).toHaveTextContent(
      'Montants en euros, convertis au taux du 30/11/2026 : 1 € = 1,10 $ · 0,85 £ · 160 ¥')
  })

  it('critère sur une donnée approfondie : décomptes et couverture', async () => {
    await openScreener()
    await addCriterion('returnOnEquity')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de ROE' }), '10')
    await waitFor(() => expect(screen.getByText(/valeurs retenues sur/)).toHaveTextContent(
      '10 valeurs retenues sur 30 · 15 écartées faute de données'))
    expect(screen.getByText(/Données approfondies à jour/)).toHaveTextContent('Données approfondies à jour pour 480 valeurs sur 542')
  })

  it('formats et crans repris du Dashboard', async () => {
    await openScreener()
    const sap = rows()[0].querySelectorAll('td:not(.pick)')
    expect(sap[1]).toHaveTextContent('Europe')
    expect(sap[3]).toHaveTextContent('1,21 T€')
    expect(sap[4]).toHaveTextContent('5,0')
    expect(sap[4]).toHaveClass('tone-very-good') // PER sous 12
    expect(sap[8]).toHaveTextContent('Buy')
    expect(sap[9]).toHaveTextContent('+10,0 %')
  })

  it('« Afficher 20 de plus »', async () => {
    const fetchMock = await openScreener()
    expect(screen.getByText('20 sur 30')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Afficher 20 de plus' }))
    await waitFor(() => expect(rows()).toHaveLength(30))
    expect(lastBody(fetchMock).limit).toBe(40)
  })
})

describe('aller-retour avec une valeur', () => {
  it('« ← Screener » ramène au Screener avec ses critères et son tri', async () => {
    const fetchMock = await openScreener()
    await addCriterion('pe')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Maximum de PER' }), '20')
    await addCriterion('returnOnEquity')
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de ROE' }), '0')
    await userEvent.click(within(table()).getByRole('button', { name: 'PER' }))
    await waitFor(() => expect(lastBody(fetchMock)).toMatchObject({ sort: 'pe', order: 'asc' }))
    await waitFor(() => expect(within(table()).getByRole('link', { name: /SAP SE/ })).toBeInTheDocument())

    await userEvent.click(within(table()).getByRole('link', { name: /SAP SE/ }))
    const back = await screen.findByRole('link', { name: '← Screener' })
    expect(back).toHaveAttribute('href', '/screener')
    await userEvent.click(back)

    await waitFor(() => expect(table()).not.toBeNull())
    expect(within(builder()).getByRole('textbox', { name: 'Maximum de PER' })).toHaveValue('20')
    expect(within(builder()).getByRole('textbox', { name: 'Minimum de ROE' })).toHaveValue('0')
    expect(within(table()).getByRole('columnheader', { name: /PER/ })).toHaveAttribute('aria-sort', 'ascending')
    await waitFor(() => expect(lastBody(fetchMock)).toMatchObject({ sort: 'pe', order: 'asc', criteria: [
      { kind: 'range', metric: 'pe', max: 20 }, { kind: 'range', metric: 'returnOnEquity', min: 0 },
    ] }))
  })

  it('lien vers la page de la valeur', async () => {
    await openScreener()
    expect(within(rows()[0]).getByRole('link', { name: /SAP SE/ })).toHaveAttribute('href', '/valeur/SAP.DE')
  })
})
