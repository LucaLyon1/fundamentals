/** Structuration depuis un tableau de valeurs (spec ai-terminal) : contexte du Terminal, sélection et phrase. */
import { createContext, useContext } from 'react'
import type { Archetype, TerminalCard } from '../../terminalTypes'

/** Ce que les cartes peuvent demander au Terminal (spec ai-terminal, « Structuration depuis un tableau de valeurs »),
 * et les cartes du canvas, pour ne proposer que les détails d'un produit qui n'y sont pas (spec product-structurer). */
export interface TerminalActions {
  submit: (text: string) => void
  running: boolean
  cards: TerminalCard[]
}

/** Fourni par l'onglet Terminal ; sans lui, les tableaux n'ont ni cases ni menu « Structurer », ni la carte « Le
 * produit en clair » de boutons de détail. */
export const TerminalActionsContext = createContext<TerminalActions | null>(null)

export const useTerminalActions = () => useContext(TerminalActionsContext)

/** Valeurs cochées d'un tableau, tenues par l'enveloppe de la carte. */
export interface RowSelection {
  selected: ReadonlySet<string>
  toggle: (ticker: string) => void
  /** Coche les premières lignes (dix au plus), ou décoche tout. */
  setAll: (on: boolean) => void
}

/** Valeurs cochées au plus : la taille maximale d'un panier. */
export const MAX_STRUCTURED = 10

export const MECHANISMS: { id: Archetype; label: string; noun: string }[] = [
  { id: 'autocall_phoenix', label: 'Autocall Phoenix', noun: 'un Autocall Phoenix' },
  { id: 'athena', label: 'Athena', noun: 'un Athena' },
  { id: 'barrier_reverse_convertible', label: 'Reverse convertible à barrière', noun: 'une reverse convertible à barrière' },
  { id: 'capital_protected_note', label: 'Note à capital protégé', noun: 'une note à capital protégé' },
]

function enumerate(items: string[]): string {
  return items.length > 1 ? `${items.slice(0, -1).join(', ')} et ${items[items.length - 1]}` : items[0]
}

/** Demande envoyée au Terminal : worst-of dès deux valeurs, panier équipondéré pour la note, valeur seule sinon. */
export function structuringPrompt(archetype: Archetype, tickers: string[]): string {
  const { noun } = MECHANISMS.find((m) => m.id === archetype)!
  if (tickers.length === 1) return `Structure-moi ${noun} sur ${tickers[0]}`
  if (archetype === 'capital_protected_note') return `Structure-moi ${noun} sur un panier équipondéré de ${enumerate(tickers)}`
  return `Structure-moi ${noun} worst-of sur ${enumerate(tickers)}`
}
