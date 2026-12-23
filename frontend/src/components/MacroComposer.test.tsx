/** Vue macro composée (spec macro-composer). */
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Macro, MacroViewResult } from '../api'
import fixture from '../__fixtures__/macro.json'
import { mockApi } from '../test-utils'
import { MacroPage } from './MacroPage'

const MACRO = fixture as Macro
const board = () => document.querySelector<HTMLElement>('.macro-board')!
const cards = () => [...board().querySelectorAll('.macro-card')].map((c) =>
  c.querySelector('article')?.getAttribute('data-series') ?? c.querySelector('h4')!.textContent)

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('onglet Macro : ma vue', () => {
  it('part du tableau de bord, ajoute et retire des cartes, et garde la vue', async () => {
    const user = userEvent.setup()
    const { unmount } = render(<MacroPage data={MACRO} />)
    await user.click(screen.getByRole('button', { name: 'Ma vue' }))
    expect(cards()).toEqual(['cape', 'tobin-q', 'Courbe des taux américains', 'hy-spread'])
    await user.selectOptions(screen.getByRole('combobox', { name: 'Ajouter une carte' }), 'us-cpi')
    await user.click(screen.getByRole('button', { name: 'Retirer Q de Tobin' }))
    expect(cards()).toEqual(['cape', 'Courbe des taux américains', 'hy-spread', 'us-cpi'])
    // Une carte affichée ne se propose plus à l'ajout.
    expect(screen.queryByRole('option', { name: 'CPI' })).toBeNull()
    unmount()
    render(<MacroPage data={MACRO} />)
    expect(screen.getByRole('button', { name: 'Ma vue' })).toHaveAttribute('aria-pressed', 'true')
    expect(cards()).toEqual(['cape', 'Courbe des taux américains', 'hy-spread', 'us-cpi'])
  })

  it('compose la vue d’une phrase', async () => {
    const answer: MacroViewResult = {
      available: true, reason: null, understood: 'Inflation américaine.', cards: ['us-cpi', 'us-core-pce', 'us10y-breakeven'],
      unsupported: ['sondages d’entreprises'],
    }
    const fetchMock = mockApi({ '/api/macro/view': answer })
    const user = userEvent.setup()
    render(<MacroPage data={MACRO} />)
    await user.click(screen.getByRole('button', { name: 'Ma vue' }))
    await user.type(screen.getByRole('textbox', { name: 'Décrire votre vue' }), 'suivre l’inflation')
    await user.click(screen.getByRole('button', { name: 'Composer' }))
    expect(await screen.findByText('Inflation américaine.')).toBeInTheDocument()
    expect(screen.getByText('sondages d’entreprises', { exact: false })).toBeInTheDocument()
    expect(cards()).toEqual(['us-cpi', 'us-core-pce', 'us10y-breakeven'])
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]!.body))).toEqual({ text: 'suivre l’inflation' })
  })

  it('agent indisponible : la vue ne change pas', async () => {
    mockApi({ '/api/macro/view': { available: false, reason: 'clé API Anthropic absente', understood: null, cards: [], unsupported: [] } })
    const user = userEvent.setup()
    render(<MacroPage data={MACRO} />)
    await user.click(screen.getByRole('button', { name: 'Ma vue' }))
    await user.type(screen.getByRole('textbox', { name: 'Décrire votre vue' }), 'taux')
    await user.click(screen.getByRole('button', { name: 'Composer' }))
    expect(await screen.findByText('Agent IA indisponible : clé API Anthropic absente')).toBeInTheDocument()
    expect(cards()).toHaveLength(4)
  })
})
