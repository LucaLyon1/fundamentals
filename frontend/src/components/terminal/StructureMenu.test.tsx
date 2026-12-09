/** Structuration depuis un tableau de valeurs (spec ai-terminal, « Sélection des valeurs d'un tableau » et
 * « Structuration depuis un tableau de valeurs »). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { dropScreenCard, fundamentalsCard, kpiCard } from '../../terminal-test-utils'
import type { DropScreenCard, TerminalCard } from '../../terminalTypes'
import { GenUIRenderer } from './GenUIRenderer'
import { structuringPrompt, TerminalActionsContext } from './structuring'

function renderWithTerminal(card: TerminalCard, running = false) {
  const submit = vi.fn()
  render(
    <TerminalActionsContext.Provider value={{ submit, running, cards: [] }}>
      <GenUIRenderer card={card} />
    </TerminalActionsContext.Provider>,
  )
  return submit
}

function screenOf(tickers: string[]): DropScreenCard {
  const base = dropScreenCard().rows[1]
  return dropScreenCard({ rows: tickers.map((ticker) => ({ ...base, ticker, name: `Société ${ticker}` })) })
}

const openMenu = () => userEvent.click(screen.getByRole('button', { name: /^Structurer/ }))
const choice = (name: string) => within(screen.getByRole('group', { name: 'Structurer les valeurs cochées' }))
  .getByRole('button', { name })

describe('phrase de structuration', () => {
  it('worst-of dès deux valeurs, valeur seule, panier équipondéré pour la note', () => {
    expect(structuringPrompt('autocall_phoenix', ['NKE', 'EL', 'PYPL']))
      .toBe('Structure-moi un Autocall Phoenix worst-of sur NKE, EL et PYPL')
    expect(structuringPrompt('barrier_reverse_convertible', ['TTE.PA']))
      .toBe('Structure-moi une reverse convertible à barrière sur TTE.PA')
    expect(structuringPrompt('capital_protected_note', ['AAPL', 'MSFT']))
      .toBe('Structure-moi une note à capital protégé sur un panier équipondéré de AAPL et MSFT')
  })
})

describe('tableau de valeurs dans le Terminal', () => {
  it('Phoenix sur trois valeurs cochées : demande dans l’ordre du tableau, puis sélection vidée', async () => {
    const submit = renderWithTerminal(screenOf(['NKE', 'EL', 'PYPL', 'INTC', 'BA']))
    // Cochées dans le désordre : la demande suit l'ordre du tableau.
    await userEvent.click(screen.getByRole('checkbox', { name: 'Cocher Société PYPL (PYPL)' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Cocher Société NKE (NKE)' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Cocher Société EL (EL)' }))
    expect(screen.getByRole('button', { name: 'Structurer (3)' })).toBeInTheDocument()
    await openMenu()
    expect(screen.getByText('3 valeurs cochées · worst-of, équipondéré pour la note')).toBeInTheDocument()
    await userEvent.click(choice('Autocall Phoenix'))
    expect(submit).toHaveBeenCalledWith('Structure-moi un Autocall Phoenix worst-of sur NKE, EL et PYPL')
    expect(screen.getByRole('button', { name: 'Structurer' })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.getAllByRole('checkbox').filter((c) => (c as HTMLInputElement).checked)).toHaveLength(0)
  })

  it('tout cocher, puis tout décocher', async () => {
    renderWithTerminal(screenOf(['NKE', 'EL', 'PYPL', 'INTC', 'BA']))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Tout cocher' }))
    expect(screen.getByRole('button', { name: 'Structurer (5)' })).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Tout cocher' })).toBeChecked()
    await userEvent.click(screen.getByRole('checkbox', { name: 'Tout cocher' }))
    expect(screen.getByRole('button', { name: 'Structurer' })).toBeInTheDocument()
  })

  it('dix valeurs au plus : les autres cases sont inactives', async () => {
    const tickers = Array.from({ length: 12 }, (_, i) => `T${i + 1}`)
    renderWithTerminal(screenOf(tickers))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Tout cocher' }))
    expect(screen.getByRole('button', { name: 'Structurer (10)' })).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Cocher Société T11 (T11)' })).toBeDisabled()
    expect(screen.getByRole('checkbox', { name: 'Cocher Société T12 (T12)' })).toBeDisabled()
    expect(screen.getByRole('checkbox', { name: 'Cocher Société T10 (T10)' })).toBeEnabled()
  })

  it('une valeur d’un tableau de fondamentaux : produit sur la valeur seule', async () => {
    const submit = renderWithTerminal(fundamentalsCard())
    await userEvent.click(screen.getByRole('checkbox', { name: 'Cocher Apple Inc. (AAPL)' }))
    await openMenu()
    expect(screen.getByText('1 valeur cochée · produit sur la valeur seule')).toBeInTheDocument()
    await userEvent.click(choice('Note à capital protégé'))
    expect(submit).toHaveBeenCalledWith('Structure-moi une note à capital protégé sur AAPL')
  })

  it('sans valeur cochée : consigne et choix inactifs', async () => {
    const submit = renderWithTerminal(screenOf(['NKE', 'EL']))
    await openMenu()
    expect(screen.getByText('Cochez de 1 à 10 valeurs du tableau')).toBeInTheDocument()
    expect(choice('Athena')).toBeDisabled()
    expect(submit).not.toHaveBeenCalled()
  })

  it('tour en cours : choix inactifs', async () => {
    renderWithTerminal(screenOf(['NKE', 'EL']), true)
    await userEvent.click(screen.getByRole('checkbox', { name: 'Cocher Société NKE (NKE)' }))
    await openMenu()
    expect(screen.getByText('Tour en cours…')).toBeInTheDocument()
    expect(choice('Autocall Phoenix')).toBeDisabled()
  })

  it('carte agrandie : ni cases ni menu dans la modale', async () => {
    renderWithTerminal(screenOf(['NKE', 'EL']))
    await userEvent.click(screen.getByRole('button', { name: /^Agrandir/ }))
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).queryByRole('checkbox')).toBeNull()
    expect(within(dialog).queryByRole('button', { name: /^Structurer/ })).toBeNull()
  })
})

describe('hors du Terminal', () => {
  it('sans contexte : ni cases ni menu', () => {
    render(<GenUIRenderer card={dropScreenCard()} />)
    expect(screen.queryByRole('checkbox')).toBeNull()
    expect(screen.queryByRole('button', { name: /^Structurer/ })).toBeNull()
  })

  it('les autres cartes n’ont pas de menu', () => {
    renderWithTerminal(kpiCard())
    expect(screen.queryByRole('button', { name: /^Structurer/ })).toBeNull()
  })
})
