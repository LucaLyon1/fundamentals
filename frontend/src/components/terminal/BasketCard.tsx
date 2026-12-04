/** Panier construit (spec basket-analytics) : bandeau d'agrégats, puis une ligne par valeur, dans l'ordre du panier. */
import type { ReactNode } from 'react'
import { ABSENT, formatCap, formatDate, formatNumber, formatPercent } from '../../format'
import type { BasketCard, BasketRow, BasketVerdict, FundamentalTest } from '../../terminalTypes'
import { useTooltip } from '../../useTooltip'

const NBSP = ' '

const VERDICT_LABELS: Record<BasketVerdict, string> = {
  solid: 'Solides', mixed: 'Mixtes', fragile: 'Fragiles', unknown: 'Inconnus',
}
const VERDICT_TONES: Record<BasketVerdict, string | undefined> = {
  solid: 'tone-good', mixed: undefined, fragile: 'tone-bad', unknown: 'absent',
}
const TEST_LABELS: Record<FundamentalTest['status'], string> = { pass: 'réussi', fail: 'échoué', unknown: 'inconnu' }
const FLAG_LABELS = { near_high: 'Proche du plus haut historique', deep_drop: 'Forte baisse' } as const

/** Colonnes montrées en densité compacte, après la valeur. */
const COMPACT_COLUMNS = 5

function Text({ text }: { text: string | null }) {
  return text == null ? <span className="absent">{ABSENT}</span> : <>{text}</>
}

/** Rendement : un rendement nul s'écrit « 0 % », pas « — ». */
function dividend(v: number | null): string | null {
  return v === 0 ? formatPercent(0, 0) : formatPercent(v, 1)
}

function cap(v: number | null): string | null {
  const c = formatCap(v, 'EUR')
  return c && `${c.number}${NBSP}${c.unit}`
}

/** Verdict de fondamentaux, avec le détail des six tests en infobulle (survol et focus, Échap ferme). */
function Verdict({ row }: { row: BasketRow }) {
  const tip = useTooltip<HTMLSpanElement>()
  return (
    <span ref={tip.anchorRef} className="term-verdict" onMouseEnter={tip.open} onMouseLeave={tip.close}>
      <span className={VERDICT_TONES[row.verdict]} tabIndex={0} aria-describedby={tip.id}
        onFocus={tip.open} onBlur={tip.close} onKeyDown={tip.onKeyDown}>
        {VERDICT_LABELS[row.verdict]}
      </span>
      <span role="tooltip" id={tip.id} className="tooltip" hidden={!tip.style} style={tip.style ?? undefined}>
        <strong>Tests de fondamentaux · {row.ticker}</strong>
        <ul className="term-tests">
          {row.tests.map((t) => (
            <li key={t.id} className={`test-${t.status}`}>{t.label} : {TEST_LABELS[t.status]}</li>
          ))}
        </ul>
      </span>
    </span>
  )
}

interface Column {
  id: string
  header: string
  cell: (r: BasketRow) => ReactNode
}

const COLUMNS: Column[] = [
  { id: 'cap', header: 'Cap.', cell: (r) => <Text text={cap(r.marketCapEur)} /> },
  { id: 'vol30', header: 'Vol. 30 j', cell: (r) => <Text text={formatPercent(r.vol30, 1)} /> },
  { id: 'vol90', header: 'Vol. 90 j', cell: (r) => <Text text={formatPercent(r.vol90, 1)} /> },
  { id: 'vol252', header: 'Vol. 1 an', cell: (r) => <Text text={formatPercent(r.vol252, 1)} /> },
  { id: 'verdict', header: 'Fondamentaux', cell: (r) => <Verdict row={r} /> },
  { id: 'ath', header: 'Écart plus haut hist.', cell: (r) => <Text text={formatPercent(r.position.fromAllTimeHigh, 1, true)} /> },
  { id: 'dd1y', header: 'Drawdown 1 an', cell: (r) => <Text text={formatPercent(r.position.maxDrawdown1y, 1, true)} /> },
  { id: 'dd5y', header: 'Drawdown 5 ans', cell: (r) => <Text text={formatPercent(r.position.maxDrawdown5y, 1, true)} /> },
  { id: 'range', header: 'Range 52 s.', cell: (r) => <Text text={formatNumber(r.position.range52w, 0)} /> },
  { id: 'dividend', header: 'Rendement', cell: (r) => <Text text={dividend(r.dividendYield)} /> },
  { id: 'earnings', header: 'Publication', cell: (r) => <Text text={formatDate(r.nextEarningsDate)} /> },
]

function Aggregates({ card }: { card: BasketCard }) {
  const a = card.aggregates
  const pair = (p: BasketCard['aggregates']['leastCorrelated']) =>
    p && `${p.a} / ${p.b} · ${formatNumber(p.correlation, 2)}`
  const items: [string, string | null][] = [
    ['Vol. 1 an du panier', formatPercent(a.basketVol252, 1)],
    ['Vol. 1 an moyenne', formatPercent(a.meanVol252, 1)],
    ['Corrélation moyenne', formatNumber(a.meanCorrelation, 2)],
    ['Paire la moins corrélée', pair(a.leastCorrelated)],
    ['Paire la plus corrélée', pair(a.mostCorrelated)],
    ['Rendement moyen', dividend(a.meanDividendYield)],
    ['Prochaine publication', a.nextEarnings && `${a.nextEarnings.ticker} · ${formatDate(a.nextEarnings.date)}`],
    ['Fondamentaux', `${a.solidCount} solide${a.solidCount > 1 ? 's' : ''} · ${a.fragileCount} fragile${a.fragileCount > 1 ? 's' : ''}`],
  ]
  return (
    <dl className="term-kpis term-basket-kpis">
      {items.map(([label, value]) => (
        <div key={label} className="term-kpi">
          <dt>{label}</dt>
          <dd className="num"><Text text={value} /></dd>
        </div>
      ))}
    </dl>
  )
}

export function BasketView({ card }: { card: BasketCard }) {
  const shown = card.density === 'compact' ? COLUMNS.slice(0, COMPACT_COLUMNS) : COLUMNS
  const notes = [
    card.aggregates.multiCurrency ? `Devises multiples : ${card.aggregates.currencies.join(', ')}` : null,
    card.missingHistory.length > 0
      ? `Historique indisponible pour ${card.missingHistory.join(', ')} : volatilités, corrélations et drawdowns inconnus`
      : null,
  ].filter((n): n is string => n != null)
  return (
    <>
      <Aggregates card={card} />
      {(card.criteria.length > 0 || notes.length > 0) && (
        <div className="term-screen-head">
          {card.criteria.length > 0 && (
            <ul className="term-criteria micro">{card.criteria.map((c) => <li key={c}>{c}</li>)}</ul>
          )}
          {notes.map((n) => <p key={n} className="micro">{n}</p>)}
        </div>
      )}
      <div className="term-table-wrap">
        <table className="term-table term-basket-table">
          <thead>
            <tr>
              <th scope="col">Valeur</th>
              {shown.map((c) => <th key={c.id} scope="col" className="num">{c.header}</th>)}
            </tr>
          </thead>
          <tbody>
            {card.rows.map((r) => (
              <tr key={r.ticker}>
                <th scope="row">
                  <span className="term-company">{r.name}</span>
                  <span className="micro">
                    {r.ticker}
                    {r.position.flags.map((f) => <span key={f} className={`term-flag flag-${f}`}>{FLAG_LABELS[f]}</span>)}
                  </span>
                </th>
                {shown.map((c) => <td key={c.id} className="num">{c.cell(r)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
