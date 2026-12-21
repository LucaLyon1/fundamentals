/** Barre latérale et en-tête d'écran (spec app-shell). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ScreenHeader } from './ScreenHeader'
import { Sidebar } from './Sidebar'

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

const nav = () => screen.getByRole('navigation', { name: 'Navigation principale' })
const aside = () => nav().closest('aside')!
const current = () => within(nav()).getAllByRole('link').filter((l) => l.getAttribute('aria-current') === 'page')
  .map((l) => l.textContent)
const group = (name: string) => within(nav()).getByRole('list', { name })
const labels = (list: HTMLElement) => within(list).getAllByRole('link').map((l) => l.textContent)
const wide = (matches: boolean) => vi.stubGlobal('matchMedia', (query: string) => ({ matches, media: query }))

describe('barre latérale', () => {
  it('ouverture : trois groupes dans l’ordre, Dashboard courant', () => {
    render(<Sidebar current="table" indexLabel="S&P 100" />)
    expect(labels(group('Indice · S&P 100'))).toEqual(['Dashboard', 'Secteurs', 'Calendrier corporate'])
    expect(labels(group('Tous marchés'))).toEqual(['Screener', 'Macro', 'News'])
    expect(labels(group('Produits'))).toEqual(['Structuration'])
    expect(current()).toEqual(['Dashboard'])
    expect(within(aside()).getByText('Fundamentals')).toBeInTheDocument()
  })

  it('changement d’indice : le titre du premier groupe nomme le nouvel indice', () => {
    const { rerender } = render(<Sidebar current="table" indexLabel="S&P 100" />)
    rerender(<Sidebar current="table" indexLabel="Euro Stoxx 50" />)
    expect(group('Indice · Euro Stoxx 50')).toBeInTheDocument()
  })

  it('entrée courante : une seule, liens vers les URL des onglets', () => {
    render(<Sidebar current="screener" indexLabel="S&P 100" />)
    expect(current()).toEqual(['Screener'])
    expect(within(nav()).getByRole('link', { name: 'Calendrier corporate' })).toHaveAttribute('href', '/calendrier')
  })

  it('page d’une valeur : aucune entrée courante', () => {
    render(<Sidebar current={null} indexLabel="S&P 100" />)
    expect(current()).toEqual([])
  })

  it('replier : rail d’icônes, bouton « Déplier la barre », choix enregistré', async () => {
    render(<Sidebar current="table" indexLabel="S&P 100" />)
    expect(aside()).not.toHaveClass('is-collapsed')
    await userEvent.click(screen.getByRole('button', { name: 'Replier la barre' }))
    expect(aside()).toHaveClass('is-collapsed')
    expect(screen.getByRole('button', { name: 'Déplier la barre' })).toBeInTheDocument()
    expect(localStorage.getItem('sidebar')).toBe('collapsed')
    await userEvent.click(screen.getByRole('button', { name: 'Déplier la barre' }))
    expect(localStorage.getItem('sidebar')).toBe('expanded')
  })

  it('choix gardé : repliée au rechargement, même dans une fenêtre large', () => {
    wide(true)
    localStorage.setItem('sidebar', 'collapsed')
    render(<Sidebar current="table" indexLabel="S&P 100" />)
    expect(aside()).toHaveClass('is-collapsed')
  })

  it('fenêtre étroite : repliée par défaut sous 1 100 px, dépliée au-delà', () => {
    wide(false)
    const { unmount } = render(<Sidebar current="table" indexLabel="S&P 100" />)
    expect(aside()).toHaveClass('is-collapsed')
    unmount()
    wide(true)
    render(<Sidebar current="table" indexLabel="S&P 100" />)
    expect(aside()).not.toHaveClass('is-collapsed')
  })

  it('entrée repliée au clavier : focus et nom accessible gardés, libellé rendu pour l’infobulle', async () => {
    localStorage.setItem('sidebar', 'collapsed')
    render(<Sidebar current="table" indexLabel="S&P 100" />)
    const screener = within(nav()).getByRole('link', { name: 'Screener' })
    for (let i = 0; i < 4; i++) await userEvent.tab()
    expect(screener).toHaveFocus()
    expect(screener.querySelector('.sidebar-label')).toHaveTextContent('Screener')
  })
})

describe('en-tête d’écran', () => {
  it('onglet d’indice : le titre nomme l’indice', () => {
    render(<ScreenHeader route="sectors" index="FTSE 100" />)
    expect(screen.getByRole('heading', { level: 1, name: 'Secteurs · FTSE 100' })).toBeInTheDocument()
  })

  it.each([
    ['table', 'Dashboard', 'Les valeurs de l’indice : leurs fondamentaux, l’avis des analystes et leur risque.'],
    ['sectors', 'Secteurs', 'L’indice secteur par secteur.'],
    ['calendar', 'Calendrier corporate', 'Les publications de résultats et les détachements de dividende à venir.'],
    ['screener', 'Screener', 'Cherchez des sous-jacents parmi les valeurs des trois marchés.'],
    ['macro', 'Macro', 'Valorisation, cycle et stress du marché.'],
    ['news', 'News', 'L’actualité financière, classée par importance.'],
    ['structuring', 'Structuration', 'Composez un produit, diagnostiquez-le, simulez-le, puis générez le rapport client.'],
  ] as const)('phrase de %s', (route, title, phrase) => {
    render(<ScreenHeader route={route} />)
    expect(screen.getByRole('heading', { level: 1, name: title })).toBeInTheDocument()
    expect(screen.getByText(phrase)).toBeInTheDocument()
  })
})
