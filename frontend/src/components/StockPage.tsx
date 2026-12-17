import { useEffect, useState } from 'react'
import type { Stock } from '../api'
import { COLUMNS, type CurrencyContext, type Family } from '../columns'
import { APP_NAME } from '../config'
import { ABSENT, accountsCurrency, formatBillions, formatDate, formatNumber } from '../format'
import { Link } from './Link'
import { useStock } from '../useStock'
import { AnalystRevisions } from './AnalystRevisions'
import { ConsensusDetail } from './ConsensusDetail'
import { DayChange } from './DayChange'
import { Fundamentals } from './Fundamentals'
import { NewsList } from './NewsList'
import { PriceChart } from './PriceChart'

interface Props {
  ticker: string
  /** Chemin de l'onglet d'où l'on vient (spec stock-page, « Retour au tableau »). */
  backTo: string
  /** Libellé de l'indice du tableau, pour le lien de retour (« ← S&P 100 »). */
  backLabel: string | null
  /** Appelé à chaque réponse : marché et indices de la valeur (ouverture directe par l'URL). */
  onLoaded: (market: string, indices: string[]) => void
  /** Passerelle vers le Terminal (spec ai-terminal) : contexte de la valeur préchargé. */
  onAnalyzeInTerminal?: (stock: Stock) => void
  /** Passerelle vers la Structuration (spec stock-page, « Ajouter au produit »). */
  product?: ProductLink
}

interface ProductLink {
  /** La valeur est déjà un sous-jacent du produit en cours. */
  has: (ticker: string) => boolean
  full: boolean
  add: (stock: Stock) => void
}

// Colonnes déjà présentes dans l'en-tête de la page.
const IN_HEADER = new Set(['name', 'sector', 'lastClose', 'dayChangePct'])
const INDICATORS = COLUMNS.filter((c) => !IN_HEADER.has(c.id))
// Sur la page, DIV%, EX-DIV et Résultats rejoignent Cap. dans la famille Marché, qui sinon n'aurait qu'une ligne, et
// les familles tiennent sur une rangée (spec stock-page).
const INTO_MARKET = new Set<Family>(['Dividende', 'Agenda'])
const familyOf = (c: (typeof INDICATORS)[number]): Family => (INTO_MARKET.has(c.family) ? 'Marché' : c.family)
const FAMILIES = [...new Set(INDICATORS.map(familyOf))]
// Référence vide : toute devise diffère, donc chaque montant est suivi du code de devise de la valeur.
const ALWAYS_SHOW_CURRENCY: CurrencyContext = { quote: '', accounts: '' }

/** Page individuelle d'une valeur (spec stock-page). */
export function StockPage({ ticker, backTo, backLabel, onLoaded, onAnalyzeInTerminal, product }: Props) {
  const { data, error, notFound, retry } = useStock(ticker)

  useEffect(() => {
    if (data) onLoaded(data.market, data.indices)
  }, [data, onLoaded])

  useEffect(() => {
    if (data) document.title = `${data.stock.name} (${data.stock.ticker}) · ${APP_NAME}`
    return () => { document.title = APP_NAME }
  }, [data])

  const back = <Link to={backTo} className="back-link">← {backLabel ?? 'Tableau'}</Link>

  if (notFound) {
    return (
      <div className="stock-page">
        {back}
        <p className="empty">Valeur introuvable</p>
      </div>
    )
  }
  if (!data) {
    return (
      <div className="stock-page">
        {back}
        {error
          ? <p className="topbar-error" role="alert">Données indisponibles : {error} <button type="button" onClick={retry}>Réessayer</button></p>
          : <p className="empty" role="status">Chargement…</p>}
      </div>
    )
  }

  const s = data.stock
  return (
    <div className="stock-page">
      {back}
      {error && <p className="topbar-error" role="alert">Données indisponibles : {error} <button type="button" onClick={retry}>Réessayer</button></p>}
      <StockHeader stock={s} onAnalyzeInTerminal={onAnalyzeInTerminal} product={product} />
      <Indicators stock={s} />
      <div className="stock-columns">
        <PriceChart history={data.history} currency={s.currency} />
        <ConsensusDetail trend={data.consensusTrend} />
      </div>
      <AnalystRevisions votes={data.revisions.votes} trend={data.consensusTrend} />
      <Fundamentals
        details={data.details}
        accountsCurrency={s.financialCurrency ?? (s.currency && accountsCurrency(s.currency))}
        quoteCurrency={s.currency}
      />
      <NewsList news={data.news} />
    </div>
  )
}

function StockHeader({ stock: s, onAnalyzeInTerminal, product }:
  { stock: Stock; onAnalyzeInTerminal?: (stock: Stock) => void; product?: ProductLink }) {
  const close = formatNumber(s.lastClose, 2)
  // Confirmation propre à la valeur : elle ne suit pas l'utilisateur sur la page d'une autre valeur.
  const [addedTicker, setAddedTicker] = useState<string | null>(null)
  const inProduct = product?.has(s.ticker) ?? false
  const inactive = inProduct || (product?.full ?? false)
  return (
    <header className="stock-header">
      <div>
        <h1 className="stock-name">{s.name} <span className="micro">{s.ticker}</span></h1>
        <span className="stock-sector">{s.sector ?? ABSENT}</span>
      </div>
      <div className="stock-quote">
        <span className="stock-close num">{close != null ? `${close}${s.currency ? ` ${s.currency}` : ''}` : ABSENT}</span>
        {s.dayChangePct != null && <DayChange pct={s.dayChangePct} />}
        {s.lastCloseDate && <span className="micro">Clôture du <span className="num">{formatDate(s.lastCloseDate)}</span></span>}
        {onAnalyzeInTerminal && (
          <button type="button" className="news-terminal-btn" onClick={() => onAnalyzeInTerminal(s)}>Analyser dans Terminal</button>
        )}
        {product && (
          // aria-disabled plutôt que disabled : le bouton garde son infobulle et reste atteignable au clavier.
          <button type="button" className="news-terminal-btn" aria-disabled={inactive || undefined}
            title={!inProduct && product.full ? 'Dix sous-jacents au plus' : undefined}
            onClick={() => { if (!inactive) { product.add(s); setAddedTicker(s.ticker) } }}>
            {inProduct ? 'Dans le produit' : 'Ajouter au produit'}
          </button>
        )}
        {addedTicker === s.ticker && (
          <span className="micro" role="status">Ajoutée au produit · <Link to="/structuration">Ouvrir le produit</Link></span>
        )}
      </div>
    </header>
  )
}

/** Indicateurs du tableau, groupés par famille, avec les mêmes formats et la même échelle de couleur. */
function Indicators({ stock }: { stock: Stock }) {
  return (
    <section className="panel indicators" aria-label="Indicateurs">
      {FAMILIES.map((family) => (
        <div key={family} className="indicator-group">
          <h2 className="group-title">{family}</h2>
          <dl>
            {INDICATORS.filter((c) => familyOf(c) === family).map((c) => {
              // Dans le tableau, « Md » est porté par l'en-tête (« Cap. Md$ ») ; ici, la valeur le porte.
              const content = c.id === 'marketCap' ? capitalization(stock) : c.render(stock, ALWAYS_SHOW_CURRENCY)
              const tone = content != null ? c.tone?.(stock) : null
              return (
                <div key={c.id} className="fact" data-column={c.id}>
                  <dt>{c.header}</dt>
                  <dd className={`num${tone ? ` tone-${tone}` : ''}`}>
                    {content ?? <span className="absent">{ABSENT}</span>}
                  </dd>
                </div>
              )
            })}
          </dl>
        </div>
      ))}
    </section>
  )
}

function capitalization(s: Stock): string | null {
  const billions = formatBillions(s.marketCap)
  if (billions == null) return null
  const code = s.currency ? accountsCurrency(s.currency) : null
  return `${billions} Md${code ? ` ${code}` : ''}`
}
