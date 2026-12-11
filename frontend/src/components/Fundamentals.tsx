import type { StockDetails } from '../api'
import {
  betaTone, debtToEquityTone, fcfTone, growthTone, operatingMarginTone, profitMarginTone, roeTone, type Tone,
} from '../colorScale'
import { ABSENT, formatBillions, formatNumber, formatPercent } from '../format'
import { DETAILS_HELP } from '../help'
import { useTooltip } from '../useTooltip'

type Key = keyof StockDetails

interface Row {
  key: Key
  label: string
  format: (v: number | null) => string | null
  tone?: (v: number | null) => Tone | null
}

interface Props {
  details: StockDetails | null
  /** Devise des comptes (montants) et de cotation (52 semaines). */
  accountsCurrency: string | null
  quoteCurrency: string | null
}

/** Données approfondies groupées (spec stock-page) ; libellés avec infobulle, valeurs connotées colorées. */
export function Fundamentals({ details, accountsCurrency, quoteCurrency }: Props) {
  const withCode = (text: string | null, code: string | null) => (text != null && code ? `${text} ${code}` : text)
  const amount = (v: number | null) => withCode(formatBillions(v) == null ? null : `${formatBillions(v)} Md`, accountsCurrency)
  const price = (v: number | null) => withCode(formatNumber(v, 2), quoteCurrency)
  const pct = (v: number | null) => formatPercent(v)

  const groups: { title: string; rows: Row[] }[] = [
    { title: 'Bilan', rows: [
      { key: 'totalRevenue', label: 'Chiffre d’affaires', format: amount },
      { key: 'totalDebt', label: 'Dette', format: amount },
      { key: 'totalCash', label: 'Trésorerie', format: amount },
      { key: 'debtToEquity', label: 'Dette / fonds propres', format: (v) => formatNumber(v, 2), tone: debtToEquityTone },
      { key: 'freeCashflow', label: 'Free cash flow', format: amount, tone: fcfTone },
    ] },
    { title: 'Rentabilité', rows: [
      { key: 'grossMargin', label: 'Marge brute', format: pct },
      { key: 'operatingMargin', label: 'Marge opérationnelle', format: pct, tone: operatingMarginTone },
      { key: 'profitMargin', label: 'Marge nette', format: pct, tone: profitMarginTone },
      { key: 'returnOnEquity', label: 'ROE', format: pct, tone: roeTone },
    ] },
    { title: 'Croissance', rows: [
      { key: 'revenueGrowth', label: 'Chiffre d’affaires', format: (v) => formatPercent(v, 1, true), tone: growthTone },
      { key: 'earningsGrowth', label: 'Bénéfices', format: (v) => formatPercent(v, 1, true), tone: growthTone },
    ] },
    { title: 'Risque', rows: [
      { key: 'beta', label: 'Bêta', format: (v) => formatNumber(v, 2), tone: betaTone },
      { key: 'fiftyTwoWeekHigh', label: 'Plus haut 52 sem.', format: price },
      { key: 'fiftyTwoWeekLow', label: 'Plus bas 52 sem.', format: price },
    ] },
  ]

  return (
    <section className="panel fundamentals">
      <h2 className="section-title">Données approfondies</h2>
      {details == null ? (
        <p className="empty">Données indisponibles jusqu’au prochain rafraîchissement du marché</p>
      ) : (
        <div className="fundamentals-grid">
          {groups.map((g) => (
            <div key={g.title} className="fundamentals-group">
              <h3 className="group-title">{g.title}</h3>
              <dl>
                {g.rows.map((r) => {
                  const v = details[r.key]
                  const text = r.format(v)
                  const tone = text != null ? r.tone?.(v) : null
                  return (
                    <div key={r.key} className="fact" data-key={r.key}>
                      <HelpTerm label={r.label} help={DETAILS_HELP[r.key]} />
                      <dd className={`num${text == null ? ' absent' : tone ? ` tone-${tone}` : ''}`}>{text ?? ABSENT}</dd>
                    </div>
                  )
                })}
              </dl>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}

/** Libellé focalisable qui ouvre son infobulle au survol et au focus. */
function HelpTerm({ label, help }: { label: string; help: string }) {
  const tip = useTooltip<HTMLElement>()
  return (
    <dt>
      <span ref={tip.anchorRef} tabIndex={0} className="help-term" aria-describedby={tip.id}
        onMouseEnter={tip.open} onMouseLeave={tip.close} onFocus={tip.open} onBlur={tip.close} onKeyDown={tip.onKeyDown}>
        {label}
      </span>
      <span role="tooltip" id={tip.id} className="tooltip" hidden={!tip.style} style={tip.style ?? undefined}>{help}</span>
    </dt>
  )
}
