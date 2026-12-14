/**
 * Catalogue d'affichage du Screener (spec stock-screener) : pendant, côté front, du catalogue du serveur.
 * Les identifiants doivent rester exactement ceux de l'API (vérifié par un test sur une réponse enregistrée).
 */
import type { ListField, MetricId, RecommendationLabel } from './api'
import {
  betaTone, debtToEquityTone, growthTone, operatingMarginTone, pegTone, peTone, profitMarginTone, roeTone, upsideTone,
  type Tone,
} from './colorScale'

export type MetricFamily = 'Marché' | 'Valorisation' | 'Analystes' | 'Risque' | 'Croissance et rentabilité'
/** Unité de saisie et d'affichage : %, milliards d'euros (capitalisation), ratio ou nombre brut. */
export type MetricUnit = '%' | 'Md€' | 'ratio' | 'count'

export interface MetricInfo {
  id: MetricId
  /** Libellé court, pour l'en-tête de colonne (« Marge op. »). */
  header: string
  /** Libellé long, pour le choix de l'indicateur (« Marge opérationnelle »). */
  label: string
  family: MetricFamily
  unit: MetricUnit
  decimals: number
  /** Signe + affiché (variations, écarts, croissances). */
  signed?: boolean
  tone?: (v: number | null) => Tone | null
}

const m = (info: MetricInfo) => info

/** Indicateurs dans l'ordre d'affichage du choix, par famille. */
export const METRICS: MetricInfo[] = [
  m({ id: 'marketCapEur', header: 'Cap.', label: 'Capitalisation (€)', family: 'Marché', unit: 'Md€', decimals: 1 }),
  m({ id: 'dayChangePct', header: 'Var. j', label: 'Variation du jour', family: 'Marché', unit: '%', decimals: 1, signed: true }),
  m({ id: 'perf1m', header: 'Perf. 1 m', label: 'Performance 1 mois', family: 'Marché', unit: '%', decimals: 1, signed: true }),
  m({ id: 'perf3m', header: 'Perf. 3 m', label: 'Performance 3 mois', family: 'Marché', unit: '%', decimals: 1, signed: true }),
  m({ id: 'fromHigh52w', header: 'Vs haut 52 s', label: 'Écart au plus haut 52 s', family: 'Marché', unit: '%', decimals: 1, signed: true }),
  m({ id: 'fromLow52w', header: 'Vs bas 52 s', label: 'Écart au plus bas 52 s', family: 'Marché', unit: '%', decimals: 1, signed: true }),
  m({ id: 'fromMa200', header: 'Vs MM 200 j', label: 'Écart à la moyenne mobile 200 j', family: 'Marché', unit: '%', decimals: 1, signed: true }),
  m({ id: 'pe', header: 'PER', label: 'PER', family: 'Valorisation', unit: 'ratio', decimals: 1, tone: peTone }),
  m({ id: 'forwardPe', header: 'PER prév.', label: 'PER prévisionnel', family: 'Valorisation', unit: 'ratio', decimals: 1, tone: peTone }),
  m({ id: 'peg', header: 'PEG', label: 'PEG', family: 'Valorisation', unit: 'ratio', decimals: 1, tone: pegTone }),
  m({ id: 'priceToBook', header: 'Cours / VC', label: 'Cours / valeur comptable', family: 'Valorisation', unit: 'ratio', decimals: 1 }),
  m({ id: 'dividendYield', header: 'DIV%', label: 'Rendement du dividende', family: 'Valorisation', unit: '%', decimals: 1 }),
  m({ id: 'recommendationScore', header: 'Score', label: 'Score de consensus (1 à 5)', family: 'Analystes', unit: 'ratio', decimals: 1 }),
  m({ id: 'upsidePct', header: 'Potentiel', label: 'Potentiel', family: 'Analystes', unit: '%', decimals: 1, signed: true, tone: upsideTone }),
  m({ id: 'analystCount', header: 'Analystes', label: 'Nombre d’analystes', family: 'Analystes', unit: 'count', decimals: 0 }),
  m({ id: 'vol10', header: 'Vol. 10 j', label: 'Volatilité 10 jours', family: 'Risque', unit: '%', decimals: 1 }),
  m({ id: 'vol30', header: 'Vol. 30 j', label: 'Volatilité 30 jours', family: 'Risque', unit: '%', decimals: 1 }),
  m({ id: 'vol50', header: 'Vol. 50 j', label: 'Volatilité 50 jours', family: 'Risque', unit: '%', decimals: 1 }),
  m({ id: 'vol252', header: 'Vol. 1 an', label: 'Volatilité 1 an', family: 'Risque', unit: '%', decimals: 1 }),
  m({ id: 'beta', header: 'Bêta', label: 'Bêta', family: 'Risque', unit: 'ratio', decimals: 2, tone: betaTone }),
  m({ id: 'debtToEquity', header: 'Dette / FP', label: 'Dette / fonds propres', family: 'Risque', unit: 'ratio', decimals: 2, tone: debtToEquityTone }),
  m({ id: 'revenueGrowth', header: 'Croiss. CA', label: 'Croissance du chiffre d’affaires', family: 'Croissance et rentabilité', unit: '%', decimals: 1, signed: true, tone: growthTone }),
  m({ id: 'earningsGrowth', header: 'Croiss. bénéf.', label: 'Croissance des bénéfices', family: 'Croissance et rentabilité', unit: '%', decimals: 1, signed: true, tone: growthTone }),
  m({ id: 'grossMargin', header: 'Marge brute', label: 'Marge brute', family: 'Croissance et rentabilité', unit: '%', decimals: 1 }),
  m({ id: 'operatingMargin', header: 'Marge op.', label: 'Marge opérationnelle', family: 'Croissance et rentabilité', unit: '%', decimals: 1, tone: operatingMarginTone }),
  m({ id: 'profitMargin', header: 'Marge nette', label: 'Marge nette', family: 'Croissance et rentabilité', unit: '%', decimals: 1, tone: profitMarginTone }),
  m({ id: 'returnOnEquity', header: 'ROE', label: 'ROE', family: 'Croissance et rentabilité', unit: '%', decimals: 1, tone: roeTone }),
]

export const METRIC_BY_ID = Object.fromEntries(METRICS.map((info) => [info.id, info])) as Record<MetricId, MetricInfo>

export interface ListFieldInfo {
  id: ListField
  label: string
}

/** Critères de liste : périmètre (marché, indice, secteur) et consensus. */
export const LIST_FIELDS: ListFieldInfo[] = [
  { id: 'market', label: 'Marché' },
  { id: 'index', label: 'Indice' },
  { id: 'sector', label: 'Secteur' },
  { id: 'consensus', label: 'Consensus' },
]

export const LIST_FIELD_BY_ID = Object.fromEntries(LIST_FIELDS.map((f) => [f.id, f])) as Record<ListField, ListFieldInfo>

/** Groupes du choix de l'indicateur, dans l'ordre d'affichage. */
export const CHOICE_GROUPS: { label: string; options: { value: MetricId | ListField; label: string }[] }[] = [
  { label: 'Périmètre', options: LIST_FIELDS.filter((f) => f.id !== 'consensus').map((f) => ({ value: f.id, label: f.label })) },
  ...(['Marché', 'Valorisation', 'Analystes', 'Risque', 'Croissance et rentabilité'] as MetricFamily[]).map((family) => ({
    label: family,
    options: [
      ...METRICS.filter((i) => i.family === family).map((i) => ({ value: i.id as MetricId | ListField, label: i.label })),
      ...(family === 'Analystes' ? [{ value: 'consensus' as const, label: 'Consensus (étiquette)' }] : []),
    ],
  })),
]

export function isListField(value: string): value is ListField {
  return value in LIST_FIELD_BY_ID
}

/** Les 11 secteurs de la classification Yahoo Finance (en anglais, comme dans le reste de l'application). */
export const SECTORS = [
  'Basic Materials', 'Communication Services', 'Consumer Cyclical', 'Consumer Defensive', 'Energy',
  'Financial Services', 'Healthcare', 'Industrials', 'Real Estate', 'Technology', 'Utilities',
] as const

export const CONSENSUS_ORDER: RecommendationLabel[] = ['strong_buy', 'buy', 'hold', 'sell', 'strong_sell']
