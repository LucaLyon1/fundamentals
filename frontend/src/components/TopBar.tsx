import type { IndexInfo, IndexStocks, MacroStatus, Market, MarketNewsStatus, UniverseStatus } from '../api'
import { APP_NAME } from '../config'
import { formatDate, formatDateTime } from '../format'
import { systemOneLabel, terminalProblems } from '../terminalLabels'
import type { TerminalStatus } from '../terminalTypes'

interface Props {
  markets: Market[] | null
  market: Market | null
  index: IndexInfo | null
  data: IndexStocks | null
  error: string | null
  onMarketChange: (id: string) => void
  onIndexChange: (id: string) => void
  onRetry: () => void
  /**
   * Onglet Screener (spec index-navigation) : les sélecteurs sont masqués, marché et indice restent choisis
   * pour le retour, et la barre affiche la fraîcheur de l'univers (`null` tant qu'il n'a pas répondu).
   */
  universe?: { status: UniverseStatus | null }
  /** Onglet Macro (spec index-navigation) : sélecteurs masqués, fraîcheur des données macro (`null` avant la réponse). */
  macro?: { status: MacroStatus | null }
  /** News tab (spec index-navigation): selectors hidden, market news freshness in English. */
  news?: { status: MarketNewsStatus | null }
  /** Onglet Structuration (spec index-navigation) : sélecteurs masqués, le choix courant conservé pour le retour. */
  structuring?: boolean
  /** Onglet Terminal (spec index-navigation) : sélecteurs masqués, état des moteurs IA et vue sauvegardée active. */
  terminal?: { status: TerminalStatus | null; viewTitle: string | null }
}

export function TopBar({
  markets, market, index, data, error, onMarketChange, onIndexChange, onRetry, universe, macro, news, structuring = false,
  terminal,
}: Props) {
  // Clôture et progression viennent de l'API : elles portent sur tout l'indice, pas sur les lignes chargées.
  const close = data?.lastCloseDate ?? null
  const status = universe?.status ?? null

  return (
    <header className="topbar">
      <span className="topbar-name">{APP_NAME}</span>

      {!universe && !macro && !news && !structuring && !terminal && (
        <>
          <label className="topbar-select">
            <span>Marché</span>
            <select value={market?.id ?? ''} onChange={(e) => onMarketChange(e.target.value)} disabled={!markets}>
              {markets?.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
            </select>
          </label>

          <label className="topbar-select">
            <span>Indice</span>
            <select value={index?.id ?? ''} onChange={(e) => onIndexChange(e.target.value)} disabled={!market}>
              {market?.indices.map((i) => <option key={i.id} value={i.id}>{i.label}</option>)}
            </select>
          </label>
        </>
      )}

      {terminal ? (
        <div className="topbar-status">
          {terminal.viewTitle && <span>Vue « {terminal.viewTitle} »</span>}
          {terminal.status && (terminal.status.ready
            ? <span className="topbar-ready">{systemOneLabel(terminal.status)} · Claude prêts</span>
            : <span className="topbar-missing">{terminalProblems(terminal.status).join(' · ')}</span>)}
        </div>
      ) : news ? (
        <div className="topbar-status">
          {news.status?.refreshing && (
            <span className="topbar-loading" role="status">
              <span className="topbar-dot" aria-hidden="true" />
              Refreshing market news…
            </span>
          )}
          {news.status && (news.status.lastRefreshedAt
            ? <span>News updated <span className="num">{formatDateTime(news.status.lastRefreshedAt)}</span></span>
            : <span>Initial news load in progress</span>)}
        </div>
      ) : macro ? (
        <div className="topbar-status">
          {macro.status?.refreshing && (
            <span className="topbar-loading" role="status">
              <span className="topbar-dot" aria-hidden="true" />
              Chargement des données macro…
            </span>
          )}
          {macro.status && (macro.status.lastRefreshedAt
            ? <span>Macro mise à jour le <span className="num">{formatDateTime(macro.status.lastRefreshedAt)}</span></span>
            : <span>Premier chargement en cours</span>)}
        </div>
      ) : universe ? (
        <div className="topbar-status">
          {status?.refreshing && (
            <span className="topbar-loading" role="status">
              <span className="topbar-dot" aria-hidden="true" />
              Chargement de l’univers…
            </span>
          )}
          {status && (status.lastRefreshedAt
            ? <span>Univers mis à jour le <span className="num">{formatDateTime(status.lastRefreshedAt)}</span></span>
            : <span>Premier chargement en cours</span>)}
        </div>
      ) : (
        <div className="topbar-status">
          {data?.refreshing && (
            <span className="topbar-loading" role="status">
              <span className="topbar-dot" aria-hidden="true" />
              Chargement… <span className="num">{data.okCount} / {data.total}</span>
            </span>
          )}
          {close && <span>Clôture du <span className="num">{formatDate(close)}</span></span>}
          {data && (data.lastRefreshedAt
            ? <span>Mis à jour le <span className="num">{formatDateTime(data.lastRefreshedAt)}</span></span>
            : <span>Premier chargement en cours</span>)}
        </div>
      )}

      {error && (
        <div className="topbar-error" role="alert">
          {news ? `News unavailable: ${error}` : `Données indisponibles : ${error}`}
          <button type="button" onClick={onRetry}>{news ? 'Retry' : 'Réessayer'}</button>
        </div>
      )}
    </header>
  )
}
