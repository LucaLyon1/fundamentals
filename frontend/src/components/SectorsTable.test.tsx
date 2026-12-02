import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { SectorStats } from '../api'
import { EMPTY_SUMMARY, sectorStats } from '../test-utils'
import { SectorsTable } from './SectorsTable'

const NBSP = ' ' // avant le signe %

function renderTable(sectors: SectorStats[], props: { filtered?: boolean } = {}) {
  const onClearFilters = vi.fn()
  const onOpenSector = vi.fn()
  render(<SectorsTable sectors={sectors} filtered={props.filtered ?? false}
    onClearFilters={onClearFilters} onOpenSector={onOpenSector} />)
  return { onClearFilters, onOpenSector }
}

const rows = () => within(screen.getByRole('table')).getAllByRole('row').slice(1)
const names = () => rows().map((r) => within(r).getAllByRole('cell')[0].textContent)
const cells = (name: string) => within(rows().find((r) => r.textContent!.startsWith(name))!).getAllByRole('cell')
const COL = { count: 1, weight: 2, dayChange: 3, pe: 4, dividendYield: 5, consensus: 6, vol30: 7, upside: 8 }

const THREE = [
  sectorStats({ name: 'Energy', count: 3, weight: 2.4, summary: { ...sectorStats().summary, pe: { value: 15.3, count: 3 } } }),
  sectorStats(),
  sectorStats({ name: 'Utilities', count: 3, weight: 0.8, summary: { ...sectorStats().summary, pe: { value: null, count: 0 } } }),
]

describe('tableau des secteurs', () => {
  it('ligne d’un secteur : formats, poids non coloré, PER défavorable', () => {
    renderTable([sectorStats()])
    expect(screen.getAllByRole('columnheader').map((h) => h.querySelector('.sort-button')!.textContent!.replace(/[↑↓]/g, '').trim()))
      .toEqual(['Secteur', 'Valeurs', 'Poids', 'Var. j', 'PER', 'DIV%', 'Consensus', 'Vol. 30 j', 'Potentiel'])
    const c = cells('Technology')
    expect(c[COL.count]).toHaveTextContent('12')
    expect(c[COL.weight]).toHaveTextContent(`34,5${NBSP}%`)
    expect(c[COL.weight].className).not.toMatch(/tone-/)
    expect(c[COL.pe]).toHaveTextContent('31,2')
    expect(c[COL.pe]).toHaveClass('tone-bad')
    expect(c[COL.dayChange]).toHaveTextContent('▲ +0,8')
    expect(within(c[COL.consensus]).getByText('Buy')).toHaveClass('cons-pill', 'cons-buy')
    expect(c[COL.consensus]).toHaveTextContent('1,8')
    expect(c[COL.vol30].className).not.toMatch(/tone-/)
    expect(c[COL.upside]).toHaveTextContent(`+14,2${NBSP}%`)
    expect(c[COL.upside]).toHaveClass('tone-good')
  })

  it('moyenne inconnue : « — » en Texte 3', () => {
    renderTable([sectorStats({ weight: null, dayChangePct: { value: null, count: 0 }, summary: EMPTY_SUMMARY })])
    const c = cells('Technology')
    for (const i of [COL.weight, COL.dayChange, COL.pe, COL.consensus, COL.upside]) {
      expect(c[i]).toHaveTextContent('—')
      expect(c[i].querySelector('.absent')).not.toBeNull()
    }
  })

  it('tri par défaut : poids décroissant', () => {
    renderTable(THREE)
    expect(names()).toEqual(['Technology', 'Energy', 'Utilities'])
    expect(screen.getByRole('button', { name: /^Poids/ }).closest('th')).toHaveAttribute('aria-sort', 'descending')
  })

  it('tri par PER : du plus faible au plus élevé, valeur absente en fin', async () => {
    renderTable(THREE)
    await userEvent.click(screen.getByRole('button', { name: /^PER/ }))
    expect(names()).toEqual(['Energy', 'Technology', 'Utilities'])
    await userEvent.click(screen.getByRole('button', { name: /^PER/ }))
    expect(names()).toEqual(['Technology', 'Energy', 'Utilities'])
  })

  it('infobulle du poids : rapporté à tout l’indice, filtres ignorés', async () => {
    renderTable(THREE)
    await userEvent.hover(screen.getByRole('button', { name: /^Poids/ }).closest('th')!)
    expect(screen.getByRole('tooltip')).toHaveTextContent('capitalisation de tout l’indice, filtres ignorés')
  })

  it('filtres trop restrictifs : message et effacement', async () => {
    const { onClearFilters } = renderTable([], { filtered: true })
    expect(screen.getByText('Aucune valeur ne correspond à ces filtres')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Effacer les filtres' }))
    expect(onClearFilters).toHaveBeenCalled()
  })

  it('sans filtre et sans secteur : chargement en cours', () => {
    renderTable([])
    expect(screen.getByRole('status')).toHaveTextContent('Secteurs en cours de chargement')
    expect(screen.queryByRole('button', { name: 'Effacer les filtres' })).toBeNull()
  })

  it('le nom d’un secteur est un lien qui ouvre le Dashboard filtré', async () => {
    const { onOpenSector } = renderTable(THREE)
    const link = screen.getByRole('link', { name: 'Energy' })
    expect(link).toHaveAttribute('href', '/')
    await userEvent.click(link)
    expect(onOpenSector).toHaveBeenCalledWith('Energy')
    window.history.replaceState(null, '', '/')
  })
})
