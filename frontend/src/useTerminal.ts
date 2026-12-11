import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ApiError, createTerminalView, deleteTerminalView, fetchTerminalStatus, fetchTerminalView, fetchTerminalViews,
  streamTerminal, updateTerminalView,
} from './api'
import {
  isKnownCard, type AgentName, type Intent, type TerminalCard, type TerminalContext, type TerminalEvent,
  type SpecialistName, type TerminalMessage, type TerminalStatus, type TerminalViewSummary,
} from './terminalTypes'

/** Durée de la transition d'élagage avant le retrait d'une carte (ms). */
export const PRUNE_MS = 300
const MAX_HISTORY = 40
const MAX_CONTENT = 8000

/** Étapes du pipeline, dans l'ordre ; un tour interrompu ou en erreur garde l'étape atteinte. */
export const STAGES = ['routing', 'data', 'agents', 'ui', 'writing', 'done'] as const
export type Stage = (typeof STAGES)[number]

export interface FetchProgress {
  key: string
  label: string
  status: 'started' | 'done' | 'failed'
}

export interface AgentProgress {
  agent: AgentName
  label: string
  status: 'running' | 'ok' | 'failed'
  seconds: number | null
  error: string | null
}

/** Visuel qu'un spécialiste construit à la volée : une carte de chargement l'attend sur le canvas. */
export interface VisualBuild {
  buildId: string
  agent: SpecialistName
  label: string
}

/** Télémétrie du tour en cours (ou du dernier tour). */
export interface Turn {
  running: boolean
  /** Interrompu par l'utilisateur. */
  stopped: boolean
  stage: Stage
  intent: Intent | null
  tickers: string[]
  fetches: FetchProgress[]
  agents: AgentProgress[]
  candidates: number | null
  /** Cartes arrivées pendant ce tour, dans l'ordre d'arrivée. */
  cardIds: string[]
  /** Cartes du tour précédent : un tour qui ne fait que modifier le canvas les garde comme cartes actuelles. */
  previousCardIds: string[]
  /** Visuels en construction, remplacés par leur carte ou retirés en cas d'échec. */
  building: VisualBuild[]
  error: { message: string; variable: string | null } | null
}

export interface TerminalState {
  messages: TerminalMessage[]
  cards: TerminalCard[]
  /** Cartes en cours de retrait (transition d'élagage). */
  pruning: string[]
  turn: Turn | null
}

export const EMPTY_TERMINAL: TerminalState = { messages: [], cards: [], pruning: [], turn: null }

export function newTurn(previousCardIds: string[] = []): Turn {
  return {
    running: true, stopped: false, stage: 'routing', intent: null, tickers: [], fetches: [], agents: [], candidates: null,
    cardIds: [], previousCardIds, building: [], error: null,
  }
}

function upsert<T>(list: T[], item: T, same: (x: T) => boolean): T[] {
  return list.some(same) ? list.map((x) => (same(x) ? item : x)) : [...list, item]
}

/** Applique un événement du flux à l'état du Terminal (fonction pure). */
export function applyEvent(state: TerminalState, event: TerminalEvent): TerminalState {
  const turn = state.turn ?? newTurn()
  const withTurn = (t: Partial<Turn>) => ({ ...state, turn: { ...turn, ...t } })
  switch (event.type) {
    case 'routing':
      return event.stage === 'started'
        ? withTurn({ stage: 'routing' })
        : withTurn({
          stage: 'data', intent: event.intent, tickers: event.tickers,
          // Modification seule : les cartes du tour précédent restent en tête, les cartes modifiées à leur place.
          ...(event.intent === 'canvas_edit' ? { cardIds: turn.previousCardIds } : {}),
        })
    case 'card_pruned':
      return state.pruning.includes(event.cardId) ? state : { ...state, pruning: [...state.pruning, event.cardId] }
    case 'data_fetching':
      return withTurn({
        stage: 'data',
        fetches: upsert(turn.fetches, { key: event.key, label: event.label, status: event.status }, (f) => f.key === event.key),
      })
    case 'agent_started':
      return withTurn({
        stage: 'agents',
        agents: upsert(turn.agents,
          { agent: event.agent, label: event.label, status: 'running', seconds: null, error: null },
          (a) => a.agent === event.agent),
      })
    case 'agent_completed':
      return withTurn({
        agents: upsert(turn.agents,
          { agent: event.agent, label: event.label, status: event.ok ? 'ok' : 'failed', seconds: event.seconds, error: event.error },
          (a) => a.agent === event.agent),
      })
    case 'ui_selecting':
      return withTurn({ stage: 'ui', candidates: event.candidates })
    case 'card_ready': {
      // Catalogue fermé : une carte d'un type inconnu n'est jamais rendue.
      if (!isKnownCard(event.card)) return state
      const card = event.card
      const existing = state.cards.findIndex((c) => c.id === card.id)
      let cards: TerminalCard[]
      if (existing >= 0) {
        // Une carte épinglée garde son épinglage quand elle est remplacée.
        cards = state.cards.map((c, i) => (i === existing ? { ...card, pinned: c.pinned || card.pinned } : c))
      } else {
        // Les cartes du tour passent devant celles des tours précédents, dans leur ordre de priorité.
        const at = state.cards.filter((c) => turn.cardIds.includes(c.id)).length
        cards = [...state.cards.slice(0, at), card, ...state.cards.slice(at)]
      }
      return {
        ...state,
        cards,
        pruning: state.pruning.filter((id) => id !== card.id),
        turn: {
          ...turn,
          cardIds: turn.cardIds.includes(card.id) ? turn.cardIds : [...turn.cardIds, card.id],
          building: turn.building.filter((b) => b.buildId !== card.id),
        },
      }
    }
    case 'visual_building':
      return withTurn({
        building: upsert(turn.building, { buildId: event.buildId, agent: event.agent, label: event.label },
          (b) => b.buildId === event.buildId),
      })
    case 'visual_failed':
      return withTurn({ building: turn.building.filter((b) => b.buildId !== event.buildId) })
    case 'message_delta': {
      const last = state.messages.at(-1)
      const messages = turn.stage === 'writing' && last?.role === 'assistant'
        ? [...state.messages.slice(0, -1), { role: 'assistant' as const, content: last.content + event.text }]
        : [...state.messages, { role: 'assistant' as const, content: event.text }]
      return { ...state, messages, turn: { ...turn, stage: 'writing' } }
    }
    case 'done':
      return withTurn({ running: false, stage: 'done', building: [] })
    case 'error':
      return withTurn({ running: false, building: [], error: { message: event.message, variable: event.variable ?? null } })
  }
}

/** Tableaux de valeurs, toujours en tête du canvas (spec ai-terminal), dans cet ordre. */
const STOCK_TABLES: TerminalCard['type'][] = ['DropScreenCard', 'BasketCard', 'FundamentalsTableCard']
/** Cartes du groupe « Produit », dans cet ordre (spec product-structurer) : la term sheet en tête, la carte en clair
 * en dernier. */
const PRODUCT_HEAD: TerminalCard['type'][] = [
  'TermSheetCard', 'PayoffDiagramCard', 'ScenarioStressCard', 'BacktestCard', 'PricingGridCard', 'SensitivityCard',
  'ProductSummaryCard',
]

export interface CardGroups {
  /** Tableaux de valeurs du dernier tour, au-dessus de tout le reste. */
  stocks: TerminalCard[]
  /** Produit structuré du dernier tour, en clair puis son payoff : lu avant l'avis (spec product-structurer). */
  product: TerminalCard[]
  /** Opinions IA du dernier tour : la réponse argumentée, lue en premier. */
  opinion: TerminalCard[]
  /** Faits vérifiés du dernier tour. */
  facts: TerminalCard[]
  /** Épinglées venues de tours précédents. */
  pinned: TerminalCard[]
  /** Non épinglées venues de tours précédents. */
  earlier: TerminalCard[]
}

/**
 * Groupes du canvas, sans changer l'ordre au sein de chaque groupe. `currentIds` liste les cartes du dernier tour ;
 * sans tour (vue rouverte), toute carte non épinglée compte comme actuelle.
 */
export function groupCards(cards: TerminalCard[], currentIds: string[] | null): CardGroups {
  const isCurrent = (c: TerminalCard) => (currentIds ? currentIds.includes(c.id) : !c.pinned)
  const current = cards.filter(isCurrent)
  const rest = cards.filter((c) => !isCurrent(c))
  const isTable = (c: TerminalCard) => STOCK_TABLES.includes(c.type)
  const isProduct = (c: TerminalCard) => PRODUCT_HEAD.includes(c.type)
  return {
    stocks: current.filter(isTable).sort((a, b) => STOCK_TABLES.indexOf(a.type) - STOCK_TABLES.indexOf(b.type)),
    product: current.filter(isProduct).sort((a, b) => PRODUCT_HEAD.indexOf(a.type) - PRODUCT_HEAD.indexOf(b.type)),
    opinion: current.filter((c) => c.epistemicKind === 'opinion'),
    facts: current.filter((c) => c.epistemicKind !== 'opinion' && !isTable(c) && !isProduct(c)),
    pinned: rest.filter((c) => c.pinned),
    earlier: rest.filter((c) => !c.pinned),
  }
}

/** Cartes du canvas, sans celles en cours de retrait. */
function visible(state: TerminalState): TerminalCard[] {
  return state.cards.filter((c) => !state.pruning.includes(c.id))
}

export interface ActiveView {
  id: string
  title: string
}

export interface Prefill {
  prompt: string
  context: TerminalContext
}

/**
 * État du Terminal, porté par l'application pour survivre aux changements d'onglet : fil, canvas, tour en cours,
 * brouillon et contexte préchargé par une passerelle, vue sauvegardée active et état des moteurs IA.
 */
export function useTerminal(active: boolean) {
  const [state, setState] = useState<TerminalState>(EMPTY_TERMINAL)
  const [draft, setDraft] = useState('')
  const [context, setContext] = useState<TerminalContext | null>(null)
  const [view, setView] = useState<ActiveView | null>(null)
  const [status, setStatus] = useState<TerminalStatus | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)
  const [views, setViews] = useState<TerminalViewSummary[] | null>(null)
  const [viewsError, setViewsError] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  // État des moteurs IA : lu à l'ouverture de l'onglet, relu à chaque retour.
  const [statusAttempt, setStatusAttempt] = useState(0)
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    fetchTerminalStatus(controller.signal)
      .then((s) => { setStatus(s); setStatusError(null) })
      .catch((e: Error) => { if (e.name !== 'AbortError') setStatusError(e.message) })
    return () => controller.abort()
  }, [active, statusAttempt])
  const retryStatus = useCallback(() => setStatusAttempt((n) => n + 1), [])

  // Transition d'élagage : la carte s'efface, puis quitte le canvas.
  useEffect(() => {
    if (state.pruning.length === 0) return
    const ids = state.pruning
    const timer = setTimeout(() => setState((s) => ({
      ...s,
      cards: s.cards.filter((c) => !ids.includes(c.id)),
      pruning: s.pruning.filter((id) => !ids.includes(id)),
    })), PRUNE_MS)
    return () => clearTimeout(timer)
  }, [state.pruning])

  // Un tour en cours est interrompu quand l'application se démonte.
  useEffect(() => () => abortRef.current?.abort(), [])

  const submit = useCallback(async (text?: string) => {
    const prompt = (text ?? draft).trim()
    if (!prompt || state.turn?.running) return
    const history = state.messages.slice(-MAX_HISTORY).map((m) => ({ ...m, content: m.content.slice(0, MAX_CONTENT) }))
    const cards = visible(state)
      .map((card) => ({ id: card.id, type: card.type, title: card.title, pinned: card.pinned, subjects: card.subjects, content: card }))
    const sentContext = context
    setDraft('')
    setContext(null)
    setState((s) => ({
      ...s, messages: [...s.messages, { role: 'user', content: prompt }],
      // Sans tour précédent (vue rouverte), les cartes non épinglées sont les cartes actuelles.
      turn: newTurn(s.turn ? s.turn.cardIds : s.cards.filter((c) => !c.pinned).map((c) => c.id)),
    }))
    const controller = new AbortController()
    abortRef.current = controller
    try {
      await streamTerminal({ prompt, history, cards, context: sentContext }, (event) => setState((s) => applyEvent(s, event)),
        controller.signal)
      // Flux terminé sans `done` ni `error` : le tour est clos.
      setState((s) => (s.turn?.running ? { ...s, turn: { ...s.turn, running: false, stage: 'done', building: [] } } : s))
    } catch (e) {
      const error = e as Error
      setState((s) => (error.name === 'AbortError'
        ? { ...s, turn: s.turn && { ...s.turn, running: false, stopped: true, building: [] } }
        : { ...s, turn: { ...(s.turn ?? newTurn()), running: false, building: [],
            error: { message: error instanceof ApiError ? error.message : 'Erreur inattendue du Terminal.', variable: null } } }))
    } finally {
      if (abortRef.current === controller) abortRef.current = null
    }
  }, [state, draft, context])

  const stop = useCallback(() => abortRef.current?.abort(), [])

  const togglePin = useCallback((id: string) => setState((s) => ({
    ...s, cards: s.cards.map((c) => (c.id === id ? { ...c, pinned: !c.pinned } : c)),
  })), [])

  const removeCard = useCallback((id: string) => setState((s) => (
    s.pruning.includes(id) ? s : { ...s, pruning: [...s.pruning, id] })), [])

  /** Passerelle d'un autre onglet : prompt et contexte préchargés, prêts à exécuter. */
  const prefill = useCallback(({ prompt, context: ctx }: Prefill) => {
    setDraft(prompt)
    setContext(ctx)
  }, [])

  const reset = useCallback(() => {
    abortRef.current?.abort()
    setState(EMPTY_TERMINAL)
    setView(null)
    setDraft('')
    setContext(null)
  }, [])

  // --- Vues sauvegardées ------------------------------------------------------------------

  const refreshViews = useCallback(async () => {
    try {
      setViews(await fetchTerminalViews())
      setViewsError(null)
    } catch (e) {
      setViewsError((e as Error).message)
    }
  }, [])

  const run = useCallback(async (action: () => Promise<void>) => {
    try {
      await action()
      setViewsError(null)
    } catch (e) {
      setViewsError((e as Error).message)
    }
  }, [])

  const openView = useCallback((id: string) => run(async () => {
    const v = await fetchTerminalView(id)
    abortRef.current?.abort()
    setState({ ...EMPTY_TERMINAL, messages: v.messages, cards: v.cards.filter(isKnownCard) })
    setView({ id: v.id, title: v.title })
  }), [run])

  const saveView = useCallback((title: string) => run(async () => {
    const v = await createTerminalView({ title, messages: state.messages, cards: visible(state) })
    setView({ id: v.id, title: v.title })
    await refreshViews()
  }), [run, state, refreshViews])

  const updateView = useCallback(() => run(async () => {
    if (!view) return
    await updateTerminalView(view.id, { messages: state.messages, cards: visible(state) })
    await refreshViews()
  }), [run, view, state, refreshViews])

  const renameView = useCallback((id: string, title: string) => run(async () => {
    await updateTerminalView(id, { title })
    setView((v) => (v?.id === id ? { ...v, title } : v))
    await refreshViews()
  }), [run, refreshViews])

  const deleteView = useCallback((id: string) => run(async () => {
    await deleteTerminalView(id)
    // La vue ouverte supprimée : son contenu reste sur le canvas, sans nom.
    setView((v) => (v?.id === id ? null : v))
    await refreshViews()
  }), [run, refreshViews])

  return {
    state, draft, setDraft, context, setContext, view, status, statusError, retryStatus,
    submit, stop, togglePin, removeCard, prefill, reset,
    views, viewsError, refreshViews, openView, saveView, updateView, renameView, deleteView,
  }
}

export type TerminalHandle = ReturnType<typeof useTerminal>
