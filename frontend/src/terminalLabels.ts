/** Libellés et formats du Terminal (spec ai-terminal) : fonctions pures, partagées par ses composants. */
import { formatCap, formatNumber, formatPercent } from './format'
import type { AgentName, Intent, Kpi, PriceChartCard, TerminalCard, TerminalStatus, VisualKind } from './terminalTypes'

const NBSP = '\u00a0'

/** Nom du moteur System One : Laya (local) ou Jev (TypeSafe). */
export function systemOneLabel(status: TerminalStatus | null): string {
  return status ? (status.systemOne === 'laya' ? 'Laya' : 'Jev') : 'System One'
}

/** Ce qui empêche un tour de démarrer, en phrases courtes ; vide si le Terminal est prêt. */
export function terminalProblems(status: TerminalStatus): string[] {
  return [
    ...(status.anthropicConfigured ? [] : ['Clé manquante : ANTHROPIC_API_KEY']),
    ...(status.jevConfigured ? [] : [status.systemOne === 'laya' ? 'Laya injoignable' : 'Clé manquante : TYPESAFE_API_KEY']),
  ]
}

export const AGENT_LABELS: Record<AgentName, string> = {
  market_strategist: 'Market Strategist', financial_analyst: 'Financial Analyst', technical_analyst: 'Technical Analyst',
  structurer: 'Structureur',
  // Anciens agents, pour les vues sauvegardées.
  analyst: 'Analyst', economist: 'Economist', trader_mentor: 'Trader Mentor',
}

/** Spécialistes dont le rôle est expérimental : leur badge le dit. */
const EXPERIMENTAL_AGENTS: readonly AgentName[] = ['technical_analyst']

export const INTENT_LABELS: Record<Intent, string> = {
  stock_analysis: 'Analyse de valeur',
  comparison: 'Comparaison',
  basket: 'Panier',
  structuring: 'Produit structuré',
  technical_analysis: 'Analyse technique',
  macro: 'Macro',
  news: 'Actualités',
  drop_screen: 'Baisses sans justification',
  canvas_edit: 'Modification du canvas',
  general: 'Question générale',
}

/** Types de visuels des spécialistes. */
export const VISUAL_KIND_LABELS: Record<VisualKind, string> = {
  line: 'Courbe', bar: 'Barres', scatter: 'Nuage de points', waterfall: 'Cascade', heatmap: 'Carte de chaleur', table: 'Tableau',
}

export const PERIOD_LABELS: Record<PriceChartCard['period'], string> = { '6mo': '6 mois', '1y': '1 an', '2y': '2 ans', '5y': '5 ans' }

export const SUGGESTIONS = [
  'Compare NVDA et AMD compte tenu des taux US actuels',
  'Résume l’inflation US et la pente des taux',
  'Donne moi un portefeuille de 5 valeurs qui ont baissé, alors que les fondamentaux sont bons',
]

const SOURCE_LABELS: Record<string, string> = {
  'yahoo:fiche': 'Yahoo Finance (fiche)',
  'yahoo:cotation': 'Yahoo Finance (cotation)',
  'yahoo:macro': 'Yahoo Finance',
  'yahoo:financials': 'Yahoo Finance (états financiers)',
  'yahoo:history': 'Yahoo Finance (historique)',
  fred: 'FRED',
  rss: 'Flux RSS',
}

export function sourceLabel(source: string): string {
  if (source.startsWith('ia:')) return `IA · ${AGENT_LABELS[source.slice(3) as AgentName] ?? source.slice(3)}`
  return SOURCE_LABELS[source] ?? source
}

/** Badge Faits / Opinion (spec ai-terminal, « Ancrage et séparation Faits / Opinion »). */
export function epistemicBadge(card: TerminalCard): string {
  if (card.type === 'AgentVisualCard' && card.epistemicKind === 'facts') {
    return `Faits vérifiés · Visuel du ${AGENT_LABELS[card.agent]}`
  }
  if (card.type === 'ThesisSynthesisCard' || card.type === 'MentorCritiqueCard' || card.type === 'AgentVisualCard') {
    const badge = `Opinion IA · ${AGENT_LABELS[card.agent]}`
    return EXPERIMENTAL_AGENTS.includes(card.agent) ? `${badge} · Expérimental` : badge
  }
  // Produit structuré : chiffres calculés, mais par une simulation sur paramètres historiques (spec product-structurer).
  // Le backtest rejoue l'historique réel (spec product-analytics) : ni simulation, ni fait vérifié au sens strict.
  if (card.type === 'BacktestCard') return 'Backtest historique'
  if (card.type === 'ProductSummaryCard' || card.type === 'TermSheetCard' || card.type === 'PayoffDiagramCard'
    || card.type === 'ScenarioStressCard'
    || card.type === 'PricingGridCard' || card.type === 'SensitivityCard') {
    return 'Simulation indicative'
  }
  return 'Faits vérifiés'
}

export const withCurrency = (text: string | null, currency: string | null) =>
  text == null ? null : currency ? `${text}${NBSP}${currency}` : text

/** Valeur d'un indicateur de bandeau selon son format ; `null` si elle est absente. */
export function formatKpi(kpi: Kpi): string | null {
  const v = kpi.value
  switch (kpi.format) {
    case 'pct': return formatPercent(v, 1)
    case 'signedPct': return formatPercent(v, 1, true)
    case 'multiple': return formatNumber(v, 1)
    case 'money': return withCurrency(formatNumber(v, 2), kpi.currency)
    case 'compactMoney': {
      const cap = formatCap(v, kpi.currency)
      return cap && `${cap.number}${NBSP}${cap.unit}`
    }
    case 'number': return v == null ? null : formatNumber(v, Math.abs(v) < 100 ? 2 : 0)
    case 'bp': return v == null ? null : `${formatNumber(Math.round(v), 0, true)}${NBSP}pb`
  }
}
