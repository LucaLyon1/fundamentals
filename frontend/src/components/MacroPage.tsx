import { useState, type FormEvent, type ReactNode } from 'react'
import { ApiError, composeMacroView, type Macro, type MacroViewResult, type MarketSeries, type ValuationSeries } from '../api'
import { formatPercent } from '../format'
import { MATURITIES, pastCurve } from '../macroFormat'
import { MacroChart, type ChartSeries, type CurveStyle } from './MacroChart'
import { EconomyTile, MarketTile, ValuationTile } from './MacroTiles'

/** Les indicateurs de valorisation et les séries de marché affichés, dans l'ordre (spec « Tableau de bord »). */
const VALUATION = ['cape', 'tobin-q']
const MARKETS = ['hy-spread']
const CURVE = 'yield-curve'
const CURVE_LABEL = 'Courbe des taux américains'
/** Vue composée (spec macro-composer) : mode affiché et cartes, gardés dans le navigateur ; au départ, le tableau de bord. */
const VIEW_KEY = 'fundamentals.macro.view.v1'
const DASHBOARD = [...VALUATION, CURVE, ...MARKETS]
type Mode = 'dashboard' | 'custom'
interface View { mode: Mode; cards: string[] }

function savedView(): View {
  try {
    const v = JSON.parse(localStorage.getItem(VIEW_KEY) ?? 'null')
    if (v && (v.mode === 'dashboard' || v.mode === 'custom') && Array.isArray(v.cards)) return v
  } catch { /* vue illisible : celle de départ */ }
  return { mode: 'dashboard', cards: DASHBOARD }
}

const pct2 = (v: number) => formatPercent(v, 2)!

/** Courbe des taux aujourd'hui, il y a 1 mois et il y a 1 an : niveau actuel moins sa variation sur la période. */
function YieldCurve({ rates, refreshing }: { rates: MarketSeries[]; refreshing: boolean }) {
  const byId = new Map(rates.map((s) => [s.id, s]))
  const curve = (label: string, style: CurveStyle, values: (number | null)[]): ChartSeries => ({
    label, style,
    points: MATURITIES.flatMap((m, i) => (values[i] == null ? [] : [{ x: m.label, value: values[i]! }])),
  })
  return (
    <section className="macro-tile macro-curve" aria-labelledby="macro-curve-title">
      <h4 id="macro-curve-title" className="tile-label">Courbe des taux américains</h4>
      <MacroChart label="Courbe des taux américains : aujourd’hui, il y a 1 mois et il y a 1 an"
        categories={MATURITIES.map((m) => m.label)} xHeader="Maturité" format={pct2}
        loading={refreshing && rates.every((s) => s.dataStatus === 'unavailable')}
        series={[
          curve('Aujourd’hui', 'today', MATURITIES.map((m) => byId.get(m.id)?.last ?? null)),
          curve('Il y a 1 mois', 'month', pastCurve(rates, 'change1m')),
          curve('Il y a 1 an', 'year', pastCurve(rates, 'change1y')),
        ]} />
    </section>
  )
}

/** Onglet Macro (spec macro-dashboard) : le tableau de bord de quatre cartes, ou la vue composée par l'utilisateur
 * (spec macro-composer), puis la mention des sources. */
export function MacroPage({ data, onInterpret }: { data: Macro; onInterpret?: () => void }) {
  const { refreshing } = data
  const [view, setView] = useState(savedView)
  const save = (next: View) => {
    setView(next)
    try { localStorage.setItem(VIEW_KEY, JSON.stringify(next)) } catch { /* stockage indisponible : vue pour la session */ }
  }
  const valuation = new Map(data.valuation.flatMap((g) => g.series).map((s) => [s.id, s]))
  const market = new Map(data.markets.flatMap((g) => g.series).map((s) => [s.id, s]))
  const economy = new Map(data.economy.flatMap((g) => g.series).map((s) => [s.id, s]))
  const pick = <S,>(ids: string[], from: Map<string, S>) => ids.flatMap((id) => (from.has(id) ? [from.get(id)!] : []))
  const curve = () => <YieldCurve rates={pick(MATURITIES.map((m) => m.id), market)} refreshing={refreshing} />
  /** Carte d'un identifiant du catalogue, et son libellé ; null pour un identifiant que l'API ne sert plus. */
  const card = (id: string): [ReactNode, string] | null => {
    if (id === CURVE) return [curve(), CURVE_LABEL]
    const v = valuation.get(id), m = market.get(id), e = economy.get(id)
    if (v) return [<ValuationTile key={id} s={v} refreshing={refreshing} />, v.label]
    if (m) return [<MarketTile key={id} s={m} refreshing={refreshing} />, m.label]
    if (e) return [<EconomyTile key={id} s={e} refreshing={refreshing} />, e.label]
    return null
  }
  const groups: [string, [string, string][]][] = [
    ...data.valuation.map((g) => [g.label, g.series.map((s) => [s.id, s.label])] as [string, [string, string][]]),
    [data.markets.find((g) => g.id === 'rates')?.label ?? 'Taux américains', [[CURVE, CURVE_LABEL]]],
    ...[...data.markets, ...data.economy].map((g) => [g.label, g.series.map((s) => [s.id, s.label])] as [string, [string, string][]]),
  ]
  return (
    <div className="macro">
      <div className="macro-actions">
        <div className="macro-modes" role="group" aria-label="Affichage">
          {([['dashboard', 'Tableau de bord'], ['custom', 'Ma vue']] as const).map(([m, label]) => (
            <button key={m} type="button" className={`filter-trigger${view.mode === m ? ' is-on' : ''}`} aria-pressed={view.mode === m}
              onClick={() => save({ ...view, mode: m })}>{label}</button>
          ))}
        </div>
        {onInterpret && <button type="button" className="news-terminal-btn" onClick={onInterpret}>Interpréter le régime macro</button>}
      </div>
      {view.mode === 'dashboard'
        ? (
          <div className="macro-board">
            {pick<ValuationSeries>(VALUATION, valuation).map((s) => <ValuationTile key={s.id} s={s} refreshing={refreshing} />)}
            {curve()}
            {pick<MarketSeries>(MARKETS, market).map((s) => <MarketTile key={s.id} s={s} refreshing={refreshing} />)}
          </div>
        )
        : <CustomView cards={view.cards} card={card} groups={groups} onChange={(cards) => save({ ...view, cards })} />}
      <p className="micro calendar-source">
        Sources : Yahoo Finance, FRED (Réserve fédérale de Saint-Louis) et Robert Shiller (shillerdata.com). Données de
        clôture, rafraîchies une fois par jour.
      </p>
    </div>
  )
}

/** Vue composée : phrase traduite en cartes par l'IA, ajout depuis le catalogue, retrait de chaque carte. */
function CustomView({ cards, card, groups, onChange }: {
  cards: string[]; card: (id: string) => [ReactNode, string] | null; groups: [string, [string, string][]][]
  onChange: (cards: string[]) => void
}) {
  const [text, setText] = useState('')
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<MacroViewResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const shown = cards.flatMap((id) => { const c = card(id); return c ? [[id, ...c] as const] : [] })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    setRunning(true)
    setError(null)
    composeMacroView(text.trim())
      .then((r) => { setResult(r); if (r.available && r.cards.length) onChange(r.cards) })
      .catch((err: Error) => { setResult(null); setError(err instanceof ApiError ? err.message : 'requête impossible') })
      .finally(() => setRunning(false))
  }
  return (
    <>
      <div className="macro-composer">
        <form className="screener-agent-form" onSubmit={submit}>
          <input type="text" className="filter-search screener-agent-input" aria-label="Décrire votre vue" maxLength={500}
            value={text} placeholder="Ex. : inflation et politique monétaire, des deux côtés de l’Atlantique"
            onChange={(e) => setText(e.target.value)} />
          <button type="submit" className="filter-trigger is-on" disabled={!text.trim() || running}>
            {running ? 'Composition…' : 'Composer'}
          </button>
          <select className="criterion-select" aria-label="Ajouter une carte" value=""
            onChange={(e) => e.target.value && onChange([...cards, e.target.value])}>
            <option value="">Ajouter une carte…</option>
            {groups.map(([label, items]) => (
              <optgroup key={label} label={label}>
                {items.filter(([id]) => !cards.includes(id)).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </optgroup>
            ))}
          </select>
        </form>
        {error && <p className="micro screen-warning" role="alert">Agent IA indisponible : {error}</p>}
        {result && !result.available && <p className="micro screen-warning" role="alert">Agent IA indisponible : {result.reason}</p>}
        {result?.available && (
          <div className="screener-agent-feedback" role="status">
            <p className="micro"><span className="screener-agent-label">Compris :</span> {result.understood}</p>
            {result.cards.length === 0 && <p className="micro screen-warning">Aucune carte ne correspond : la vue n’a pas changé.</p>}
            {result.unsupported.length > 0 && (
              <p className="micro screen-warning"><span className="screener-agent-label">Non couvert :</span> {result.unsupported.join(' · ')}</p>
            )}
          </div>
        )}
      </div>
      {shown.length === 0
        ? <p className="empty">Votre vue est vide : décrivez-la ou ajoutez des cartes.</p>
        : (
          <div className="macro-board is-custom">
            {shown.map(([id, node, label]) => (
              <div key={id} className="macro-card">
                {node}
                <button type="button" className="screen-action macro-card-remove" aria-label={`Retirer ${label}`}
                  onClick={() => onChange(cards.filter((c) => c !== id))}>×</button>
              </div>
            ))}
          </div>
        )}
    </>
  )
}
