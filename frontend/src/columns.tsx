import type { ReactNode } from 'react'
import type { SortKey, SortOrder, Stock } from './api'
import { epsTone, evToEbitdaTone, peTone, pegTone, priceToCfTone, upsideTone, type Tone } from './colorScale'
import { ConsensusCell } from './components/ConsensusCell'
import { DayChange } from './components/DayChange'
import {
  accountsCurrency, formatCap, formatDate, formatNumber, formatPercent, headerSymbol,
} from './format'
import { Link } from './components/Link'
import { stockPath } from './router'

export type Family = 'Identité' | 'Marché' | 'Valorisation' | 'Analystes' | 'Volatilité' | 'Dividende' | 'Agenda'

export type ColumnId =
  | 'name' | 'sector' | 'lastClose' | 'dayChangePct' | 'marketCap' | 'vol10' | 'vol30' | 'vol50' | 'vol252'
  | 'pe' | 'eps' | 'peg' | 'evToEbitda' | 'priceToCf' | 'dividendYield' | 'exDividendDate'
  | 'consensus' | 'targetPrice' | 'upside' | 'nextEarningsDate'

/** Devises de l'indice affiché : cotation (en-têtes Clôture, Objectif) et comptes (Cap., EPS). */
/** Libellé complet d'un en-tête, unité comprise (« Clôture GBp »). */
export function headerText(column: Column, ctx: CurrencyContext): string {
  const unit = column.unit?.(ctx)
  return unit ? `${column.header} ${unit}` : column.header
}

export interface CurrencyContext {
  quote: string
  accounts: string
}

export function currencyContext(indexCurrency: string): CurrencyContext {
  return { quote: indexCurrency, accounts: accountsCurrency(indexCurrency) }
}

export interface Column {
  id: ColumnId
  family: Family
  header: string
  /** Unité affichée après le libellé, hors mise en capitales (« GBp » doit rester distinct de « GBP »). */
  unit?: (ctx: CurrencyContext) => string
  align: 'left' | 'right'
  /** `null` = valeur absente (affichée « — »). */
  render: (stock: Stock, ctx: CurrencyContext) => ReactNode | null
  /** Clé de tri transmise à l'API, qui trie tout l'indice. */
  sortKey: SortKey
  /** Cran de l'échelle de couleur, pour les valeurs connotées (spec screener-table). */
  tone?: (stock: Stock) => Tone | null
}

/** Code de devise à afficher dans la cellule quand il diffère de l'unité de l'en-tête. */
export function currencySuffix(currency: string | null, reference: string): string {
  return currency && currency !== reference ? currency : ''
}

function amount(text: string | null, currency: string | null, reference: string): ReactNode | null {
  if (text == null) return null
  const code = currencySuffix(currency, reference)
  return code ? <>{text} <span className="micro">{code}</span></> : text
}

/** Multiple de valorisation, suivi de « x » : « 12,0x ». */
function multiple(v: number | null): string | null {
  const text = formatNumber(v, 1)
  return text == null ? null : `${text}x`
}

const quoteAmount =(v: number | null, s: Stock, ctx: CurrencyContext) =>
  amount(formatNumber(v, 2), s.currency, ctx.quote)

/** Volatilité : non colorée ; le surtitre « Volatilité » porte le sens, l'en-tête la période. */
function vol(id: 'vol10' | 'vol30' | 'vol50' | 'vol252', header: string): Column {
  return {
    id, family: 'Volatilité', header, align: 'right',
    render: (s) => formatPercent(s[id]), sortKey: id,
  }
}

export const COLUMNS: Column[] = [
  {
    id: 'name', family: 'Identité', header: 'Société', align: 'left',
    render: (s) => (
      <span className="company">
        <Link to={stockPath(s.ticker)} className="company-link">
          <span className="company-name">{s.name}</span>
          <span className="micro">{s.ticker}</span>
        </Link>
        {s.dataStatus === 'stale' && s.asOf && <span className="micro">au {formatDate(s.asOf)}</span>}
      </span>
    ),
    sortKey: 'name',
  },
  {
    id: 'sector', family: 'Identité', header: 'Secteur', align: 'left',
    render: (s) => s.sector, sortKey: 'sector',
  },
  {
    id: 'lastClose', family: 'Marché', header: 'Clôture', unit: (c) => headerSymbol(c.quote), align: 'right',
    render: (s, c) => quoteAmount(s.lastClose, s, c), sortKey: 'lastClose',
  },
  {
    id: 'dayChangePct', family: 'Marché', header: 'Var. j', align: 'right',
    render: (s) => (s.dayChangePct == null ? null : <DayChange pct={s.dayChangePct} />), sortKey: 'dayChangePct',
  },
  {
    // Unité et devise dans chaque cellule (spec screener-table, « Capitalisation compacte ») : pas d'unité d'en-tête.
    id: 'marketCap', family: 'Marché', header: 'Cap.', align: 'right',
    render: (s) => {
      const cap = formatCap(s.marketCap, s.currency)
      return cap && <>{cap.number}<span className="cap-unit">{' '}{cap.unit}</span></>
    },
    sortKey: 'marketCap',
  },
  {
    id: 'pe', family: 'Valorisation', header: 'PER', align: 'right',
    render: (s) => formatNumber(s.pe, 1), sortKey: 'pe', tone: (s) => peTone(s.pe),
  },
  {
    id: 'eps', family: 'Valorisation', header: 'EPS', unit: (c) => headerSymbol(c.accounts), align: 'right',
    render: (s, c) => amount(formatNumber(s.eps, 2), s.financialCurrency, c.accounts), sortKey: 'eps', tone: (s) => epsTone(s.eps),
  },
  {
    id: 'peg', family: 'Valorisation', header: 'PEG', align: 'right',
    render: (s) => formatNumber(s.peg, 1), sortKey: 'peg', tone: (s) => pegTone(s.peg),
  },
  {
    id: 'evToEbitda', family: 'Valorisation', header: 'EV/EBITDA', align: 'right',
    render: (s) => multiple(s.evToEbitda), sortKey: 'evToEbitda', tone: (s) => evToEbitdaTone(s.evToEbitda),
  },
  {
    id: 'priceToCf', family: 'Valorisation', header: 'P/CF', align: 'right',
    render: (s) => multiple(s.priceToCf), sortKey: 'priceToCf', tone: (s) => priceToCfTone(s.priceToCf),
  },
  {
    id: 'consensus', family: 'Analystes', header: 'Consensus', align: 'left',
    render: (s) => (s.recommendationLabel ? <ConsensusCell stock={s} /> : null),
    sortKey: 'recommendationScore',
  },
  {
    id: 'targetPrice', family: 'Analystes', header: 'Objectif', unit: (c) => headerSymbol(c.quote), align: 'right',
    render: (s, c) => quoteAmount(s.targetPrice, s, c), sortKey: 'targetPrice',
  },
  {
    id: 'upside', family: 'Analystes', header: 'Potentiel', align: 'right',
    render: (s) => {
      const pct = formatPercent(s.upsidePct, 1, true)
      return pct == null ? null : <span className="potential">{pct}</span>
    },
    sortKey: 'upsidePct',
    tone: (s) => upsideTone(s.upsidePct),
  },
  vol('vol10', '10 j'),
  vol('vol30', '30 j'),
  vol('vol50', '50 j'),
  vol('vol252', '1 an'),
  {
    id: 'dividendYield', family: 'Dividende', header: 'DIV%', align: 'right',
    render: (s) => formatPercent(s.dividendYield), sortKey: 'dividendYield',
  },
  {
    id: 'exDividendDate', family: 'Dividende', header: 'EX-DIV', align: 'right',
    render: (s) => formatDate(s.exDividendDate), sortKey: 'exDividendDate',
  },
  {
    id: 'nextEarningsDate', family: 'Agenda', header: 'Résultats', align: 'right',
    render: (s) => formatDate(s.nextEarningsDate), sortKey: 'nextEarningsDate',
  },
]

export type SortDirection = SortOrder
export interface SortState {
  column: ColumnId
  direction: SortDirection
}

export const DEFAULT_SORT: SortState = { column: 'marketCap', direction: 'desc' }

export function sortKeyOf(column: ColumnId): SortKey {
  return COLUMNS.find((c) => c.id === column)!.sortKey
}
