/** Menu « Screens » dans l'onglet Screener (spec screener-presets). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { LIMIT_ERROR, NAME_ERROR, STORAGE_KEY, type SavedScreen } from './screens'
import { MARKETS, mockApi, screenerBodies, screenerStock, serveScreener } from './test-utils'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

const STOCKS = Array.from({ length: 30 }, (_, i) => screenerStock({
  ticker: `S${i}`, name: `Société ${i}`, marketCapEur: 1e11 - i * 1e9, pe: 5 + i, returnOnEquity: 10 + i,
}))

function stored(screens: Partial<SavedScreen>[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({
    version: 1,
    screens: screens.map((s, i) => ({
      id: `id-${i}`, name: `Screen ${i}`, match: 'all', sort: 'marketCapEur', order: 'desc',
      savedAt: `2026-11-${String(10 + i).padStart(2, '0')}T10:00:00Z`, criteria: [{ kind: 'range', metric: 'pe', max: 12 }], ...s,
    })),
  }))
}

function openApp() {
  window.history.replaceState(null, '', '/screener')
  const fetchMock = mockApi({ '/api/markets': MARKETS, '/api/screener': serveScreener(STOCKS) })
  const view = render(<App />)
  return { fetchMock, view }
}

async function ready() {
  const ctx = openApp()
  await waitFor(() => expect(document.querySelector('table.screener-table')).not.toBeNull())
  return ctx
}

const builder = () => screen.getByRole('region', { name: 'Critères' })
const panel = () => screen.getByRole('group', { name: 'Screens' })
const lastBody = (fetchMock: ReturnType<typeof mockApi>) => screenerBodies(fetchMock).at(-1)!
const indicators = () => within(builder()).queryAllByRole('combobox', { name: 'Indicateur' }).map((s) => (s as HTMLSelectElement).value)
const currentName = () => document.querySelector('.screen-current')?.textContent ?? null
const savedNames = () => {
  const section = [...panel().querySelectorAll('.screens-list')][1]
  return section ? [...section.querySelectorAll('.screen-open .screen-name')].map((n) => n.textContent) : []
}

async function openMenu() {
  await userEvent.click(screen.getByRole('button', { name: /^Screens/ }))
}

async function choose(name: string) {
  await openMenu()
  await userEvent.click(within(panel()).getByRole('button', { name: new RegExp(`^${name.replace(/[()]/g, '\\$&')}`) }))
}

async function saveAs(name: string) {
  await openMenu()
  await userEvent.click(within(panel()).getByRole('button', { name: 'Enregistrer le screen actuel' }))
  if (name) await userEvent.type(within(panel()).getByRole('textbox', { name: 'Nom du screen' }), name)
  await userEvent.click(within(panel()).getByRole('button', { name: 'Enregistrer' }))
}

describe('menu Screens', () => {
  it('ouverture du menu : six prédéfinis, aucun screen enregistré', async () => {
    await ready()
    await openMenu()
    expect(within(panel()).getByText('Prédéfinis')).toBeInTheDocument()
    expect([...panel().querySelectorAll('.screens-list')][0].querySelectorAll('li')).toHaveLength(6)
    expect(within(panel()).getByText('Aucun screen enregistré')).toBeInTheDocument()
    expect(within(panel()).getByText('Enregistrés dans ce navigateur')).toBeInTheDocument()
  })

  it('ouverture du screen Value : trois critères, requête envoyée', async () => {
    const { fetchMock } = await ready()
    await choose('Value')
    expect(indicators()).toEqual(['pe', 'priceToBook', 'dividendYield'])
    expect(within(builder()).getByRole('textbox', { name: 'Minimum de PER' })).toHaveValue('0')
    expect(within(builder()).getByRole('textbox', { name: 'Maximum de PER' })).toHaveValue('15')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([
      { kind: 'range', metric: 'pe', min: 0, max: 15 }, { kind: 'range', metric: 'priceToBook', max: 2 },
      { kind: 'range', metric: 'dividendYield', min: 2 },
    ]))
    expect(currentName()).toBe('Value')
  })

  it('screen Rendement', async () => {
    const { fetchMock } = await ready()
    await choose('Rendement')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([
      { kind: 'range', metric: 'dividendYield', min: 4 }, { kind: 'range', metric: 'debtToEquity', max: 1.5 },
      { kind: 'range', metric: 'beta', max: 1 },
    ]))
    expect(lastBody(fetchMock)).toMatchObject({ match: 'all', sort: 'marketCapEur', order: 'desc' })
  })

  it('screen Plébiscitées', async () => {
    const { fetchMock } = await ready()
    await choose('Plébiscitées')
    await waitFor(() => expect(lastBody(fetchMock).criteria).toEqual([
      { kind: 'list', field: 'consensus', values: ['buy', 'strong_buy'] },
      { kind: 'range', metric: 'upsidePct', min: 15 }, { kind: 'range', metric: 'analystCount', min: 10 },
    ]))
  })

  it('ouvrir un screen remplace aussi la combinaison et le tri, et revient à 20 lignes', async () => {
    const { fetchMock } = await ready()
    await userEvent.click(within(builder()).getByRole('button', { name: 'Au moins une' }))
    await userEvent.click(screen.getByRole('button', { name: 'Afficher 20 de plus' }))
    await waitFor(() => expect(lastBody(fetchMock).limit).toBe(40))
    await choose('Momentum')
    await waitFor(() => expect(lastBody(fetchMock)).toMatchObject({ match: 'all', sort: 'marketCapEur', limit: 20 }))
  })

  it('screen modifié, puis revenu à l’identique', async () => {
    await ready()
    await choose('Qualité')
    const roe = within(builder()).getByRole('textbox', { name: 'Minimum de ROE' })
    await userEvent.clear(roe)
    await userEvent.type(roe, '20')
    expect(currentName()).toBe('Qualité · modifié')
    await userEvent.clear(roe)
    await userEvent.type(roe, '15')
    expect(currentName()).toBe('Qualité')
  })
})

describe('screens enregistrés', () => {
  it('nouveau screen : en tête de « Mes screens », screen ouvert, toujours là après rechargement', async () => {
    const { view } = await ready()
    await choose('Value')
    await saveAs('Banques européennes')
    expect(currentName()).toBe('Banques européennes')
    await openMenu()
    expect(savedNames()).toEqual(['Banques européennes'])

    view.unmount() // rechargement : nouveau rendu avec le même localStorage
    await ready()
    await openMenu()
    expect(savedNames()).toEqual(['Banques européennes'])
    await userEvent.click(within(panel()).getByRole('button', { name: 'Banques européennes' }))
    expect(indicators()).toEqual(['pe', 'priceToBook', 'dividendYield'])
  })

  it('nom déjà pris : confirmation avant de remplacer', async () => {
    stored([{ name: 'Banques européennes' }])
    await ready()
    await choose('Qualité')
    await saveAs('Banques européennes')
    expect(within(panel()).getByText('Remplacer le screen « Banques européennes » ?')).toBeInTheDocument()
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).screens[0].criteria).toHaveLength(1) // pas encore remplacé
    await userEvent.click(within(panel()).getByRole('button', { name: 'Confirmer' }))
    const screens = JSON.parse(localStorage.getItem(STORAGE_KEY)!).screens as SavedScreen[]
    expect(screens).toHaveLength(1)
    expect(screens[0]).toMatchObject({ id: 'id-0', name: 'Banques européennes' })
    expect(screens[0].criteria).toHaveLength(3)
  })

  it('limite atteinte : 50 screens au plus', async () => {
    stored(Array.from({ length: 50 }, () => ({})))
    await ready()
    await saveAs('Un de plus')
    expect(within(panel()).getByRole('alert')).toHaveTextContent(LIMIT_ERROR)
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).screens).toHaveLength(50)
  })

  it('nom vide ou de plus de 60 caractères refusé', async () => {
    await ready()
    await saveAs('   ')
    expect(within(panel()).getByRole('alert')).toHaveTextContent(NAME_ERROR)
    await userEvent.clear(within(panel()).getByRole('textbox', { name: 'Nom du screen' }))
    await userEvent.type(within(panel()).getByRole('textbox', { name: 'Nom du screen' }), 'x'.repeat(61))
    await userEvent.click(within(panel()).getByRole('button', { name: 'Enregistrer' }))
    expect(within(panel()).getByRole('alert')).toHaveTextContent(NAME_ERROR)
    expect(localStorage.getItem(STORAGE_KEY)).toBeNull()
  })

  it('mise à jour d’un screen enregistré et modifié', async () => {
    stored([{ name: 'Banques européennes' }])
    await ready()
    await choose('Banques européennes')
    await userEvent.click(within(builder()).getByRole('button', { name: '+ Ajouter un critère' }))
    await userEvent.type(within(builder()).getByRole('textbox', { name: 'Minimum de Capitalisation (€)' }), '50')
    expect(currentName()).toBe('Banques européennes · modifié')
    await openMenu()
    await userEvent.click(within(panel()).getByRole('button', { name: 'Mettre à jour « Banques européennes »' }))
    expect(currentName()).toBe('Banques européennes')
    const [saved] = JSON.parse(localStorage.getItem(STORAGE_KEY)!).screens as SavedScreen[]
    expect(saved.criteria).toEqual([{ kind: 'range', metric: 'pe', max: 12 }, { kind: 'range', metric: 'marketCapEur', min: 50e9 }])
  })

  it('« Mettre à jour » n’apparaît pas pour un prédéfini ni sans modification', async () => {
    stored([{ name: 'Banques européennes' }])
    await ready()
    await choose('Banques européennes')
    await openMenu()
    expect(within(panel()).queryByRole('button', { name: /^Mettre à jour/ })).not.toBeInTheDocument()
  })

  it('renommage', async () => {
    stored([{ name: 'Banques européennes' }])
    await ready()
    await choose('Banques européennes')
    await openMenu()
    await userEvent.click(within(panel()).getByRole('button', { name: 'Renommer « Banques européennes »' }))
    const input = within(panel()).getByRole('textbox', { name: 'Nouveau nom de « Banques européennes »' })
    await userEvent.clear(input)
    await userEvent.type(input, 'Banques zone euro{Enter}')
    expect(savedNames()).toEqual(['Banques zone euro'])
    expect(currentName()).toBe('Banques zone euro')
  })

  it('suppression avec confirmation : le screen ouvert garde ses critères, sans nom', async () => {
    stored([{ name: 'Banques européennes' }])
    const { view } = await ready()
    await choose('Banques européennes')
    await openMenu()
    await userEvent.click(within(panel()).getByRole('button', { name: 'Supprimer « Banques européennes »' }))
    expect(within(panel()).getByText('Supprimer « Banques européennes » ?')).toBeInTheDocument()
    await userEvent.click(within(panel()).getByRole('button', { name: 'Confirmer' }))
    expect(within(panel()).getByText('Aucun screen enregistré')).toBeInTheDocument()
    expect(currentName()).toBeNull()
    expect(indicators()).toEqual(['pe'])

    view.unmount()
    await ready()
    await openMenu()
    expect(within(panel()).getByText('Aucun screen enregistré')).toBeInTheDocument()
  })

  it('les prédéfinis ne se renomment ni ne se suppriment', async () => {
    await ready()
    await openMenu()
    expect(within(panel()).queryByRole('button', { name: /^(Renommer|Supprimer) « Value »/ })).not.toBeInTheDocument()
  })

  it('du plus récent au plus ancien', async () => {
    stored([{ name: 'Ancien' }, { name: 'Récent' }])
    await ready()
    await openMenu()
    expect(savedNames()).toEqual(['Récent', 'Ancien'])
  })
})

describe('robustesse', () => {
  it('données corrompues : le Screener s’affiche, « Mes screens » est vide', async () => {
    localStorage.setItem(STORAGE_KEY, 'pas du json')
    await ready()
    await openMenu()
    expect(within(panel()).getByText('Aucun screen enregistré')).toBeInTheDocument()
  })

  it('indicateur disparu : les autres critères s’ouvrent, avec un avertissement', async () => {
    stored([{ name: 'Ancien format', criteria: [{ kind: 'range', metric: 'pe', max: 12 }, { kind: 'range', metric: 'ebitdaMargin', min: 10 } as never] }])
    await ready()
    await choose('Ancien format')
    expect(indicators()).toEqual(['pe'])
    expect(screen.getByText('1 critère ignoré : indicateur indisponible')).toBeInTheDocument()
  })

  it('stockage indisponible : message, sans casser l’écran', async () => {
    await ready()
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new DOMException('quota', 'QuotaExceededError') })
    await saveAs('Essai')
    await openMenu()
    expect(within(panel()).getByText('Enregistrement impossible dans ce navigateur')).toBeInTheDocument()
    expect(document.querySelector('table.screener-table')).not.toBeNull()
  })
})
