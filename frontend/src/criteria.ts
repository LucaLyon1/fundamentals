/** Critères du Screener tels que saisis, et leur traduction en critères de l'API (spec stock-screener). */
import type { Criterion, ListField, MetricId } from './api'
import { parseBound, parseCap } from './format'
import { METRIC_BY_ID } from './screenerCatalog'

/** Critère numérique : les bornes gardent la saisie brute, pour ne pas perdre une saisie partielle (« 1, »). */
export interface RangeDraft {
  id: string
  kind: 'range'
  metric: MetricId
  min: string
  max: string
}

export interface ListDraft {
  id: string
  kind: 'list'
  field: ListField
  values: string[]
}

export type CriterionDraft = RangeDraft | ListDraft

export const MAX_CRITERIA = 20
export const CAP_FORMAT_ERROR = 'Format attendu : 50, 50,5 Md, 1,2 T ou 800 M'
export const NUMBER_ERROR = 'Nombre attendu, par exemple 15 ou 2,5'
export const INVERTED_ERROR = 'Le minimum dépasse le maximum'

let nextId = 0
const newId = () => `c${++nextId}`

/** Nouveau critère : « Cap. ≥ … Md€ », sans valeur, donc sans effet tant qu'aucune borne n'est saisie. */
export function newDraft(): RangeDraft {
  return { id: newId(), kind: 'range', metric: 'marketCapEur', min: '', max: '' }
}

/** Critère du même identifiant, sur un autre indicateur ou champ de liste : bornes et choix repartent à vide. */
export function retarget(draft: CriterionDraft, target: MetricId | ListField, isList: boolean): CriterionDraft {
  return isList
    ? { id: draft.id, kind: 'list', field: target as ListField, values: [] }
    : { id: draft.id, kind: 'range', metric: target as MetricId, min: '', max: '' }
}

/** Lecture d'une borne dans l'unité de l'indicateur : `undefined` si vide, `null` si illisible. */
export function readBound(metric: MetricId, text: string): number | null | undefined {
  if (text.trim() === '') return undefined
  return METRIC_BY_ID[metric].unit === 'Md€' ? parseCap(text) : parseBound(text)
}

/**
 * Critères valides à envoyer, et erreur de saisie par ligne. Un critère sans borne ni choix est sans effet :
 * il n'est pas envoyé, sans erreur. Une ligne en erreur n'est pas envoyée.
 */
export function toCriteria(drafts: CriterionDraft[]): { criteria: Criterion[]; errors: Record<string, string> } {
  const criteria: Criterion[] = []
  const errors: Record<string, string> = {}
  for (const d of drafts) {
    if (d.kind === 'list') {
      if (d.values.length > 0) criteria.push({ kind: 'list', field: d.field, values: [...d.values].sort() })
      continue
    }
    const min = readBound(d.metric, d.min)
    const max = readBound(d.metric, d.max)
    if (min === null || max === null) {
      errors[d.id] = METRIC_BY_ID[d.metric].unit === 'Md€' ? CAP_FORMAT_ERROR : NUMBER_ERROR
    } else if (min !== undefined && max !== undefined && min > max) {
      errors[d.id] = INVERTED_ERROR
    } else if (min !== undefined || max !== undefined) {
      criteria.push({ kind: 'range', metric: d.metric, ...(min !== undefined && { min }), ...(max !== undefined && { max }) })
    }
  }
  return { criteria, errors }
}
