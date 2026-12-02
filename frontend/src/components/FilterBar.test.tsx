import { act, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { NO_FILTERS, type Filters, type Sector } from '../api'
import { FilterBar, SEARCH_DEBOUNCE_MS } from './FilterBar'
import { menuSummary } from '../format'

const SECTORS: Sector[] = [
  { name: 'Energy', count: 3 }, { name: 'Healthcare', count: 15 }, { name: 'Technology', count: 25 },
]

/** Harnais : tient l'état des filtres comme `App`, et expose chaque valeur remontée. */
function setup(initial: Filters = NO_FILTERS, props: { sectors?: Sector[]; matchCount?: number; total?: number } = {}) {
  const seen: Filters[] = []
  function Harness() {
    const [filters, setFilters] = useState(initial)
    seen.push(filters)
    return (
      <>
        <FilterBar filters={filters} onChange={setFilters} sectors={props.sectors ?? SECTORS}
          matchCount={props.matchCount ?? 101} total={props.total ?? 101} />
        <p>Ailleurs dans la page</p>
      </>
    )
  }
  const view = render(<Harness />)
  return { ...view, current: () => seen.at(-1)! }
}

const search = () => screen.getByRole('searchbox', { name: 'Rechercher une société ou un ticker' }) as HTMLInputElement
const trigger = (name: RegExp) => screen.getByRole('button', { name })
// Un panneau fermé est `hidden` : son nom accessible est vide, on le trouve donc par son attribut.
const panel = (name: string) => document.querySelector(`[role="group"][aria-label="${name}"]`) as HTMLElement
const isOpen = (name: string) => !panel(name).hidden
const option = (menu: string, name: RegExp) => within(panel(menu)).getByLabelText(name) as HTMLInputElement

afterEach(() => vi.useRealTimers())

describe('menuSummary', () => {
  it('aucun choix, un choix, plusieurs choix', () => {
    expect(menuSummary('Secteur', [])).toBe('Secteur')
    expect(menuSummary('Secteur', ['Energy'])).toBe('Secteur : Energy')
    expect(menuSummary('Consensus', ['Strong Buy', 'Buy'])).toBe('Consensus · 2')
  })
})

describe('FilterBar : recherche', () => {
  it('saisie : la recherche remonte 300 ms après la dernière frappe', () => {
    vi.useFakeTimers()
    const { current } = setup()
    expect(search().placeholder).toBe('Rechercher une société ou un ticker')
    fireEvent.change(search(), { target: { value: 'n' } })
    act(() => vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS - 1))
    fireEvent.change(search(), { target: { value: 'nvi' } }) // nouvelle frappe : le délai repart
    act(() => vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS - 1))
    expect(current().q).toBe('')
    act(() => vi.advanceTimersByTime(1))
    expect(current().q).toBe('nvi')
  })

  it('Échap vide le champ et la recherche', async () => {
    const user = userEvent.setup()
    const { current } = setup({ ...NO_FILTERS, q: 'nvi' })
    expect(search().value).toBe('nvi')
    await user.type(search(), '{Escape}')
    expect(search().value).toBe('')
    expect(current().q).toBe('')
  })

  it('un choix pendant la saisie n’est pas écrasé par la recherche différée', () => {
    vi.useFakeTimers()
    const { current } = setup()
    fireEvent.change(search(), { target: { value: 'a' } })
    fireEvent.click(option('Secteur', /^Energy/))
    act(() => vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS))
    expect(current()).toMatchObject({ q: 'a', sectors: ['Energy'] })
  })
})

describe('FilterBar : menus déroulants', () => {
  it('ouverture : le panneau s’ouvre et le bouton est développé', async () => {
    const user = userEvent.setup()
    setup()
    expect(trigger(/^Secteur/)).toHaveAttribute('aria-expanded', 'false')
    expect(isOpen('Secteur')).toBe(false)
    await user.click(trigger(/^Secteur/))
    expect(trigger(/^Secteur/)).toHaveAttribute('aria-expanded', 'true')
    expect(isOpen('Secteur')).toBe(true)
    await user.click(trigger(/^Secteur/)) // second clic : fermeture
    expect(isOpen('Secteur')).toBe(false)
  })

  it('plusieurs choix sans refermer, et résumé sur le bouton', async () => {
    const user = userEvent.setup()
    const { current } = setup()
    await user.click(trigger(/^Consensus/))
    await user.click(option('Consensus', /^Strong Buy/))
    await user.click(option('Consensus', /^Buy/))
    expect(isOpen('Consensus')).toBe(true)
    expect(option('Consensus', /^Strong Buy/)).toBeChecked()
    expect(option('Consensus', /^Buy/)).toBeChecked()
    expect(current().consensus).toEqual(['strong_buy', 'buy'])
    expect(trigger(/^Consensus/)).toHaveTextContent('Consensus · 2')
    expect(trigger(/^Consensus/).className).toContain('is-on')
  })

  it('libellés du consensus dans l’ordre, en pastille colorée', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(trigger(/^Consensus/))
    const pills = [...panel('Consensus').querySelectorAll('.cons-pill')]
    expect(pills.map((p) => p.textContent)).toEqual(['Strong Buy', 'Buy', 'Hold', 'Sell', 'Strong Sell'])
    expect(pills[1].className).toContain('cons-buy')
  })

  it('Échap ferme le panneau et rend le focus au bouton', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(trigger(/^Secteur/))
    await user.click(option('Secteur', /^Energy/))
    await user.keyboard('{Escape}')
    expect(isOpen('Secteur')).toBe(false)
    expect(trigger(/^Secteur/)).toHaveFocus()
  })

  it('un clic en dehors ferme le panneau', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(trigger(/^Secteur/))
    await user.click(screen.getByText('Ailleurs dans la page'))
    expect(isOpen('Secteur')).toBe(false)
  })

  it('un seul menu ouvert à la fois', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(trigger(/^Secteur/))
    await user.click(trigger(/^Consensus/))
    expect(isOpen('Secteur')).toBe(false)
    expect(isOpen('Consensus')).toBe(true)
  })

  it('accessibilité : un choix coché est annoncé comme case cochée', async () => {
    const user = userEvent.setup()
    setup({ ...NO_FILTERS, consensus: ['buy'] })
    await user.click(trigger(/^Consensus/))
    expect(screen.getByRole('checkbox', { name: 'Buy' })).toBeChecked()
  })

  it('Potentiel : « Positif » active le filtre et le résumé', async () => {
    const user = userEvent.setup()
    const { current } = setup()
    expect(trigger(/^Potentiel/)).toHaveTextContent(/^Potentiel▾?$/)
    await user.click(trigger(/^Potentiel/))
    expect(screen.getByRole('radio', { name: 'Tous' })).toBeChecked()
    await user.click(screen.getByRole('radio', { name: 'Positif' }))
    expect(current().positiveUpside).toBe(true)
    expect(trigger(/^Potentiel/)).toHaveTextContent('Potentiel : positif')
  })

  it('Secteur : un choix, avec son décompte, résumé « Secteur : Energy »', async () => {
    const user = userEvent.setup()
    const { current } = setup()
    await user.click(trigger(/^Secteur/))
    expect(option('Secteur', /^Energy/).closest('label')).toHaveTextContent('Energy 3')
    await user.click(option('Secteur', /^Energy/))
    expect(current().sectors).toEqual(['Energy'])
    expect(trigger(/^Secteur/)).toHaveTextContent('Secteur : Energy')
  })

  it('secteur absent du nouvel indice : toujours proposé, coché, avec 0', () => {
    setup({ ...NO_FILTERS, sectors: ['Utilities'] })
    expect(option('Secteur', /^Utilities/)).toBeChecked()
    expect(option('Secteur', /^Utilities/).closest('label')).toHaveTextContent('Utilities 0')
  })
})

describe('FilterBar : décompte et effacement', () => {
  it('filtre actif : décompte et bouton « Effacer les filtres »', () => {
    setup({ ...NO_FILTERS, sectors: ['Technology'] }, { matchCount: 12, total: 101 })
    expect(screen.getByText('12 valeurs sur 101')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Effacer les filtres' })).toBeInTheDocument()
  })

  it('sans filtre : pas de bouton « Effacer les filtres »', () => {
    setup()
    expect(screen.getByText('101 valeurs sur 101')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Effacer les filtres' })).toBeNull()
  })

  it('effacement : aucun filtre actif et champ vide', async () => {
    const user = userEvent.setup()
    const { current } = setup({ q: 'micro', sectors: ['Energy'], consensus: ['buy'], positiveUpside: true })
    await user.click(screen.getByRole('button', { name: 'Effacer les filtres' }))
    expect(current()).toEqual(NO_FILTERS)
    expect(search().value).toBe('')
    expect(trigger(/^Secteur/)).toHaveTextContent(/^Secteur▾?$/)
  })
})
