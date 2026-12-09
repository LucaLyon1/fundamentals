/** Cartes d'un produit structuré (spec product-structurer) : « Le produit en clair », term sheet, remboursement à
 * maturité, stress. Chiffres calculés par le moteur déterministe ; chaque carte rappelle qu'il s'agit d'une
 * simulation indicative. */
import type { ReactNode } from 'react'
import { niceTicks } from '../../chart'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../../format'
import { PRODUCT_TERMS } from '../../help'
import {
  ARCHETYPE_LABELS, detailButtons, keyFigures, lossSentences, markTerms, maturity, pastSentence, priceSentence,
  productLine, receiveSentences, type Part,
} from '../../productSummary'
import { withCurrency } from '../../terminalLabels'
import { useTooltip } from '../../useTooltip'
import type {
  BasketMode, ObservationFrequency, PayoffDiagramCard, ProductStats, ProductSummaryCard, ProductTerms,
  ScenarioStressCard, StressRow, TermSheetCard,
} from '../../terminalTypes'
import { useTerminalActions } from './structuring'

const NBSP = ' '

const MODE_LABELS: Record<BasketMode, string> = {
  single: 'Valeur seule', worst_of: 'Worst-of', best_of: 'Best-of', equally_weighted: 'Équipondéré',
}
const FREQUENCY_LABELS: Record<ObservationFrequency, string> = {
  monthly: 'Mensuelles', quarterly: 'Trimestrielles', semi_annual: 'Semestrielles', annual: 'Annuelles',
}
/** Paramètres pris par défaut, en clair (noms du moteur). */
const DEFAULT_LABELS: Record<string, string> = {
  basket_mode: 'mode de panier', maturity_months: 'maturité', observation_frequency: 'fréquence',
  autocall_barrier_pct: 'barrière de rappel', autocall_step_down_pct: 'dégressivité',
  coupon_barrier_pct: 'barrière de coupon', memory_coupon: 'effet mémoire', protection_barrier_pct: 'protection',
  barrier_observation: 'observation de la barrière', capital_protection_floor_pct: 'plancher',
}

function Text({ text }: { text: string | null }) {
  return text == null ? <span className="absent">{ABSENT}</span> : <>{text}</>
}

const pct = (v: number | null | undefined, decimals = 1) => formatPercent(v, decimals)
const years = (v: number) => `${formatNumber(v, 1)}${NBSP}an${v >= 2 ? 's' : ''}`

function Disclaimer({ text }: { text: string }) {
  return <p className="term-disclaimer micro">{text}</p>
}

// --- Le produit en clair ------------------------------------------------------------------

/** Terme du métier souligné, expliqué en infobulle au survol et au focus (Échap ferme). */
function Term({ term, text }: { term: string; text: string }) {
  const tip = useTooltip<HTMLSpanElement>()
  return (
    <span ref={tip.anchorRef} className="term-explained" tabIndex={0} aria-describedby={tip.id}
      onMouseEnter={tip.open} onMouseLeave={tip.close} onFocus={tip.open} onBlur={tip.close} onKeyDown={tip.onKeyDown}>
      {text}
      <span role="tooltip" id={tip.id} className="tooltip" hidden={!tip.style} style={tip.style ?? undefined}>
        {PRODUCT_TERMS[term]}
      </span>
    </span>
  )
}

function Sentence({ parts }: { parts: Part[] }) {
  return <>{parts.map((p, i) => (typeof p === 'string' ? p : <Term key={i} term={p.term} text={p.text} />))}</>
}

/** Un bouton par détail du produit absent du canvas ; il envoie sa demande au Terminal, comme une demande tapée.
 * Inactifs pendant un tour ; absents hors de l'onglet Terminal. */
function DetailButtons({ card }: { card: ProductSummaryCard }) {
  const actions = useTerminalActions()
  const buttons = actions ? detailButtons(card, actions.cards) : []
  if (!actions || buttons.length === 0) return null
  return (
    <div className="term-plain-details" role="group" aria-label="Détails du produit">
      <span className="micro">Voir aussi</span>
      {buttons.map((b) => (
        <button key={b.label} type="button" className="term-plain-detail" disabled={actions.running}
          onClick={() => actions.submit(b.prompt)}>{b.label}</button>
      ))}
    </div>
  )
}

/** Quatre questions en phrases courtes (spec product-structurer, « Carte « Le produit en clair » ») : ce que l'on
 * reçoit, ce que l'on peut perdre (chiffres clés et exemple), le prix du coupon, le produit dans le passé. Chaque
 * terme du métier est expliqué à sa première occurrence. */
export function ProductSummaryView({ card }: { card: ProductSummaryCard }) {
  const receive = receiveSentences(card)
  const loss = lossSentences(card)
  const [line, ...rest] = markTerms([productLine(card), ...receive, ...loss, priceSentence(card), pastSentence(card)],
    Object.keys(PRODUCT_TERMS))
  const lossAt = receive.length
  const priceAt = lossAt + loss.length
  return (
    <div className="term-plain">
      <p className="micro term-plain-line"><Sentence parts={line} /></p>
      <section className="term-plain-part" aria-labelledby={`${card.id}-receive`}>
        <h4 id={`${card.id}-receive`} className="term-plain-q">Ce que vous recevez</h4>
        {rest.slice(0, lossAt).map((parts, i) => <p key={i}><Sentence parts={parts} /></p>)}
      </section>
      <section className="term-plain-part" aria-labelledby={`${card.id}-loss`}>
        <h4 id={`${card.id}-loss`} className="term-plain-q">Ce que vous pouvez perdre</h4>
        <dl className="term-kpis">
          {keyFigures(card).map(([label, value]) => (
            <div key={label} className="term-kpi"><dt>{label}</dt><dd className="num">{value}</dd></div>
          ))}
        </dl>
        {rest.slice(lossAt, priceAt).map((parts, i) => <p key={i}><Sentence parts={parts} /></p>)}
      </section>
      <section className="term-plain-part" aria-labelledby={`${card.id}-price`}>
        <h4 id={`${card.id}-price`} className="term-plain-q">Le prix du coupon</h4>
        <p><Sentence parts={rest[priceAt]} /></p>
      </section>
      <section className="term-plain-part" aria-labelledby={`${card.id}-past`}>
        <h4 id={`${card.id}-past`} className="term-plain-q">Dans le passé</h4>
        <p><Sentence parts={rest[priceAt + 1]} /></p>
      </section>
      <DetailButtons card={card} />
      <Disclaimer text={card.disclaimer} />
    </div>
  )
}

// --- Term sheet ---------------------------------------------------------------------------

/** Le chiffre de tête : coupon (ou participation) au pair, et la valeur au coupon demandé. */
function headline(terms: ProductTerms, stats: ProductStats): [string, string | null][] {
  const note = terms.archetype === 'capital_protected_note'
  const fair = note ? stats.fairParticipationPct : stats.fairCouponPct
  const out: [string, string | null][] = [[
    note ? 'Participation au pair' : 'Coupon au pair',
    stats.noFairValue ? 'Aucune valeur positive' : note ? pct(fair) : `${pct(fair)} par an`,
  ]]
  if (terms.couponRateAnnualPct != null && !note) {
    out.push([`Valeur à ${pct(terms.couponRateAnnualPct)}`, pct(stats.valueAtCouponPct)])
  }
  if (stats.earlyRecallProbability != null) out.push(['Rappel anticipé', pct(stats.earlyRecallProbability)])
  out.push(['Perte en capital', pct(stats.lossProbability)])
  if (stats.meanLossPct != null) out.push(['Perte moyenne si perte', pct(stats.meanLossPct)])
  out.push(['Durée de vie moyenne', years(stats.expectedLifeYears)])
  if (stats.couponRatio != null) out.push(['Coupons versés', pct(stats.couponRatio, 0)])
  out.push(['Remboursé P10 · P50 · P90',
    [stats.repaymentP10, stats.repaymentP50, stats.repaymentP90].map((v) => formatNumber(v, 0)).join(' · ') + `${NBSP}%`])
  return out
}

/** Paramètres du produit, dans l'ordre d'une term sheet ; ceux sans objet pour le mécanisme n'apparaissent pas. */
function termRows(card: TermSheetCard): [string, string][] {
  const t = card.params
  const tickers = card.underlyings.map((u) => u.ticker).join(', ')
  const rows: [string, string | null][] = [
    ['Mécanisme', ARCHETYPE_LABELS[t.archetype]],
    ['Sous-jacents', t.basketMode === 'single' ? tickers : `${MODE_LABELS[t.basketMode]} · ${tickers}`],
    ['Maturité', maturity(t.maturityMonths)],
    ['Observations', t.observationFrequency ? FREQUENCY_LABELS[t.observationFrequency] : 'À maturité'],
    ['Barrière de rappel', t.autocallBarrierPct == null ? null
      : `${pct(t.autocallBarrierPct, 0)}${t.autocallStepDownPct ? `, −${pct(t.autocallStepDownPct, 1)} par observation` : ''}`],
    ['Barrière de coupon', t.couponBarrierPct == null ? null
      : `${pct(t.couponBarrierPct, 0)}${t.memoryCoupon ? ', avec effet mémoire' : ''}`],
    ['Protection', t.protectionBarrierPct == null ? null
      : `${pct(t.protectionBarrierPct, 0)}, ${t.barrierObservation === 'american' ? 'observation continue' : 'observée à maturité'}`],
    ['Plancher', t.capitalProtectionFloorPct == null ? null : pct(t.capitalProtectionFloorPct, 0)],
    ['Devise et taux', `${card.rate.currency ?? ABSENT} · ${card.rate.label} ${pct(card.rate.rate, 2)}`],
  ]
  return rows.filter((r): r is [string, string] => r[1] != null)
}

function Schedule({ card }: { card: TermSheetCard }) {
  const rows = card.stats.observations
  const recall = card.params.autocallBarrierPct != null
  const coupon = card.params.couponBarrierPct != null
  return (
    <details className="term-schedule">
      <summary className="micro">Échéancier des observations ({rows.length})</summary>
      <div className="term-table-wrap">
        <table className="term-table">
          <thead>
            <tr>
              <th scope="col">Observation</th>
              {recall && <th scope="col" className="num">Barrière de rappel</th>}
              {coupon && <th scope="col" className="num">Barrière de coupon</th>}
              {recall && <th scope="col" className="num">Rappel</th>}
              <th scope="col" className="num">Coupon</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.index}>
                <th scope="row" className="num">{r.maturity ? `Échéance · ${maturity(r.month)}` : `Mois ${r.month}`}</th>
                {recall && <td className="num"><Text text={pct(r.autocallBarrierPct, 0)} /></td>}
                {coupon && <td className="num"><Text text={pct(r.couponBarrierPct, 0)} /></td>}
                {recall && (
                  <td className="num" title={r.maturity ? 'Probabilité d’aller à maturité' : undefined}>
                    <Text text={pct(r.recallProbability)} />
                  </td>
                )}
                <td className="num"><Text text={pct(r.couponProbability)} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

export function TermSheetView({ card }: { card: TermSheetCard }) {
  const defaults = card.params.defaults.map((d) => DEFAULT_LABELS[d]).filter(Boolean)
  const note = card.params.archetype === 'capital_protected_note'
  return (
    <div className="term-product">
      <dl className="term-kpis term-product-kpis">
        {headline(card.params, card.stats).map(([label, value], i) => (
          <div key={label} className={`term-kpi${i === 0 ? ' is-lead' : ''}`}>
            <dt>{label}</dt>
            <dd className="num"><Text text={value} /></dd>
          </div>
        ))}
      </dl>
      {card.density !== 'compact' && (
        <>
          <dl className="term-terms">
            {termRows(card).map(([label, value]) => (
              <div key={label} className="term-term"><dt>{label}</dt><dd>{value}</dd></div>
            ))}
          </dl>
          {defaults.length > 0 && <p className="micro term-defaults">Par défaut : {defaults.join(', ')}</p>}
          <div className="term-table-wrap">
            <table className="term-table">
              <thead>
                <tr>
                  <th scope="col">Sous-jacent</th>
                  <th scope="col" className="num">Niveau initial</th>
                  <th scope="col" className="num">Vol. 1 an</th>
                  <th scope="col" className="num">Dividende</th>
                </tr>
              </thead>
              <tbody>
                {card.underlyings.map((u) => (
                  <tr key={u.ticker}>
                    <th scope="row"><span className="term-company">{u.name}</span><span className="micro">{u.ticker}</span></th>
                    <td className="num">
                      <Text text={withCurrency(formatNumber(u.initialLevel, 2), u.currency)} />
                      <span className="micro term-level-date">au {formatDate(u.initialDate)}</span>
                    </td>
                    <td className="num"><Text text={pct(u.vol252)} /></td>
                    <td className="num"><Text text={pct(u.dividendYield)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!note && <Schedule card={card} />}
          {card.notes.map((n) => <p key={n} className="micro term-product-note">{n}</p>)}
        </>
      )}
      <Disclaimer text={card.disclaimer} />
    </div>
  )
}

// --- Remboursement à maturité ---------------------------------------------------------------

const PAYOFF = { width: 640, height: 240, top: 14, right: 16, bottom: 28, left: 48 }

/** Repères verticaux : barrières, en performance finale (barrière de 60 % → −40 %). */
function markers(t: ProductTerms): { x: number; label: string }[] {
  const out: { x: number; label: string }[] = []
  if (t.protectionBarrierPct != null) out.push({ x: t.protectionBarrierPct - 100, label: 'Protection' })
  if (t.couponBarrierPct != null && t.couponBarrierPct !== t.protectionBarrierPct) {
    out.push({ x: t.couponBarrierPct - 100, label: 'Coupon' })
  }
  return out.filter((m) => m.x >= -80 && m.x <= 60)
}

export function PayoffView({ card }: { card: PayoffDiagramCard }) {
  const pts = card.points
  const touched = pts.some((p) => p.redemptionTouched != null)
  const values = pts.flatMap((p) => [p.redemption, p.redemptionTouched ?? p.redemption])
  const ticks = niceTicks(0, Math.max(120, ...values), 5)
  const hi = Math.max(ticks.at(-1) ?? 120, ...values)
  const plotW = PAYOFF.width - PAYOFF.left - PAYOFF.right
  const plotH = PAYOFF.height - PAYOFF.top - PAYOFF.bottom
  const x = (perf: number) => PAYOFF.left + ((perf + 80) / 140) * plotW
  const y = (v: number) => PAYOFF.top + (1 - v / (hi || 1)) * plotH
  const path = (get: (p: typeof pts[number]) => number) =>
    pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(p.performance).toFixed(1)},${y(get(p)).toFixed(1)}`).join('')
  const at = (perf: number) => pts.find((p) => p.performance === perf)
  const summary = [-60, -40, -20, 0, 20]
    .map((perf) => at(perf))
    .filter((p) => p != null)
    .map((p) => `${formatPercent(p!.performance, 0, true)} : ${pct(p!.redemption)}`)
    .join(', ')
  const reference = card.params.archetype === 'capital_protected_note'
    ? `Participation au pair de ${pct(card.participationPct)}`
    : `Coupon de référence de ${pct(card.referenceCouponPct)} par an`
  return (
    <figure className="term-chart term-payoff">
      <svg viewBox={`0 0 ${PAYOFF.width} ${PAYOFF.height}`} className="term-chart-svg" role="img"
        aria-label={`Remboursement à maturité selon la performance finale du panier, en % du nominal : ${summary}`}>
        <g className="grid">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAYOFF.left} x2={PAYOFF.width - PAYOFF.right} y1={y(t)} y2={y(t)} />
              <text x={PAYOFF.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{formatNumber(t, 0)}{NBSP}%</text>
            </g>
          ))}
          {[-80, -60, -40, -20, 0, 20, 40, 60].map((perf) => (
            <text key={perf} x={x(perf)} y={PAYOFF.height - 8} textAnchor="middle">{formatPercent(perf, 0, true)}</text>
          ))}
        </g>
        <line className="payoff-nominal" x1={PAYOFF.left} x2={PAYOFF.width - PAYOFF.right} y1={y(100)} y2={y(100)} />
        {markers(card.params).map((m) => (
          <g key={m.label} className="payoff-marker">
            <line x1={x(m.x)} x2={x(m.x)} y1={PAYOFF.top} y2={PAYOFF.top + plotH} />
            <text x={x(m.x) + 4} y={PAYOFF.top + 10}>{m.label}</text>
          </g>
        ))}
        {touched && <path className="line payoff-touched" d={path((p) => p.redemptionTouched ?? p.redemption)} />}
        <path className="line payoff-line" d={path((p) => p.redemption)} />
      </svg>
      <figcaption className="term-legend">
        <span className="term-legend-item"><span className="term-swatch payoff-swatch" aria-hidden="true" />Remboursement final, dernier coupon compris</span>
        {touched && (
          <span className="term-legend-item"><span className="term-swatch payoff-swatch-touched" aria-hidden="true" />Si la barrière a été touchée</span>
        )}
        <span className="micro">{reference}, sans rappel anticipé ni coupons mémorisés</span>
      </figcaption>
      <Disclaimer text={card.disclaimer} />
    </figure>
  )
}

// --- Stress --------------------------------------------------------------------------------

/** Écart au scénario central : défavorable en rouge, favorable en vert, au-delà d'un demi-point. */
function tone(value: number, central: number, higherIsBetter: boolean): string | undefined {
  const d = value - central
  if (Math.abs(d) < 0.5) return undefined
  return (d > 0) === higherIsBetter ? 'tone-good' : 'tone-bad'
}

export function StressView({ card }: { card: ScenarioStressCard }) {
  const central = card.rows.find((r) => r.id === 'central') ?? card.rows[0]
  const recall = card.rows.some((r) => r.earlyRecallProbability != null)
  const reference = card.params.archetype === 'capital_protected_note'
    ? `À la participation au pair de ${pct(card.participationPct)}`
    : `Au coupon de référence de ${pct(card.referenceCouponPct)} par an`
  /** Valeur du scénario, colorée selon son écart au central ; le rappel anticipé n'a pas de sens favorable. */
  const cell = (r: StressRow, field: 'valuePct' | 'earlyRecallProbability' | 'lossProbability',
    higherIsBetter: boolean | null): ReactNode => {
    const v = r[field]
    const c = central[field]
    if (v == null) return <span className="absent">{ABSENT}</span>
    const shade = r === central || c == null || higherIsBetter == null ? undefined : tone(v, c, higherIsBetter)
    return <span className={shade}>{pct(v)}</span>
  }
  return (
    <div className="term-stress">
      <p className="micro">{reference}, même graine pour chaque scénario.</p>
      <div className="term-table-wrap">
        <table className="term-table">
          <thead>
            <tr>
              <th scope="col">Scénario</th>
              <th scope="col" className="num">Valeur du produit</th>
              {recall && <th scope="col" className="num">Rappel anticipé</th>}
              <th scope="col" className="num">Perte en capital</th>
              <th scope="col" className="num">Durée de vie</th>
            </tr>
          </thead>
          <tbody>
            {card.rows.map((r) => (
              <tr key={r.id} className={r === central ? 'is-central' : undefined}>
                <th scope="row">{r.label}</th>
                <td className="num">{cell(r, 'valuePct', true)}</td>
                {recall && <td className="num">{cell(r, 'earlyRecallProbability', null)}</td>}
                <td className="num">{cell(r, 'lossProbability', false)}</td>
                <td className="num">{years(r.expectedLifeYears)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Disclaimer text={card.disclaimer} />
    </div>
  )
}
