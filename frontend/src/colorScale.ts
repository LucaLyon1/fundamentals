/**
 * Échelle de couleur des valeurs connotées (spec screener-table, exigences « Seuils… »).
 * Le cran se calcule sur la valeur non arrondie ; `null` (valeur absente) ne reçoit pas de cran.
 * Les seuils sont exportés pour que les infobulles (help.ts) les citent sans les recopier.
 */
export type Tone = 'very-good' | 'good' | 'neutral' | 'bad' | 'very-bad'

/** Bornes basses des crans favorable, neutre, défavorable et très défavorable (ratio « plus bas = mieux »). */
export const PE_BANDS = [12, 18, 25, 40] as const
export const PEG_BANDS = [1, 1.5, 2, 3] as const
export const EV_EBITDA_BANDS = [6, 10, 14, 20] as const
export const P_CF_BANDS = [8, 12, 20, 30] as const
/** Potentiel (%) : très favorable dès 20, favorable dès 5, défavorable à −5, très défavorable à −20. */
export const UPSIDE_BANDS = { veryGood: 20, good: 5, bad: -5, veryBad: -20 } as const

/** Ratio dont une valeur basse est favorable ; une valeur nulle ou négative est très défavorable. */
function lowerIsBetter(v: number | null, [good, neutral, bad, veryBad]: readonly number[]): Tone | null {
  if (v == null) return null
  if (v <= 0) return 'very-bad'
  if (v < good) return 'very-good'
  if (v < neutral) return 'good'
  if (v < bad) return 'neutral'
  if (v < veryBad) return 'bad'
  return 'very-bad'
}

export const peTone = (v: number | null) => lowerIsBetter(v, PE_BANDS)
export const pegTone = (v: number | null) => lowerIsBetter(v, PEG_BANDS)
export const evToEbitdaTone = (v: number | null) => lowerIsBetter(v, EV_EBITDA_BANDS)
export const priceToCfTone = (v: number | null) => lowerIsBetter(v, P_CF_BANDS)

export function epsTone(v: number | null): Tone | null {
  if (v == null) return null
  return v < 0 ? 'bad' : 'neutral'
}

export function upsideTone(v: number | null): Tone | null {
  if (v == null) return null
  if (v >= UPSIDE_BANDS.veryGood) return 'very-good'
  if (v >= UPSIDE_BANDS.good) return 'good'
  if (v > UPSIDE_BANDS.bad) return 'neutral'
  if (v > UPSIDE_BANDS.veryBad) return 'bad'
  return 'very-bad'
}

// --- Données approfondies (spec stock-page, « Seuils… ») ------------------------------------------

/** Bornes basses (en %) des crans très favorable, favorable, neutre et défavorable ; en dessous : très défavorable. */
export const GROWTH_BANDS = [15, 5, 0, -10] as const
export const OPERATING_MARGIN_BANDS = [25, 15, 5, 0] as const
export const PROFIT_MARGIN_BANDS = [20, 10, 3, 0] as const
export const ROE_BANDS = [20, 12, 5, 0] as const
/** Dette / fonds propres : favorable jusqu'à 0,5, neutre jusqu'à 1,5, défavorable jusqu'à 3. */
export const DEBT_TO_EQUITY_BANDS = { good: 0.5, neutral: 1.5, bad: 3 } as const
/** Bêta : favorable sous 0,8, défavorable dès 1,3, très défavorable dès 1,8. */
export const BETA_BANDS = { good: 0.8, bad: 1.3, veryBad: 1.8 } as const

/** Indicateur dont une valeur haute est favorable (bornes basses décroissantes, inclusives). */
function higherIsBetter(v: number | null, [veryGood, good, neutral, bad]: readonly number[]): Tone | null {
  if (v == null) return null
  if (v >= veryGood) return 'very-good'
  if (v >= good) return 'good'
  if (v >= neutral) return 'neutral'
  if (v >= bad) return 'bad'
  return 'very-bad'
}

export const growthTone = (v: number | null) => higherIsBetter(v, GROWTH_BANDS)
export const operatingMarginTone = (v: number | null) => higherIsBetter(v, OPERATING_MARGIN_BANDS)
export const profitMarginTone = (v: number | null) => higherIsBetter(v, PROFIT_MARGIN_BANDS)
export const roeTone = (v: number | null) => higherIsBetter(v, ROE_BANDS)

export function debtToEquityTone(v: number | null): Tone | null {
  if (v == null) return null
  if (v < 0) return 'very-bad' // fonds propres négatifs
  if (v <= DEBT_TO_EQUITY_BANDS.good) return 'good'
  if (v <= DEBT_TO_EQUITY_BANDS.neutral) return 'neutral'
  if (v <= DEBT_TO_EQUITY_BANDS.bad) return 'bad'
  return 'very-bad'
}

export const fcfTone = (v: number | null): Tone | null => (v == null ? null : v < 0 ? 'bad' : 'neutral')

export function betaTone(v: number | null): Tone | null {
  if (v == null) return null
  if (v < BETA_BANDS.good) return 'good'
  if (v < BETA_BANDS.bad) return 'neutral'
  if (v < BETA_BANDS.veryBad) return 'bad'
  return 'very-bad'
}

/** Crans « plus haut = plus défavorable » : bornes basses des crans favorable, neutre, défavorable, très défavorable. */
function higherIsWorse(v: number | null, [good, neutral, bad, veryBad]: readonly number[]): Tone | null {
  if (v == null) return null
  if (v < good) return 'very-good'
  if (v < neutral) return 'good'
  if (v < bad) return 'neutral'
  if (v < veryBad) return 'bad'
  return 'very-bad'
}

/** Onglet Macro, valorisation : centile historique (plus haut = plus cher). Très favorable sous 10, très défavorable
 * dès 90. */
export const VALUATION_PERCENTILE_BANDS = [10, 25, 75, 90] as const
/** Onglet Macro, stress : écart high yield en % comme dans l'API (3,5 = 350 pb ; tension dès 500 pb). */
export const STRESS_BANDS: Record<string, readonly number[]> = { 'hy-spread': [2.5, 3.5, 5, 7] }

export const valuationTone = (percentile: number | null) => higherIsWorse(percentile, VALUATION_PERCENTILE_BANDS)
export const stressTone = (id: string, v: number | null) => (STRESS_BANDS[id] ? higherIsWorse(v, STRESS_BANDS[id]) : null)

/**
 * Facteurs de risque du profil d'un produit (spec product-diagnosis) : faible en Favorable, modéré en Neutre, élevé en
 * Très défavorable. Les notes viennent de l'API ; seule la volatilité de chaque sous-jacent est notée ici, aux mêmes
 * seuils que la volatilité moyenne (faible sous 25 %, élevée au-dessus de 35 %).
 */
export const RISK_TONES: Record<0 | 1 | 2, Tone> = { 0: 'good', 1: 'neutral', 2: 'very-bad' }
export const VOLATILITY_RISK_BANDS = [25, 35] as const
export function volatilityRiskTone(v: number | null): Tone | null {
  if (v == null) return null
  return RISK_TONES[v < VOLATILITY_RISK_BANDS[0] ? 0 : v > VOLATILITY_RISK_BANDS[1] ? 2 : 1]
}
