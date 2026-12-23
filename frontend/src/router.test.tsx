import { act, fireEvent, render, renderHook, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Link } from './components/Link'
import { isIndexTab, isTab, navigate, parseRoute, stockPath, STRUCTURING_TABS, TABS, useRoute } from './router'

afterEach(() => window.history.replaceState(null, '', '/'))

describe('routeur', () => {
  it('lit les chemins des deux écrans', () => {
    expect(parseRoute('/')).toEqual({ name: 'table' })
    expect(parseRoute('/valeur/HSBA.L')).toEqual({ name: 'stock', ticker: 'HSBA.L' })
    expect(parseRoute('/valeur/BRK-B/')).toEqual({ name: 'stock', ticker: 'BRK-B' })
    expect(parseRoute('/valeur/7203.T')).toEqual({ name: 'stock', ticker: '7203.T' })
    expect(parseRoute('/autre')).toEqual({ name: 'table' })
  })

  it('lit le chemin de l’onglet Secteurs', () => {
    expect(parseRoute('/secteurs')).toEqual({ name: 'sectors' })
    expect(parseRoute('/secteurs/')).toEqual({ name: 'sectors' })
    expect(parseRoute('/secteurs/x')).toEqual({ name: 'table' })
    expect(parseRoute('/calendrier')).toEqual({ name: 'calendar' })
    expect(parseRoute('/calendrier/')).toEqual({ name: 'calendar' })
    expect(parseRoute('/inconnu')).toEqual({ name: 'table' })
  })

  it('distingue les onglets d’un indice de la page d’une valeur', () => {
    expect(isIndexTab({ name: 'table' })).toBe(true)
    expect(isIndexTab({ name: 'sectors' })).toBe(true)
    expect(isIndexTab({ name: 'calendar' })).toBe(true)
    expect(isIndexTab({ name: 'stock', ticker: 'AAPL' })).toBe(false)
  })

  it('le Screener est un onglet, mais pas un onglet de l’indice', () => {
    expect(parseRoute('/screener')).toEqual({ name: 'screener' })
    expect(parseRoute('/screener/')).toEqual({ name: 'screener' })
    expect(isTab({ name: 'screener' })).toBe(true)
    expect(isIndexTab({ name: 'screener' })).toBe(false)
    expect(isTab({ name: 'table' })).toBe(true)
    expect(isTab({ name: 'stock', ticker: 'AAPL' })).toBe(false)
  })

  it('Macro est un onglet, mais pas un onglet de l’indice', () => {
    expect(parseRoute('/macro')).toEqual({ name: 'macro' })
    expect(parseRoute('/macro/')).toEqual({ name: 'macro' })
    expect(parseRoute('/macro/x')).toEqual({ name: 'table' })
    expect(isTab({ name: 'macro' })).toBe(true)
    expect(isIndexTab({ name: 'macro' })).toBe(false)
  })

  it('News is a global tab, not an index tab', () => {
    expect(parseRoute('/news')).toEqual({ name: 'news' })
    expect(parseRoute('/news/')).toEqual({ name: 'news' })
    expect(parseRoute('/news/x')).toEqual({ name: 'table' })
    expect(isTab({ name: 'news' })).toBe(true)
    expect(isIndexTab({ name: 'news' })).toBe(false)
  })

  it('Terminal en pause : /terminal mène au Dashboard, comme tout chemin inconnu', () => {
    expect(parseRoute('/terminal')).toEqual({ name: 'table' })
    expect(parseRoute('/terminal/')).toEqual({ name: 'table' })
    expect(TABS.map((t) => t.label)).toEqual(['Dashboard', 'Secteurs', 'Calendrier corporate', 'Screener', 'Macro', 'News', 'Structuration'])
  })

  it('barre latérale : onglets groupés par ce dont ils dépendent (spec app-shell)', () => {
    expect(TABS.map((t) => t.group)).toEqual(['index', 'index', 'index', 'markets', 'markets', 'markets', 'products'])
  })

  it('Structuration : sous-onglet Produit par défaut, sous-onglet inconnu ramené à Produit', () => {
    // Scénarios « Ouverture de l'onglet » et « Sous-onglet inconnu ».
    expect(parseRoute('/structuration')).toEqual({ name: 'structuring', sub: 'product' })
    expect(parseRoute('/structuration/')).toEqual({ name: 'structuring', sub: 'product' })
    expect(parseRoute('/structuration/inconnu')).toEqual({ name: 'structuring', sub: 'product' })
    // Sous-onglets Diagnostic et Monte Carlo (specs product-diagnosis, product-monte-carlo).
    expect(parseRoute('/structuration/diagnostic')).toEqual({ name: 'structuring', sub: 'diagnosis' })
    expect(parseRoute('/structuration/monte-carlo/')).toEqual({ name: 'structuring', sub: 'monte-carlo' })
    expect(parseRoute('/structuration/comparaison')).toEqual({ name: 'structuring', sub: 'comparison' })
    expect(STRUCTURING_TABS.map((t) => t.label)).toEqual(['Produit', 'Optimisation', 'Diagnostic', 'Monte Carlo', 'Backtest', 'Comparaison'])
    expect(isIndexTab({ name: 'structuring', sub: 'product' })).toBe(false)
    expect(TABS.at(-1)).toMatchObject({ route: 'structuring', path: '/structuration', label: 'Structuration' })
  })

  it('encode le ticker dans le chemin', () => {
    expect(stockPath('AAPL')).toBe('/valeur/AAPL')
    expect(parseRoute(stockPath('A/B'))).toEqual({ name: 'stock', ticker: 'A/B' })
  })

  it('suit navigate() et le bouton retour (popstate)', () => {
    const { result } = renderHook(() => useRoute())
    expect(result.current).toEqual({ name: 'table' })
    act(() => navigate('/valeur/AAPL'))
    expect(result.current).toEqual({ name: 'stock', ticker: 'AAPL' })
    act(() => {
      window.history.replaceState(null, '', '/')
      window.dispatchEvent(new PopStateEvent('popstate'))
    })
    expect(result.current).toEqual({ name: 'table' })
  })

  it('clic simple : navigation interne', () => {
    render(<Link to="/valeur/AAPL">Apple</Link>)
    const link = screen.getByRole('link', { name: 'Apple' })
    expect(link).toHaveAttribute('href', '/valeur/AAPL')
    const notPrevented = fireEvent.click(link, { button: 0 })
    expect(notPrevented).toBe(false) // preventDefault : pas de rechargement
    expect(window.location.pathname).toBe('/valeur/AAPL')
  })

  it('clic avec Ctrl : comportement natif (nouvel onglet), pas de navigation interne', () => {
    render(<Link to="/valeur/AAPL">Apple</Link>)
    const notPrevented = fireEvent.click(screen.getByRole('link', { name: 'Apple' }), { button: 0, ctrlKey: true })
    expect(notPrevented).toBe(true)
    expect(window.location.pathname).toBe('/')
  })
})
