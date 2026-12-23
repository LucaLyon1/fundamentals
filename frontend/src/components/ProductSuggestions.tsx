import { useEffect, useState } from 'react'
import { ApiError, fetchSuggestions, priceProduct, type ProductConfig, type Suggestion, type SuggestionSort } from '../api'
import { pegTone, upsideTone } from '../colorScale'
import { ABSENT, formatNumber, formatPercent } from '../format'
import { MAX_UNDERLYINGS, measureOf, productRequest, type ProductState, type UnderlyingPick } from '../product'
import { PRICE_DEBOUNCE_MS } from '../useProduct'
import { useDebounced } from '../useScreener'

const SORTS: Record<SuggestionSort, string> = {
  correlation: 'Corrélation la plus faible', correlation_high: 'Corrélation la plus élevée', peg: 'PEG le plus bas', upside: 'Potentiel le plus haut',
}
const absent = <span className="absent">{ABSENT}</span>
const tone = (t: string | null) => (t ? `num tone-${t}` : 'num')
/** Mot de la mesure au pair (bouton « … si ajoutée ») et raison quand il n'y en a pas. */
const MEASURE_WORDS = {
  coupon: ['Coupon', 'aucun coupon positif au pair'],
  participation: ['Participation', 'aucune participation positive au pair'],
  price: ['Prix', 'pas de prix juste'],
} as const
const duration = (m: number) => (m % 12 ? `${m} mois` : `${m / 12} an${m >= 24 ? 's' : ''}`)
const STEP = 3 // suggestions affichées trois par trois
const OPEN_KEY = 'fundamentals.suggestions.open'
/** Zone repliée par défaut ; le choix est gardé dans le navigateur (spec underlying-suggestions). */
function savedOpen(): boolean {
  try { return localStorage.getItem(OPEN_KEY) === 'true' } catch { return false }
}
const pick = (s: Suggestion): UnderlyingPick => ({ ticker: s.ticker, name: s.name, exchange: null, kind: s.kind })
/** Tris d'un panier d'indices : PEG et potentiel n'existent pas pour un indice. */
const INDEX_SORTS: SuggestionSort[] = ['correlation', 'correlation_high']

type Coupon = { loading: true } | { loading: false; coupon: number | null; error: string | null }
interface Answer { key: string; suggestions: Suggestion[] | null; error: string | null }

/**
 * Zone « Suggestions pour ce panier » du panneau Sous-jacents (spec underlying-suggestions), repliée par défaut et sans
 * appel au serveur tant qu'elle l'est : neuf valeurs de l'univers à ajouter au panier, affichées trois par trois,
 * recalculées à chaque changement du panier, de la maturité, du tri ou du filtre. « Coupon si ajoutée » reprend le
 * calcul du produit avec la valeur en plus ; son résultat vaut pour le produit en cours, et disparaît quand il change.
 * `fair` : mesure au pair en cours (coupon, participation ou prix juste), base de l'écart en points.
 */
export function ProductSuggestions({ config, state, fair, onAdd }: {
  config: ProductConfig; state: ProductState; fair: number | null; onAdd: (pick: UnderlyingPick) => unknown
}) {
  const [word, none] = MEASURE_WORDS[measureOf(state.draft.archetype)]
  const [sort, setSort] = useState<SuggestionSort>('correlation')
  const [solid, setSolid] = useState(true)
  const [large, setLarge] = useState(true)
  const [more, setMore] = useState<{ key: string; shown: number } | null>(null)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [coupons, setCoupons] = useState<Record<string, Coupon>>({})
  const [open, setOpen] = useState(savedOpen)
  const toggle = () => {
    setOpen(!open)
    try { localStorage.setItem(OPEN_KEY, String(!open)) } catch { /* stockage indisponible : choix pour la session */ }
  }
  const count = state.underlyings.length
  // Panier fait uniquement d'indices : le serveur propose d'autres indices, sans filtre de fondamentaux ni de taille.
  const indices = count > 0 && state.underlyings.every((u) => u.kind === 'index')
  const shownSort = indices && !INDEX_SORTS.includes(sort) ? 'correlation' : sort
  const request = productRequest(state, config)
  const maturity: number | null = request ? JSON.parse(request).params.maturityMonths : null
  const key = count > 0 && count < MAX_UNDERLYINGS && maturity != null
    ? JSON.stringify({ tickers: state.underlyings.map((u) => u.ticker), maturity, sort: shownSort, solid, large }) : null
  const sent = useDebounced(open ? key : null, PRICE_DEBOUNCE_MS)
  useEffect(() => {
    if (sent == null) return
    const body = JSON.parse(sent)
    const controller = new AbortController()
    fetchSuggestions(body.tickers, body.maturity, body.sort, body.solid, body.large, controller.signal)
      .then((r) => setAnswer({ key: sent, suggestions: r.suggestions, error: null }))
      .catch((e: Error) => {
        if (!controller.signal.aborted) {
          setAnswer({ key: sent, suggestions: null, error: e instanceof ApiError ? e.message : 'Suggestions indisponibles.' })
        }
      })
    return () => controller.abort()
  }, [sent])

  const tryCoupon = (s: Suggestion) => {
    const next = productRequest({ ...state, underlyings: [...state.underlyings, pick(s)] }, config)
    if (!next || !request) return
    const id = `${request}|${s.ticker}`
    const done = (coupon: number | null, error: string | null) =>
      setCoupons((c) => ({ ...c, [id]: { loading: false, coupon, error } }))
    setCoupons((c) => ({ ...c, [id]: { loading: true } }))
    const { tickers, params } = JSON.parse(next)
    priceProduct(tickers, params)
      .then((p) => done(p.fairCouponPct ?? p.fairParticipationPct ?? p.fairPricePct, p.error ?? (p.noFairValue ? none : null)))
      .catch((e: Error) => done(null, e instanceof ApiError ? e.message : 'calcul impossible'))
  }

  let body
  if (count === 0) body = <p className="empty">Ajoutez une valeur pour recevoir des suggestions.</p>
  else if (count >= MAX_UNDERLYINGS) body = <p className="empty">Panier complet : {MAX_UNDERLYINGS} sous-jacents au plus.</p>
  else if (key == null) body = <p className="empty">Corrigez les paramètres du produit pour recevoir des suggestions.</p>
  else if (answer?.error && answer.key === sent) body = <p className="topbar-error" role="alert">Suggestions indisponibles : {answer.error}</p>
  else if (!answer?.suggestions) body = <p className="empty" role="status">Suggestions…</p>
  else if (answer.suggestions.length === 0) body = <p className="empty">Aucune valeur de l'univers ne remplit ces critères.</p>
  else {
    const stale = answer.key !== key
    // Trois de plus à chaque « Voir plus » ; une nouvelle liste repart de trois.
    const shown = more?.key === answer.key ? more.shown : STEP
    const all = answer.suggestions
    body = (<>
      <div className={`term-table-wrap${stale ? ' is-stale' : ''}`} aria-busy={stale}>
        <table className="term-table product-table product-suggestions-table">
          <thead>
            <tr>
              <th scope="col"><span className="visually-hidden">Ajouter</span></th>
              <th scope="col">{indices ? 'Indice' : 'Société'}</th>
              <th scope="col">Devise</th>
              {!indices && <th scope="col">Secteur</th>}
              <th scope="col" className="num">Corrélation</th>
              <th scope="col" className="num">Vol. {duration(maturity!)}</th>
              {!indices && <th scope="col" className="num">PEG</th>}
              {!indices && <th scope="col" className="num">Potentiel</th>}
              <th scope="col" className="num">{word} si ajoutée</th>
            </tr>
          </thead>
          <tbody>
            {all.slice(0, shown).map((s) => (
              <tr key={s.ticker}>
                <td className="product-suggestion-add">
                  <button type="button" className="filter-trigger" aria-label={`Ajouter ${s.ticker}`}
                    onClick={() => onAdd(pick(s))}>Ajouter</button>
                </td>
                <th scope="row" className="product-name">
                  <span className="company">
                    <span className="company-name">{s.name}</span>
                    <span className="micro">{s.ticker}</span>
                  </span>
                </th>
                <td>{s.currency ?? absent}</td>
                {!indices && <td className="product-sector">{s.sector ?? absent}</td>}
                <td className="num">{formatNumber(s.correlation, 2)}</td>
                <td className="num">{formatPercent(s.volPct, 1) ?? absent}</td>
                {!indices && <td className={tone(pegTone(s.peg))}>{formatNumber(s.peg, 1) ?? absent}</td>}
                {!indices && <td className={tone(upsideTone(s.upsidePct))}>{formatPercent(s.upsidePct, 1, true) ?? absent}</td>}
                <td className="num">
                  <CouponCell result={coupons[`${request}|${s.ticker}`]} fair={fair} ticker={s.ticker} word={word}
                    onTry={() => tryCoupon(s)} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {shown < all.length && (
        <button type="button" className="filter-trigger product-suggestions-more"
          onClick={() => setMore({ key: answer.key, shown: shown + STEP })}>
          Voir plus ({Math.min(STEP, all.length - shown)} de plus)
        </button>
      )}
    </>)
  }

  return (
    <section className={`product-suggestions${open ? ' is-open' : ''}`} aria-labelledby="suggestions-title">
      <div className="product-suggestions-head">
        <h3 className="group-title" id="suggestions-title">Suggestions pour ce panier</h3>
        <span className="micro" aria-hidden="true">·</span>
        <button type="button" className="product-suggestions-toggle" aria-expanded={open} onClick={toggle}>
          {open ? 'Masquer' : 'Afficher'}
        </button>
        {open && key != null && (
          <div className="product-suggestions-controls">
            <select className="criterion-select product-select" aria-label="Tri des suggestions" value={shownSort}
              onChange={(e) => setSort(e.target.value as SuggestionSort)}>
              {(indices ? INDEX_SORTS : Object.keys(SORTS) as SuggestionSort[]).map((s) => <option key={s} value={s}>{SORTS[s]}</option>)}
            </select>
            {!indices && <>
            <label className="filter-option product-suggestions-solid">
              <input type="checkbox" checked={solid} onChange={(e) => setSolid(e.target.checked)} />
              <span className="filter-option-label">Fondamentaux solides</span>
            </label>
            <label className="filter-option product-suggestions-solid">
              <input type="checkbox" checked={large} onChange={(e) => setLarge(e.target.checked)} />
              <span className="filter-option-label">Grandes capitalisations</span>
            </label>
            </>}
          </div>
        )}
      </div>
      {open && body}
      {open && key != null && (
        <p className="micro product-suggestions-note">
          Corrélation moyenne avec le panier calculée comme le Diagnostic : 1 an de rendements quotidiens, 2 ans de
          rendements hebdomadaires si le panier mêle l’Asie à l’Europe ou aux États-Unis. Volatilité historique sur la
          durée du produit. {indices
            ? 'Panier d’indices : 17 grands indices des États-Unis, d’Europe et d’Asie-Pacifique.'
            : 'Valeurs présélectionnées sur 6 mois. Fondamentaux solides : PEG entre 0 et 2, potentiel positif. Grandes capitalisations : plus de 100 milliards de dollars.'}
        </p>
      )}
    </section>
  )
}

function CouponCell({ result, fair, ticker, word, onTry }: {
  result: Coupon | undefined; fair: number | null; ticker: string; word: string; onTry: () => void
}) {
  if (!result) {
    return (
      <button type="button" className="filter-trigger" aria-label={`${word} si ${ticker} est ajoutée`} onClick={onTry}>
        {word} si ajoutée
      </button>
    )
  }
  if (result.loading) return <span className="micro" role="status">Calcul…</span>
  if (result.coupon == null) return <span className="micro product-suggestion-error">{result.error ?? ABSENT}</span>
  const gap = fair == null ? null : result.coupon - fair
  return (
    <span>
      {formatPercent(result.coupon, 2)}
      {gap != null && ` (${gap >= 0 ? '+' : '−'}${formatNumber(Math.abs(gap), 2)} pt)`}
    </span>
  )
}
