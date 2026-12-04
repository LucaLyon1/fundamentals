/** Carte du panier construit (spec basket-analytics) : valeurs, « — », devises, verdict et son infobulle. */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { basketCard } from '../../terminal-test-utils'
import { GenUIRenderer } from './GenUIRenderer'

const row = (ticker: string) => screen.getByText(ticker, { selector: '.micro' }).closest('tr')!
const cells = (ticker: string) => within(row(ticker)).getAllByRole('cell').map((c) => c.textContent!.replace(/ /g, ' '))

describe('BasketCard', () => {
  it('une ligne par valeur, dans l’ordre du panier, capitalisation en première colonne', () => {
    render(<GenUIRenderer card={basketCard()} />)
    const headers = screen.getAllByRole('columnheader').map((h) => h.textContent)
    expect(headers.slice(0, 2)).toEqual(['Valeur', 'Cap.'])
    expect(screen.getAllByRole('row').slice(1).map((r) => within(r).getByRole('rowheader').textContent))
      .toEqual([expect.stringContaining('ASML.AS'), expect.stringContaining('SAP.DE')])
    expect(cells('ASML.AS')).toEqual([
      '258 Md', '31,4 %', '29,8 %', '34,1 %', 'Solides', '−3,2 %', '−28,4 %', '−54,6 %', '92', '0,9 %', '21 jan 27',
    ].map((v) => expect.stringContaining(v)))
    expect(within(row('ASML.AS')).getByText('Proche du plus haut historique')).toBeInTheDocument()
  })

  it('valeur absente : « — » ; rendement nul : « 0 % »', () => {
    render(<GenUIRenderer card={basketCard()} />)
    const sap = cells('SAP.DE')
    expect(sap[2]).toBe('—')
    expect(sap[3]).toBe('—')
    expect(sap[9]).toBe('0 %')
    expect(screen.getByText(/Historique indisponible pour SAP\.DE/)).toBeInTheDocument()
  })

  it('agrégats en bandeau, et devises multiples signalées', () => {
    const { unmount } = render(<GenUIRenderer card={basketCard()} />)
    expect(screen.getByText('Corrélation moyenne').nextElementSibling).toHaveTextContent('0,62')
    expect(screen.getByText('Prochaine publication').nextElementSibling).toHaveTextContent('SAP.DE · 15 jan 27')
    expect(screen.getByText('Fondamentaux', { selector: 'dt' }).nextElementSibling).toHaveTextContent('1 solide · 1 fragile')
    expect(screen.queryByText(/Devises multiples/)).toBeNull()
    unmount()
    const card = basketCard()
    render(<GenUIRenderer card={{ ...card, aggregates: { ...card.aggregates, multiCurrency: true, currencies: ['EUR', 'USD'] } }} />)
    expect(screen.getByText('Devises multiples : EUR, USD')).toBeInTheDocument()
  })

  it('verdict : libellé et ton, détail des tests en infobulle au focus', async () => {
    render(<GenUIRenderer card={basketCard()} />)
    const fragile = within(row('SAP.DE')).getByText('Fragiles')
    expect(fragile).toHaveClass('tone-bad')
    const solid = within(row('ASML.AS')).getByText('Solides')
    const tip = document.getElementById(solid.getAttribute('aria-describedby')!)!
    expect(tip).not.toBeVisible()
    act(() => solid.focus())
    await waitFor(() => expect(tip).toBeVisible())
    expect(within(tip).getByText('Croissance du chiffre d’affaires positive : réussi')).toBeInTheDocument()
    expect(within(tip).getByText('Dette / fonds propres < 1,5 : inconnu')).toBeInTheDocument()
  })
})
