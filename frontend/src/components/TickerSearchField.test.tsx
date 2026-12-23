/** Champ de recherche de valeur (spec ticker-search, « Champ de recherche de valeur »). */
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { SearchResult } from '../api'
import { mockApi } from '../test-utils'
import { TickerSearchField } from './TickerSearchField'

afterEach(() => vi.unstubAllGlobals())

const SAP: SearchResult[] = [
  { ticker: 'SAP.DE', name: 'SAP SE', exchange: 'XETRA', kind: 'stock', inUniverse: true },
  { ticker: 'SAP', name: 'SAP SE', exchange: 'NYSE', kind: 'stock', inUniverse: false },
  { ticker: 'SAPR4.SA', name: 'Sanepar', exchange: 'São Paulo', kind: 'stock', inUniverse: false },
]

function setup(handler: unknown) {
  const fetchMock = mockApi({ '/api/search': handler })
  const onPick = vi.fn()
  render(<TickerSearchField onPick={onPick} />)
  return { fetchMock, onPick, input: screen.getByRole('combobox', { name: 'Ajouter une valeur' }) }
}

describe('champ de recherche de valeur', () => {
  it('flèche bas puis Entrée : le deuxième résultat est choisi et le champ se vide', async () => {
    // Scénario « Choix au clavier ».
    const { onPick, input } = setup(SAP)
    await userEvent.type(input, 'sap')
    const options = await screen.findAllByRole('option')
    expect(options.map((o) => o.textContent)).toEqual(['SAP SESAP.DE · XETRA', 'SAP SESAP · NYSE', 'SaneparSAPR4.SA · São Paulo'])
    expect(options[0]).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{ArrowDown}{Enter}')
    expect(onPick).toHaveBeenCalledWith(SAP[1])
    expect(input).toHaveValue('')
    expect(screen.queryByRole('listbox')).toBeNull()
  })

  it('Échap ferme la liste ; une seule requête après la frappe, aucune sous 2 caractères', async () => {
    const { fetchMock, input } = setup(SAP)
    await userEvent.type(input, 's')
    await new Promise((r) => setTimeout(r, 400))
    expect(fetchMock).not.toHaveBeenCalled()
    await userEvent.type(input, 'ap')
    await screen.findByRole('listbox')
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/search?q=sap')
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('listbox')).toBeNull()
  })

  it('aucun résultat, puis recherche indisponible', async () => {
    // Scénarios « Aucun résultat » et « Yahoo indisponible ».
    const { input } = setup([])
    await userEvent.type(input, 'zzzzqx')
    expect(await screen.findByText('Aucune valeur trouvée')).toBeInTheDocument()
    vi.unstubAllGlobals()
    mockApi({ '/api/search': new Response('{}', { status: 503 }) })
    await userEvent.clear(input)
    await userEvent.type(input, 'asml')
    await waitFor(() => expect(screen.getByText('Recherche indisponible, réessayez')).toBeInTheDocument())
  })

  it('un indice est marqué « Indice » et transmis avec son type', async () => {
    // Scénario « Indice marqué ».
    const CAC: SearchResult = { ticker: '^FCHI', name: 'CAC 40', exchange: 'Paris', kind: 'index', inUniverse: false }
    const { onPick, input } = setup([CAC])
    await userEvent.type(input, 'cac 40')
    const option = await screen.findByRole('option')
    expect(option).toHaveTextContent('CAC 40Indice^FCHI · Paris')
    await userEvent.keyboard('{Enter}')
    expect(onPick).toHaveBeenCalledWith(CAC)
  })
})
