import type { ReactNode } from 'react'
import type { FxRates, Market, Match, MetricId, ScreenerAgentResult, ScreenerResult, ScreenerSort, SortOrder } from '../api'
import type { CriterionDraft } from '../criteria'
import { formatNumber } from '../format'
import { CriteriaBuilder } from './CriteriaBuilder'
import { ScreenerAgent } from './ScreenerAgent'
import { LoadMore } from './LoadMore'
import { ScreenerMap } from './ScreenerMap'
import { ScreenerTable } from './ScreenerTable'
import type { ScreenerView } from '../useScreener'

import type { UnderlyingPick } from '../product'
import { SelectionBar, type Selection } from './Selection'
interface Props {
  data: ScreenerResult | null
  error: string | null
  onRetry: () => void
  drafts: CriterionDraft[]
  match: Match
  errors: Record<string, string>
  markets: Market[] | null
  sort: ScreenerSort
  order: SortOrder
  onDraftsChange: (drafts: CriterionDraft[]) => void
  onMatchChange: (match: Match) => void
  onReset: () => void
  onSort: (key: ScreenerSort) => void
  onLoadMore: () => void
  /** Tableau ou carte PEG × volatilité, conservé avec l'état du Screener. */
  view?: ScreenerView
  onViewChange?: (view: ScreenerView) => void
  /** Menu « Screens » (spec screener-presets). */
  screensMenu?: ReactNode
  /** Screen ouvert, affiché au-dessus du constructeur, et s'il a été modifié depuis. */
  currentScreen?: { name: string; modified: boolean } | null
  /** Critères retirés à l'ouverture du screen : indicateur disparu du catalogue. */
  ignoredCriteria?: number
  /** Passerelle vers le Terminal (spec ai-terminal) : premières valeurs retenues, dans l'ordre affiché. */
  onAnalyzeInTerminal?: (tickers: string[]) => void
  /** Valeurs cochées pour structurer (spec stock-screener, « Sélection dans les résultats du Screener »). */
  selection?: Selection
  onStructure?: (picks: UnderlyingPick[]) => void
  /** Agent du Screener (spec screener-agent) : requête d'actions traduite, appliquée comme un screen ouvert. */
  onAgentQuery?: (query: NonNullable<ScreenerAgentResult['query']>) => void
}

/** Valeurs transmises au Terminal : ses outils comparent au plus cinq valeurs. */
export const TERMINAL_TICKERS = 5

function ignoredWarning(n: number): string {
  return n === 1 ? '1 critère ignoré : indicateur indisponible' : `${n} critères ignorés : indicateurs indisponibles`
}

/** Devises de l'univers, dans l'ordre de la note : symbole et décimales du taux. */
const FX_DISPLAY = [
  { code: 'USD', symbol: '$', decimals: 2 },
  { code: 'GBP', symbol: '£', decimals: 2 },
  { code: 'JPY', symbol: '¥', decimals: 0 },
] as const

/** « Montants en euros, convertis au taux du 30/11/2026 : 1 € = 1,10 $ · 0,85 £ · 160 ¥ » (spec stock-screener). */
function euroNote(fx: FxRates): string {
  const rates = FX_DISPLAY.filter((c) => fx.rates[c.code] != null)
    .map((c) => `${formatNumber(fx.rates[c.code], c.decimals)} ${c.symbol}`)
  if (!fx.date || rates.length === 0) return 'Montants en euros.'
  const [y, m, d] = fx.date.split('-')
  return `Montants en euros, convertis au taux du ${d}/${m}/${y} : 1 € = ${rates.join(' · ')}`
}

/** Onglet Screener (spec stock-screener) : univers et couverture, critères, décompte, résultats. */
export function ScreenerPage(props: Props) {
  const { data, error, onRetry, drafts, markets, sort, order, onSort, onLoadMore, view = 'table' } = props
  const marketLabels = Object.fromEntries((markets ?? []).map((m) => [m.id, m.label]))
  const criteriaMetrics = drafts.flatMap((d) => (d.kind === 'range' ? [d.metric as MetricId] : []))

  return (
    <div className="screener">
      <header className="screener-head">
        <h2 className="section-title">
          Tous les marchés{data && <> · <span className="num">{data.total}</span> valeurs</>}
        </h2>
        {data && (
          <p className="micro screener-coverage">
            Données approfondies à jour pour <span className="num">{data.universe.deep.fresh}</span> valeurs
            sur <span className="num">{data.universe.deep.total}</span>
          </p>
        )}
        {props.screensMenu && <div className="screener-screens">{props.screensMenu}</div>}
        {props.onAnalyzeInTerminal && data && data.stocks.length > 0 && (
          <button type="button" className="news-terminal-btn"
            onClick={() => props.onAnalyzeInTerminal!(data.stocks.slice(0, TERMINAL_TICKERS).map((s) => s.ticker))}>
            Analyser la sélection dans Terminal
          </button>
        )}
      </header>

      {props.onAgentQuery && <ScreenerAgent onQuery={props.onAgentQuery} />}
      {props.currentScreen && (
        <p className="section-title screen-current">
          {props.currentScreen.name}
          {props.currentScreen.modified && <span className="screen-modified"> · modifié</span>}
        </p>
      )}
      <CriteriaBuilder
        drafts={drafts}
        match={props.match}
        errors={props.errors}
        markets={markets}
        onDraftsChange={props.onDraftsChange}
        onMatchChange={props.onMatchChange}
        onReset={props.onReset}
      />
      {props.ignoredCriteria ? <p className="micro screen-warning" role="alert">{ignoredWarning(props.ignoredCriteria)}</p> : null}
      {data && <p className="micro screener-note">{euroNote(data.universe.fx)}</p>}

      {error && (
        <p className="topbar-error" role="alert">
          Données indisponibles : {error} <button type="button" onClick={onRetry}>Réessayer</button>
        </p>
      )}
      {data ? (
        <>
          <p className="micro screener-count" role="status">
            <span className="num">{data.matchCount}</span> valeurs retenues sur <span className="num">{data.total}</span>
            {data.missingData > 0 && <> · <span className="num">{data.missingData}</span> écartées faute de données</>}
          </p>
          {props.onViewChange && (
            <div className="screener-view" role="group" aria-label="Vue des résultats">
              {([['table', 'Tableau'], ['map', 'Carte PEG × Vol']] as const).map(([v, label]) => (
                <button key={v} type="button" className={`filter-trigger${v === view ? ' is-on' : ''}`} aria-pressed={v === view}
                  onClick={() => props.onViewChange!(v)}>
                  {label}
                </button>
              ))}
            </div>
          )}
          {view === 'map' ? (
            // La réponse précédente (page de valeurs) reste affichée jusqu'à l'arrivée des points : chargement.
            data.points ? <ScreenerMap points={data.points} selection={props.selection} />
              : <p className="empty" role="status">Chargement…</p>
          ) : data.points ? <p className="empty" role="status">Chargement…</p> : (
            <>
              <ScreenerTable
                stocks={data.stocks}
                criteriaMetrics={criteriaMetrics}
                sort={sort}
                order={order}
                onSort={onSort}
                marketLabels={marketLabels}
                selection={props.selection}
              />
              <LoadMore shown={data.stocks.length} total={data.matchCount} onLoadMore={onLoadMore} />
            </>
          )}
          {props.selection && props.onStructure && <SelectionBar selection={props.selection} onStructure={props.onStructure} />}
        </>
      ) : !error && <p className="empty" role="status">Chargement…</p>}

      <footer className="table-footer">
        <p className="micro">Source : Yahoo Finance</p>
      </footer>
    </div>
  )
}
