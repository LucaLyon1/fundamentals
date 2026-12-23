import type { ReactNode } from 'react'
import type {
  BasketSummary, ProductConfig, ProductDiagnosis as Diagnosis, ProductProfile, ProductUnderlying, RiskFactor, WorstOfRisk,
} from '../api'
import { pegTone, RISK_TONES, upsideTone, VOLATILITY_RISK_BANDS, volatilityRiskTone } from '../colorScale'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../format'
import {
  DIVIDEND_SOURCE_LABELS, formatLife, maturityTerms, measureOf, PRODUCT_DISCLAIMER, productGate, type ProductState,
} from '../product'
import type { ProductStats } from '../terminalTypes'
import { useProductDiagnosis } from '../useProduct'
import { Link } from './Link'
import { ScheduleChart } from './ProductCharts'

const absent = <span className="absent">{ABSENT}</span>
const text = (value: string | null) => value ?? absent
const prob = (v: number | null | undefined) => text(formatPercent(v, 1))
const level = (v: number | null) => formatPercent(v, v != null && !Number.isInteger(v) ? 1 : 0)
const tone = (t: string | null) => (t ? `num tone-${t}` : 'num')

/** Pas de produit calculable : la raison, et le chemin du sous-onglet Produit. */
export function ProductRedirect({ reason }: { reason: string }) {
  return (
    <section className="panel product-redirect" role="status">
      <p className="empty">{reason}</p>
      <Link to="/structuration" className="product-redirect-link">Aller au sous-onglet Produit</Link>
    </section>
  )
}

/** Sous-onglet Diagnostic (spec product-diagnosis) : Panier, Risque worst-of, Produit, dans l'ordre de lecture. */
export function ProductDiagnosis({ state, config }: { state: ProductState; config: ProductConfig }) {
  const { diagnosis, error, stale, retry } = useProductDiagnosis(state, config)
  const gate = productGate(state, config)
  if (gate) return <ProductRedirect reason={gate} />
  if (error && !diagnosis) {
    return <p className="topbar-error" role="alert">Diagnostic indisponible : {error} <button type="button" onClick={retry}>Réessayer</button></p>
  }
  if (!diagnosis) return <p className="empty" role="status">Diagnostic…</p>
  if (diagnosis.error) return <ProductRedirect reason={`Produit impossible à calculer : ${diagnosis.error}.`} />
  const factors = factorTones(diagnosis.profile)
  return (
    <div className={`product-diagnosis${stale ? ' is-stale' : ''}`} aria-busy={stale}>
      {error && <p className="topbar-error" role="alert">Diagnostic indisponible : {error} <button type="button" onClick={retry}>Réessayer</button></p>}
      {diagnosis.profile && <ProfileSection profile={diagnosis.profile} worstOf={diagnosis.terms.basketMode === 'worst_of'} />}
      {diagnosis.basket && <BasketSection basket={diagnosis.basket} underlyings={diagnosis.underlyings} factors={factors}
        finding={basketFinding(diagnosis.profile)} />}
      {diagnosis.riskWorstOf && <RiskSection risk={diagnosis.riskWorstOf} underlyings={diagnosis.underlyings} factors={factors} />}
      {diagnosis.stats && <ProductSection diagnosis={diagnosis} stats={diagnosis.stats} factors={factors} />}
    </div>
  )
}

function Kpi({ label, value, note, className }: { label: string; value: ReactNode; note?: ReactNode; className?: string }) {
  return (
    <dl className="product-kpi">
      <dt className="group-title">{label}</dt>
      <dd className={`product-kpi-value num ${className ?? ''}`}>{value}</dd>
      {note && <dd className="micro product-kpi-note">{note}</dd>}
    </dl>
  )
}

/** Carte d'indicateur : chiffres en tête, barre éventuelle en pied, alignée d'une carte à l'autre. */
function Card({ children, bar, className }: { children: ReactNode; bar?: ReactNode; className?: string }) {
  return (
    <div className={`diag-card${className ? ` ${className}` : ''}`}>
      {children}
      {bar && <div className="diag-card-bar" aria-hidden="true">{bar}</div>}
    </div>
  )
}

const clampPct = (v: number, max: number) => Math.min(100, Math.max(0, (v / max) * 100))

/** Barre pleine de 0 à `max`, dans la couleur `tone` (classe), Texte 3 sinon. */
function Meter({ value, max, tone: toneClass }: { value: number | null; max: number; tone?: string | null }) {
  return (
    <span className="diag-track">
      {value != null && <span className={`diag-fill ${toneClass ?? ''}`} style={{ width: `${clampPct(value, max)}%` }} />}
    </span>
  )
}

/** Barre d'un facteur noté : trois zones teintées à ses seuils, le point de la valeur dans la couleur de sa note. */
function Gauge({ value, max, cuts, zones, level: note }: {
  value: number; max: number; cuts: readonly [number, number]; zones: readonly [string, string, string]; level: 0 | 1 | 2
}) {
  const a = clampPct(cuts[0], max)
  const b = clampPct(cuts[1], max)
  return (
    <span className="diag-gauge">
      <span className={`diag-zone tone-${zones[0]}`} style={{ left: 0, width: `${a}%` }} />
      <span className={`diag-zone tone-${zones[1]}`} style={{ left: `${a}%`, width: `${b - a}%` }} />
      <span className={`diag-zone tone-${zones[2]}`} style={{ left: `${b}%`, width: `${100 - b}%` }} />
      <span className={`diag-dot tone-${RISK_TONES[note]}`} style={{ left: `${clampPct(value, max)}%` }} />
    </span>
  )
}

// --- Profil du produit (spec product-diagnosis) -------------------------------------------------

type FactorTones = Partial<Record<RiskFactor['id'], string>>

/** Classe de couleur de chaque facteur noté, pour colorer ses valeurs dans toutes les sections. */
function factorTones(profile: ProductProfile | null): FactorTones {
  return Object.fromEntries((profile?.factors ?? []).map((f) => [f.id, `tone-${RISK_TONES[f.level]}`]))
}

const PROFILE_LABELS = { prudent: 'Prudent', balanced: 'Équilibré', aggressive: 'Agressif' } as const
const PROFILE_TONES = { prudent: 'good', balanced: 'neutral', aggressive: 'very-bad' } as const
const FACTOR_NAMES = { volatility: 'Volatilité 1 an moyenne', correlation: 'Corrélation moyenne', loss: 'Perte en capital' } as const
const LEVEL_WORDS = ['faible', 'modérée', 'élevée'] as const
const CORRELATION_WORDS = ['risque faible', 'risque modéré', 'risque élevé'] as const

function factorValue(f: RiskFactor) {
  return f.id === 'correlation' ? formatNumber(f.value, 2) : formatPercent(f.value, 1)
}

/** Échelle de la barre de chaque facteur : plage, seuils du profil, couleur de chaque zone. */
const FACTOR_SCALES = {
  volatility: { max: 60, cuts: VOLATILITY_RISK_BANDS, zones: ['good', 'neutral', 'very-bad'] },
  correlation: { max: 1, cuts: [0.3, 0.6], zones: ['very-bad', 'neutral', 'good'] }, // worst-of
  loss: { max: 100, cuts: [10, 25], zones: ['good', 'neutral', 'very-bad'] },
} as const

function ProfileSection({ profile, worstOf }: { profile: ProductProfile; worstOf: boolean }) {
  return (
    <section className="panel product-profile" aria-labelledby="diagnosis-profile">
      <h2 className="section-title" id="diagnosis-profile">Profil du produit</h2>
      <ProfileCards profile={profile} worstOf={worstOf} />
      <p className="micro product-profile-rule">
        Chaque facteur compte 0 (faible), 1 (modéré) ou 2 (élevé) : 0 ou 1 point, Prudent ; 2 ou 3, Équilibré ; 4 et plus,
        Agressif. Une perte en capital de plus de 25 % rend toujours le produit Agressif. Volatilité : faible sous 25 %,
        élevée au-dessus de 35 % ; corrélation : pour un worst-of, risque faible à 0,6 ou plus, élevé sous 0,3, et l’inverse
        pour un panier équipondéré (forte, elle diversifie moins) ; perte en capital : faible sous 10 %, élevée au-dessus de
        25 %.
      </p>
    </section>
  )
}

/**
 * Cartes du profil (verdict puis facteurs), reprises par la Comparaison. `worstOf` : sens de la barre de corrélation
 * (risque sous 0,3 pour un worst-of, à 0,6 et plus sinon). `aligned` : chaque facteur à sa place, la corrélation d'une
 * valeur seule gardant sa carte, pour que les rangées de produits restent alignées.
 */
export function ProfileCards({ profile, worstOf, aligned = false }: {
  profile: ProductProfile; worstOf: boolean; aligned?: boolean
}) {
  const tone = PROFILE_TONES[profile.label]
  const max = 2 * profile.factors.length
  return (
      <div className="diag-cards">
        <Card className="product-profile-verdict" bar={(
          <span className="diag-score">
            {Array.from({ length: max }, (_, i) => <span key={i} className={i < profile.score ? `tone-${tone}` : undefined} />)}
          </span>
        )}>
          <p className="group-title">Profil</p>
          <p className={`product-profile-label tone-${tone}`}>{PROFILE_LABELS[profile.label]}</p>
          <p className="micro product-profile-score">{profile.score} point{profile.score > 1 ? 's' : ''} sur {max}</p>
        </Card>
        <ul className="product-factors">
          {(aligned ? (['volatility', 'correlation', 'loss'] as const) : profile.factors.map((f) => f.id)).map((id) => {
            const f = profile.factors.find((x) => x.id === id)
            if (!f) {
              return (
                <li key={id} className="diag-card product-factor">
                  <span className="group-title product-factor-name">{FACTOR_NAMES[id]}</span>
                  <span className="num product-factor-value">{absent}</span>
                  <span className="product-factor-level micro">non notée : valeur seule</span>
                </li>
              )
            }
            return (
            <li key={f.id} className="diag-card product-factor">
              <span className="group-title product-factor-name">{FACTOR_NAMES[f.id]}</span>
              <span className={`num product-factor-value tone-${RISK_TONES[f.level]}`}>{factorValue(f)}</span>
              <span className={`product-factor-level tone-${RISK_TONES[f.level]}`}>
                {(f.id === 'correlation' ? CORRELATION_WORDS : LEVEL_WORDS)[f.level]}
              </span>
              <span className="diag-card-bar" aria-hidden="true">
                <Gauge value={f.value} level={f.level} {...FACTOR_SCALES[f.id]}
                  zones={f.id === 'correlation' && !worstOf ? DIVERSIFICATION_ZONES : FACTOR_SCALES[f.id].zones} />
              </span>
            </li>
            )
          })}
        </ul>
      </div>
  )
}

/** Une probabilité en clair, pour les constats : « 7 fois sur 10 ». */
function outOfTen(p: number) {
  const n = Math.round(p / 10)
  return n === 0 ? 'moins d’une fois sur 10' : `${n} fois sur 10`
}

/** Constat d'une section : la phrase qui dit ce que montrent ses chiffres, sous son titre. */
function Finding({ children }: { children: ReactNode }) {
  return <p className="product-finding">{children}</p>
}

const VOLATILITY_FINDINGS = ['peu volatil', 'moyennement volatil', 'volatil'] as const
/** Panier équipondéré : une corrélation forte est le risque (moins de diversification). */
const DIVERSIFICATION_ZONES = ['good', 'neutral', 'very-bad'] as const

/** Corrélation nommée par sa valeur, aux seuils du profil : sa note dépend du mode de panier, pas ce mot. */
function correlationFinding(v: number) {
  return v >= 0.6 ? 'très corrélé' : v < 0.3 ? 'peu corrélé' : 'moyennement corrélé'
}

function basketFinding(profile: ProductProfile | null) {
  const factor = (id: RiskFactor['id']) => profile?.factors.find((f) => f.id === id)
  const vol = factor('volatility')?.level
  const corr = factor('correlation')?.value
  if (vol == null) return null
  return `Panier ${VOLATILITY_FINDINGS[vol]}${corr != null ? ` et ${correlationFinding(corr)}` : ''}.`
}

const METHODS = { daily: 'Rendements quotidiens', weekly: 'Rendements hebdomadaires' } as const

function Company({ u }: { u: ProductUnderlying }) {
  return (
    <th scope="row" className="product-name">
      <span className="company">
        <span className="company-name">{u.name}</span>
        <span className="micro">{u.ticker}</span>
      </span>
    </th>
  )
}

function BasketSection({ basket, underlyings, factors, finding }: {
  basket: BasketSummary; underlyings: ProductUnderlying[]; factors: FactorTones; finding: string | null
}) {
  const n = basket.sectors.length
  const indices = basket.indexCount
  // Un indice ne compte pas dans les secteurs ; un panier d'indices seuls ne dit que leur nombre.
  const composition = [
    ...(n > 0 || indices === 0 ? [`${n} secteur${n > 1 ? 's' : ''}${n > 0 ? ` : ${basket.sectors.join(', ')}` : ''}`] : []),
    ...(indices > 0 ? [`${indices} indice${indices > 1 ? 's' : ''}`] : []),
  ].join(' · ')
  return (
    <section className="panel" aria-labelledby="diagnosis-basket">
      <h2 className="section-title" id="diagnosis-basket">Panier</h2>
      {finding && <Finding>{finding}</Finding>}
      <div className="diag-cards">
        <Card><Kpi label="Vol. 1 an moyenne" value={text(formatPercent(basket.meanVol252, 1))} className={factors.volatility} /></Card>
        <Card><Kpi label="Corrélation moyenne" value={text(formatNumber(basket.meanCorrelation, 2))} className={factors.correlation}
          note={basket.meanCorrelation != null ? `${METHODS[basket.correlationMethod]} · ${basket.correlationWindow}` : 'Une seule valeur'} /></Card>
        <Card><Kpi label="Dividende moyen" value={text(formatPercent(basket.meanDividendYield, 1))} /></Card>
        <Card><Kpi label="Potentiel moyen" value={text(formatPercent(basket.meanUpsidePct, 1, true))}
          className={upsideTone(basket.meanUpsidePct) ? `tone-${upsideTone(basket.meanUpsidePct)}` : ''}
          note={basket.upsideCount < basket.count ? `sur ${basket.upsideCount} valeur${basket.upsideCount > 1 ? 's' : ''}` : undefined} /></Card>
      </div>
      <p className="product-sectors">{composition}</p>
      <div className="term-table-wrap">
        <table className="term-table product-table">
          <thead>
            <tr>
              <th scope="col">Société</th>
              <th scope="col">Secteur</th>
              <th scope="col" className="num">Vol. 1 an</th>
              <th scope="col" className="num">PEG</th>
              <th scope="col" className="num">DIV%</th>
              <th scope="col" className="num">Potentiel</th>
            </tr>
          </thead>
          <tbody>
            {underlyings.map((u) => (
              <tr key={u.ticker}>
                <Company u={u} />
                <td className="product-sector">{u.kind === 'index' ? 'Indice' : text(u.sector)}</td>
                <td className={tone(volatilityRiskTone(u.vol252))}>{text(formatPercent(u.vol252, 1))}</td>
                <td className={u.kind === 'index' ? 'num' : tone(pegTone(u.peg))}>
                  {u.kind === 'index' ? text(null) : text(formatNumber(u.peg, 1))}
                </td>
                <td className="num">
                  {text(formatPercent(u.dividendYield ?? 0, 1))}
                  {u.dividendSource && <p className="micro product-dividend-source">{DIVIDEND_SOURCE_LABELS[u.dividendSource]}</p>}
                </td>
                <td className={u.kind === 'index' ? 'num' : tone(upsideTone(u.upsidePct))}>
                  {u.kind === 'index' ? text(null) : text(formatPercent(u.upsidePct, 1, true))}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function RiskSection({ risk, underlyings, factors }: { risk: WorstOfRisk; underlyings: ProductUnderlying[]; factors: FactorTones }) {
  const byTicker = new Map(underlyings.map((u) => [u.ticker, u]))
  const worst = risk.worstBelowProtectionProbability
  return (
    <section className="panel" aria-labelledby="diagnosis-risk">
      <h2 className="section-title" id="diagnosis-risk">Risque worst-of</h2>
      {worst != null && risk.meanRisk != null && (
        <Finding>
          La moins performante finit sous la protection {outOfTen(worst)} ; une valeur prise seule, {outOfTen(risk.meanRisk)}.
        </Finding>
      )}
      <p className="micro product-risk-legend">
        Probabilités simulées. Sous la protection : performance de la valeur à l’échéance sous {level(risk.protectionBarrierPct)},
        que le produit ait été rappelé ou non. La moins performante : à la fin de vie du produit, rappel ou échéance.
      </p>
      <div className="term-table-wrap">
        <table className="term-table product-risk-table">
          <thead>
            <tr>
              <th scope="col">Société</th>
              <th scope="col" className="num">Sous la protection</th>
              <th scope="col" className="num">La moins performante</th>
            </tr>
          </thead>
          <tbody>
            {risk.assets.map((a) => {
              const u = byTicker.get(a.ticker)
              return (
                <tr key={a.ticker}>
                  {u ? <Company u={u} /> : <th scope="row">{a.ticker}</th>}
                  <td className="num">{prob(a.belowProtectionProbability)}</td>
                  <td className="num">{prob(a.worstProbability)}</td>
                </tr>
              )
            })}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">Risque moyen des valeurs</th>
              <td className="num">{prob(risk.meanRisk)}</td>
              <td />
            </tr>
            <tr>
              <th scope="row">Risque du panier : la moins performante sous la protection</th>
              <td className="num">{prob(worst)}</td>
              <td />
            </tr>
            <tr>
              <th scope="row">Perte en capital du produit</th>
              <td className={`num ${factors.loss ?? ''}`}>{prob(risk.lossProbability)}</td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  )
}

function ProductSection({ diagnosis, stats, factors }: { diagnosis: Diagnosis; stats: ProductStats; factors: FactorTones }) {
  const t = diagnosis.terms
  const life = formatLife(stats.expectedLifeYears)
  const user = t.couponRateAnnualPct != null
  const phoenix = t.archetype === 'autocall_phoenix'
  const measure = measureOf(t.archetype)
  const recall = stats.earlyRecallProbability
  const coupons = stats.observations.some((r) => r.couponProbability != null)
  return (
    <section className="panel" aria-labelledby="diagnosis-product">
      <h2 className="section-title" id="diagnosis-product">Produit</h2>
      <Finding>
        {recall != null ? <>Rappelé avant l’échéance {outOfTen(recall)} ; perte</> : 'Perte'} en capital {outOfTen(stats.lossProbability)}.
      </Finding>
      <div className="diag-cards">
        <Card>
          <dl className="product-kpi product-life">
            <dt className="group-title">Durée de vie espérée</dt>
            <dd className="product-kpi-value num">{life.years}</dd>
            <dd className="micro product-kpi-note num">{life.months}</dd>
          </dl>
        </Card>
        <Card>
          {measure === 'coupon' && (
            <Kpi label={user ? 'Coupon saisi' : 'Coupon au pair'}
              value={stats.referenceCouponPct != null && (user || !stats.noFairValue) ? `${formatPercent(stats.referenceCouponPct, 2)} par an` : 'aucun'} />
          )}
          {measure === 'participation' && (
            <Kpi label="Participation au pair" value={stats.fairParticipationPct != null ? formatPercent(stats.fairParticipationPct, 2) : 'aucune'} />
          )}
          {measure === 'price' && <Kpi label="Prix juste" value={text(formatPercent(stats.fairPricePct, 2))} />}
        </Card>
        {recall != null && (
        <Card className="diag-split" bar={(
          <span className="diag-split-bar">
            <span className="is-recall" style={{ flexBasis: `${recall}%` }} />
            <span className="is-maturity" style={{ flexBasis: `${100 - recall}%` }} />
          </span>
        )}>
          <Kpi label="Rappel anticipé" value={prob(recall)} />
          <Kpi label="Aller à l’échéance" value={prob(100 - recall)} />
        </Card>
        )}
        <Card bar={<Meter value={stats.lossProbability} max={100} tone={factors.loss} />}>
          <Kpi label="Perte en capital" value={prob(stats.lossProbability)} className={factors.loss} />
        </Card>
        {stats.protectionBreachProbability != null && (
          <Card>
            <Kpi label={t.archetype === 'bonus_certificate' ? 'Barrière du bonus touchée' : 'Protection franchie'}
              value={prob(stats.protectionBreachProbability)} />
          </Card>
        )}
        {stats.knockOutProbability != null && (
          <Card><Kpi label="Barrière désactivante touchée" value={prob(stats.knockOutProbability)} /></Card>
        )}
        <Card>
          <Kpi label="Perte moyenne en cas de perte" value={text(formatPercent(stats.meanLossPct, 1))} />
        </Card>
        {stats.couponRatio != null && (
          <Card bar={<Meter value={stats.couponRatio} max={100} />}>
            <Kpi label="Part des coupons versés" value={prob(stats.couponRatio)} />
          </Card>
        )}
        <Card>
          <Kpi label="Total remboursé · P10 · P50 · P90"
            value={[stats.repaymentP10, stats.repaymentP50, stats.repaymentP90].map((v) => formatPercent(v, 0)).join(' · ')} />
        </Card>
      </div>
      <div className="product-schedule-block">
        <p className="group-title">Échéancier des probabilités</p>
        {t.observationFrequency && <ScheduleChart rows={stats.observations} phoenix={phoenix} />}
        <details className="product-schedule-table">
          <summary className="micro">Voir le tableau</summary>
          <table className="term-table product-schedule product-probabilities">
            <thead>
              <tr>
                <th scope="col" className="num">N°</th>
                <th scope="col" className="num">Mois</th>
                <th scope="col" className="num">{recall != null ? 'Rappel' : 'Paiement'}</th>
                {phoenix && <th scope="col" className="num">Coupon</th>}
                {recall != null && <th scope="col" className="num">Prob. rappel</th>}
                {coupons && <th scope="col" className="num">Prob. coupon</th>}
              </tr>
            </thead>
            <tbody>
              {stats.observations.map((r) => (
                <tr key={r.index} className={r.maturity ? 'product-maturity' : undefined}>
                  <td className="num">{r.index}</td>
                  <td className="num">{r.month}</td>
                  {r.maturity
                    ? <td colSpan={phoenix ? 2 : 1} className="num">Échéance{recall == null ? ` · ${maturityTerms(t)}` : ''}</td>
                    : (
                      <>
                        <td className="num">{recall != null ? level(r.autocallBarrierPct) : 'Coupon'}</td>
                        {phoenix && <td className="num">{level(r.couponBarrierPct)}</td>}
                      </>
                    )}
                  {recall != null && <td className="num">{prob(r.recallProbability)}</td>}
                  {coupons && <td className="num">{prob(r.couponProbability)}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </details>
        {recall != null && <p className="micro product-schedule-legend">À l’échéance, la probabilité de rappel est celle d’y arriver.</p>}
      </div>
      <p className="micro product-source">
        Simulation de référence : 5 000 trajectoires, {measure === 'price' ? 'au prix juste'
          : measure === 'participation' ? 'à la participation au pair' : `au coupon ${user ? 'saisi' : 'au pair'}`}
        {diagnosis.provenance?.asOf && <> · historiques au <span className="num">{formatDate(diagnosis.provenance.asOf)}</span></>}
      </p>
      <p className="micro product-disclaimer">{PRODUCT_DISCLAIMER}</p>
    </section>
  )
}

