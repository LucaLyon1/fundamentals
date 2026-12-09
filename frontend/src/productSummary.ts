/** Phrases de la carte « Le produit en clair » (spec product-structurer) : fonctions pures, une par question et par
 * mécanisme, à partir des faits du produit. Aucun chiffre n'est calculé ici, sauf l'arrondi d'affichage. */
import { formatNumber, formatPercent } from './format'
import type { Archetype, BasketMode, CardType, ObservationFrequency, ProductSummaryCard, TerminalCard } from './terminalTypes'

const NBSP = ' '

export const ARCHETYPE_LABELS: Record<Archetype, string> = {
  autocall_phoenix: 'Autocall Phoenix', athena: 'Athena', barrier_reverse_convertible: 'Reverse convertible à barrière',
  capital_protected_note: 'Note à capital protégé',
}
const MODE_WORDS: Record<BasketMode, string> = {
  single: '', worst_of: 'worst-of', best_of: 'best-of', equally_weighted: 'équipondéré',
}
const PERIODS: Record<ObservationFrequency, string> = {
  monthly: 'chaque mois', quarterly: 'chaque trimestre', semi_annual: 'chaque semestre', annual: 'chaque année',
}

export function maturity(months: number): string {
  if (months % 12) return `${months}${NBSP}mois`
  const n = months / 12
  return `${n}${NBSP}an${n > 1 ? 's' : ''}`
}

const pct = (v: number | null | undefined, decimals = 1) => formatPercent(v, decimals) ?? ''
const level = (v: number | null | undefined) => pct(v, 0)

/** Le sous-jacent qui décide, nommé en clair, et son pronom. */
export function subject(card: ProductSummaryCard): { name: string; pronoun: 'elle' | 'il' } {
  const n = card.underlyings.length
  switch (card.params.basketMode) {
    case 'worst_of': return { name: `la moins performante des ${n} valeurs`, pronoun: 'elle' }
    case 'best_of': return { name: `la plus performante des ${n} valeurs`, pronoun: 'elle' }
    case 'equally_weighted': return { name: 'le panier', pronoun: 'il' }
    default: return { name: card.underlyings[0]?.name ?? card.subjects[0] ?? 'la valeur', pronoun: 'elle' }
  }
}

/** « de » + sous-jacent : « du panier », « de la moins performante… », « de TotalEnergies ». */
function of(name: string): string {
  return name.startsWith('le ') ? `du ${name.slice(3)}` : `de ${name}`
}

/** « que » élidé devant une voyelle : « qu'elle », « qu'il ». */
function que(word: string): string {
  return /^[aeiouéè]/i.test(word) ? `qu’${word}` : `que ${word}`
}

/** Ligne d'identité : mécanisme, mode de panier, maturité et valeurs. */
export function productLine(card: ProductSummaryCard): string {
  const t = card.params
  const tickers = card.underlyings.map((u) => u.ticker).join(', ')
  const mode = MODE_WORDS[t.basketMode]
  return [mode ? `${ARCHETYPE_LABELS[t.archetype]} ${mode}` : ARCHETYPE_LABELS[t.archetype], maturity(t.maturityMonths),
    tickers].join(' · ')
}

/** Ce que l'on reçoit, selon le mécanisme. */
export function receiveSentences(card: ProductSummaryCard): string[] {
  const t = card.params
  const s = card.stats
  const { name, pronoun } = subject(card)
  const period = t.observationFrequency ? PERIODS[t.observationFrequency] : 'à l’échéance'
  const coupon = s.referenceCouponPct == null ? 'un coupon' : `${pct(s.referenceCouponPct)} par an`
  const recall = (who: string) => t.autocallBarrierPct == null ? null
    : `dès ${que(who)} revient à ${level(t.autocallBarrierPct)} de son niveau de départ à une date d’observation`
      + (t.autocallStepDownPct ? `, un seuil qui baisse de ${pct(t.autocallStepDownPct)} à chaque date` : '')
  const lasts = `Il dure au plus ${maturity(t.maturityMonths)}.`
  switch (t.archetype) {
    case 'autocall_phoenix': {
      const early = recall(pronoun)
      return [
        `Vous recevez ${coupon}, versé ${period} tant que ${name} reste au-dessus de ${level(t.couponBarrierPct)} de `
          + 'son niveau de départ.',
        ...(t.memoryCoupon
          ? ['Un coupon manqué est rattrapé à la date suivante où la condition est remplie (effet mémoire).'] : []),
        ...(early ? [`Le produit s’arrête avec le coupon ${early} : c’est le remboursement anticipé.`] : []),
        lasts,
      ]
    }
    case 'athena': {
      const early = recall(name)
      const per = s.referenceCouponPct == null ? 'un coupon' : `${pct(s.referenceCouponPct)} par année écoulée`
      return [
        `Vous recevez ${per}, cumulés et versés en une fois quand le produit s’arrête`
          + (early ? ` : ${early} (remboursement anticipé), ou à l’échéance si ${pronoun} finit au-dessus de son `
            + 'seuil de rappel.' : ', à l’échéance.'),
        lasts,
      ]
    }
    case 'barrier_reverse_convertible': return [
      `Vous recevez ${coupon} quoi qu’il arrive, versé ${period}, pendant ${maturity(t.maturityMonths)}.`,
    ]
    case 'capital_protected_note': {
      const share = s.fairParticipationPct == null ? 'une part' : pct(s.fairParticipationPct, 0)
      return [`Dans ${maturity(t.maturityMonths)}, vous récupérez au moins ${level(t.capitalProtectionFloorPct)} du `
        + `nominal, plus ${share} de la hausse ${of(name)}.`]
    }
  }
}

/** Ce que l'on peut perdre : la protection, puis l'exemple chiffré du mauvais cas. */
export function lossSentences(card: ProductSummaryCard): string[] {
  const t = card.params
  if (t.archetype === 'capital_protected_note') {
    return [`Au pire, vous récupérez ${level(t.capitalProtectionFloorPct)} du nominal à l’échéance.`]
  }
  const { name, pronoun } = subject(card)
  const barrier = level(t.protectionBarrierPct)
  const out = [t.barrierObservation === 'american'
    ? `Le capital est protégé tant que ${name} ne passe jamais sous ${barrier} de son niveau de départ (la barrière `
      + 'de protection), pendant toute la vie du produit.'
    : `Le capital est protégé tant que ${name} finit au-dessus de ${barrier} de son niveau de départ (la barrière `
      + `de protection) ; en dessous, vous perdez autant qu’${pronoun}.`]
  const ex = card.lossExample
  if (ex) {
    const coupon = t.archetype === 'barrier_reverse_convertible' ? ', dernier coupon compris' : ''
    const condition = ex.american ? `Si la barrière a été touchée et que ${name} finit` : `Si ${name} finit`
    out.push(`${condition} à ${formatPercent(ex.performance, 0, true)}, vous récupérez ${pct(ex.redemption, 0)} du `
      + `nominal${coupon}.`)
  }
  return out
}

/** Chiffres clés de la perte et de la durée ; la durée de vie seulement si le produit peut s'arrêter avant. */
export function keyFigures(card: ProductSummaryCard): [string, string][] {
  const s = card.stats
  const out: [string, string][] = [['Risque de perte en capital', pct(s.lossProbability, 0)]]
  if (s.meanLossPct != null) out.push(['Perte moyenne dans ce cas', formatPercent(-Math.abs(s.meanLossPct), 0, true) ?? ''])
  if (s.earlyRecallProbability != null) {
    out.push(['Durée de vie probable', `${formatNumber(s.expectedLifeYears, 1)}${NBSP}an${s.expectedLifeYears >= 2 ? 's' : ''}`])
  }
  return out
}

/** Le prix du coupon (ou de la participation) : juste, au-dessus ou en dessous. */
export function priceSentence(card: ProductSummaryCard): string {
  const t = card.params
  const s = card.stats
  const note = t.archetype === 'capital_protected_note'
  if (s.noFairValue) {
    return note ? 'Aucune participation positive n’équilibre ce produit sur ces valeurs.'
      : 'Aucun coupon positif n’équilibre ce produit sur ces valeurs.'
  }
  if (note) {
    return `${pct(s.fairParticipationPct, 0)} est la participation juste, sans marge de la banque : une offre réelle `
      + 'donnera en général moins.'
  }
  const asked = t.couponRateAnnualPct
  if (asked == null || s.fairCouponPct == null || s.valueAtCouponPct == null) {
    return `${pct(s.fairCouponPct)} est le coupon juste, sans marge de la banque : une offre réelle paiera en général `
      + 'moins.'
  }
  if (Math.abs(asked - s.fairCouponPct) < 0.05) return `${pct(asked)} est le coupon juste, sans marge de la banque.`
  const value = pct(s.valueAtCouponPct)
  return asked > s.fairCouponPct
    ? `${pct(asked)} est au-dessus du coupon juste de ${pct(s.fairCouponPct)} : à ce coupon, le produit vaut ${value} du `
      + 'nominal, moins que les 100 % payés.'
    : `${pct(asked)} est en dessous du coupon juste de ${pct(s.fairCouponPct)} : à ce coupon, le produit vaut ${value} `
      + 'du nominal, l’écart revenant à la banque.'
}

/** Le produit dans le passé : backtest, ou la raison de son absence. */
export function pastSentence(card: ProductSummaryCard): string {
  const b = card.backtest
  if (!b) return `Pas de backtest : ${card.backtestNote ?? 'historique indisponible'}.`
  const first = b.firstLaunch.slice(0, 4)
  const last = b.lastLaunch.slice(0, 4)
  const span = first === last ? `en ${first}` : `de ${first} à ${last}`
  const recall = b.earlyRecallFrequency == null ? ''
    : ` et se serait arrêté par anticipation ${Math.round(b.earlyRecallFrequency)} fois sur 100`
  return `Lancé chaque semaine ${span} (${formatNumber(b.launches, 0)} lancements), le produit aurait fait perdre du `
    + `capital ${Math.round(b.lossFrequency)} fois sur 100${recall}.`
}

/** Morceau de phrase : texte simple, ou terme expliqué. */
export type Part = string | { term: string; text: string }

/** Phrases découpées pour souligner chaque terme expliqué à sa première occurrence dans la carte seulement. */
export function markTerms(texts: string[], terms: string[]): Part[][] {
  const seen = new Set<string>()
  return texts.map((text) => {
    const parts: Part[] = []
    let rest = text
    for (;;) {
      const hits = terms.filter((t) => !seen.has(t))
        .map((term) => ({ term, at: rest.toLowerCase().indexOf(term) }))
        .filter((h) => h.at >= 0)
        .sort((a, b) => a.at - b.at)
      const hit = hits[0]
      if (!hit) break
      seen.add(hit.term)
      if (hit.at > 0) parts.push(rest.slice(0, hit.at))
      parts.push({ term: hit.term, text: rest.slice(hit.at, hit.at + hit.term.length) })
      rest = rest.slice(hit.at + hit.term.length)
    }
    if (rest) parts.push(rest)
    return parts
  })
}

/** Boutons de détail (spec product-structurer, « Boutons de détail ») : carte ajoutée et demande envoyée telle quelle. */
const DETAILS: { label: string; type: CardType; prompt: string }[] = [
  { label: 'Term sheet', type: 'TermSheetCard', prompt: 'Montre la term sheet de ce produit' },
  { label: 'Panier', type: 'BasketCard', prompt: 'Montre le panier de ce produit' },
  { label: 'Stress test', type: 'ScenarioStressCard', prompt: 'Montre le stress test de ce produit' },
  { label: 'Backtest', type: 'BacktestCard', prompt: 'Montre le backtest de ce produit' },
  { label: 'Grille des coupons', type: 'PricingGridCard', prompt: 'Montre la grille des coupons de ce produit' },
  { label: 'Sensibilités', type: 'SensitivityCard', prompt: 'Montre les sensibilités de ce produit' },
]

/** Détails du produit absents du canvas ; Panier seulement avec un panier, Backtest seulement s'il existe. */
export function detailButtons(card: ProductSummaryCard, canvas: TerminalCard[]): { label: string; prompt: string }[] {
  const shown = (type: CardType) => canvas.some((c) => c.type === type && (type === 'BasketCard'
    ? card.basketId != null && 'basketId' in c && c.basketId === card.basketId
    : 'productId' in c && c.productId === card.productId))
  return DETAILS
    .filter((d) => (d.type !== 'BasketCard' || card.basketId != null) && (d.type !== 'BacktestCard' || card.backtest))
    .filter((d) => !shown(d.type))
    .map(({ label, prompt }) => ({ label, prompt }))
}
