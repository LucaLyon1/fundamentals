/** Graphique ou tableau agrandi dans une modale (Terminal). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { basketCard, dropScreenCard, fundamentalsCard, kpiCard, visualCard } from '../../terminal-test-utils'
import { GenUIRenderer } from './GenUIRenderer'

describe('agrandir un graphique', () => {
  it('seuls les graphiques et les tableaux de valeurs proposent « Agrandir »', () => {
    render(<GenUIRenderer card={kpiCard()} />)
    expect(screen.queryByRole('button', { name: /^Agrandir/ })).toBeNull()
  })

  it('ouvre le graphique dans une modale, puis la ferme et rend le focus au bouton', async () => {
    render(<GenUIRenderer card={visualCard()} />)
    const open = screen.getByRole('button', { name: 'Agrandir « Croissance et valorisation »' })
    await userEvent.click(open)
    const dialog = screen.getByRole('dialog', { name: 'Croissance et valorisation' })
    expect(dialog).toHaveAttribute('open')
    expect(dialog.querySelector('svg.term-chart-svg')).not.toBeNull()
    expect(within(dialog).getByText(/^Source :/)).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Fermer' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(open).toHaveFocus()
  })

  it('un clic sur le fond ferme la modale, un clic dans le graphique non', async () => {
    render(<GenUIRenderer card={visualCard()} />)
    await userEvent.click(screen.getByRole('button', { name: /^Agrandir/ }))
    const dialog = screen.getByRole('dialog')
    await userEvent.click(dialog.querySelector('svg')!)
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    await userEvent.click(dialog)
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('un tableau compact montre toutes ses colonnes une fois agrandi', async () => {
    const card = fundamentalsCard({ density: 'compact' })
    render(<GenUIRenderer card={card} />)
    const inCard = screen.getByRole('article').querySelector('table')!
    expect(within(inCard).getAllByRole('columnheader')).toHaveLength(1 + 5)
    await userEvent.click(screen.getByRole('button', { name: 'Agrandir « Fondamentaux »' }))
    const dialog = screen.getByRole('dialog', { name: 'Fondamentaux' })
    expect(within(dialog).getAllByRole('columnheader')).toHaveLength(1 + card.columns.length)
    expect(within(dialog).getByText('Apple Inc.')).toBeInTheDocument()
  })

  it('le screening et le panier proposent aussi « Agrandir »', () => {
    for (const card of [dropScreenCard(), basketCard()]) {
      const { unmount } = render(<GenUIRenderer card={card} />)
      expect(screen.getByRole('button', { name: `Agrandir « ${card.title} »` })).toBeInTheDocument()
      unmount()
    }
  })
})
