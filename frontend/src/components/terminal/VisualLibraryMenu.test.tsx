/** Menu « Bibliothèque » (spec agent-visuals, « Panneau de la bibliothèque »). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { visualSpec } from '../../terminal-test-utils'
import type { VisualTemplate } from '../../terminalTypes'
import { mockApi } from '../../test-utils'
import { VisualLibraryMenu } from './VisualLibraryMenu'

afterEach(() => vi.unstubAllGlobals())

const template = (overrides: Partial<VisualTemplate>): VisualTemplate => ({
  id: 'ta-rsi', agent: 'technical_analyst', status: 'builtin', title: 'RSI 14', purpose: '14-day RSI over time.',
  spec: visualSpec({ kind: 'line' }), createdAt: null, ...overrides,
})

describe('bibliothèque des visuels', () => {
  it('liste par spécialiste ; « Retirer » sur un modèle gardé seulement, qui appelle DELETE', async () => {
    let listed = [
      template({}),
      template({ id: 'draft-9f', agent: 'market_strategist', status: 'kept', title: 'P/E des valeurs', spec: visualSpec({ kind: 'bar' }) }),
    ]
    const fetchMock = mockApi({
      '/api/terminal/visuals/templates': () => listed,
      '/api/terminal/visuals/templates/draft-9f': () => {
        listed = listed.filter((t) => t.id !== 'draft-9f')
        return new Response(null, { status: 204 })
      },
    })
    render(<VisualLibraryMenu />)
    await userEvent.click(screen.getByRole('button', { name: 'Bibliothèque' }))
    const strategist = await screen.findByRole('region', { name: 'Market Strategist' })
    expect(within(strategist).getByText('P/E des valeurs')).toBeInTheDocument()
    expect(within(strategist).getByText(/^Barres · Gardé/)).toBeInTheDocument()
    const technical = screen.getByRole('region', { name: 'Technical Analyst' })
    expect(within(technical).getByText('RSI 14')).toBeInTheDocument()
    expect(within(technical).queryByRole('button', { name: /Retirer/ })).toBeNull()

    await userEvent.click(within(strategist).getByRole('button', { name: 'Retirer « P/E des valeurs »' }))
    expect(fetchMock).toHaveBeenCalledWith('/api/terminal/visuals/templates/draft-9f', expect.objectContaining({ method: 'DELETE' }))
    await waitFor(() => expect(screen.queryByText('P/E des valeurs')).toBeNull())
  })
})
