import type { ActionWindow, BrokerAction, EpsRevision, StockRevisions, VoteChange } from '../api'
import { epsRevisionTone, type Tone } from '../colorScale'
import { ABSENT, formatDate, formatNumber, formatPercent } from '../format'

const SINCE_LABELS: Record<VoteChange['since'], string> = { '-1m': 'Depuis −1 mois', '-3m': 'Depuis −3 mois' }
const ACTION_LABELS: Record<BrokerAction['action'], string> = {
  upgrade: 'Relèvement', downgrade: 'Abaissement', init: 'Initiation', maintain: 'Maintien', reiterate: 'Réitération',
}
const PERIOD_LABELS: Record<EpsRevision['period'], string> = {
  '0q': 'Trimestre en cours', '+1q': 'Trimestre suivant', '0y': 'Exercice en cours', '+1y': 'Exercice suivant',
}
const WINDOW_COLUMNS: { key: keyof Omit<ActionWindow, 'days'>; header: string; tone?: Tone }[] = [
  { key: 'upgrades', header: 'Relèvements', tone: 'good' },
  { key: 'downgrades', header: 'Abaissements', tone: 'bad' },
  { key: 'initiations', header: 'Initiations' },
  { key: 'maintained', header: 'Maintiens' },
  { key: 'targetRaised', header: 'Objectifs relevés', tone: 'good' },
  { key: 'targetLowered', header: 'Objectifs abaissés', tone: 'bad' },
]

/** Cran d'un écart : favorable si son signe est le bon, défavorable sinon ; zéro et inconnu sans couleur. */
function signTone(v: number | null, goodWhenPositive: boolean): Tone | null {
  if (v == null || v === 0) return null
  return (v > 0) === goodWhenPositive ? 'good' : 'bad'
}

function Cell({ text, tone }: { text: string | null; tone?: Tone | null }) {
  return (
    <td className={`num${text != null && tone ? ` tone-${tone}` : ''}`}>
      {text ?? <span className="absent">{ABSENT}</span>}
    </td>
  )
}

/** Révisions des analystes (spec stock-page) : votes, actions des courtiers et révisions de BPA. */
export function AnalystRevisions({ revisions, currency }: { revisions: StockRevisions; currency: string | null }) {
  const pending = (
    <p className="empty" role={revisions.refreshing ? 'status' : undefined}>
      {revisions.refreshing ? 'Chargement des révisions…' : 'Révisions indisponibles'}
    </p>
  )
  return (
    <section className="panel revisions" aria-label="Révisions des analystes">
      <h2 className="section-title">Révisions des analystes</h2>
      <p className="micro revisions-lede">Dérivée seconde : comment évolue le jugement des analystes</p>
      <div className="revisions-group" data-group="votes">
        <h3 className="group-title">Votes</h3>
        <Votes votes={revisions.votes} />
      </div>
      <div className="revisions-group" data-group="actions">
        <h3 className="group-title">Actions des courtiers</h3>
        {revisions.actions == null ? pending : (
          <>
            <Windows windows={revisions.actions.windows} />
            <RecentActions actions={revisions.actions.recent} currency={currency} />
          </>
        )}
      </div>
      <div className="revisions-group" data-group="eps">
        <h3 className="group-title">Révisions de BPA</h3>
        {revisions.eps == null ? pending : <Eps rows={revisions.eps} />}
      </div>
    </section>
  )
}

function Votes({ votes }: { votes: VoteChange[] }) {
  if (votes.length === 0) return <p className="empty">Votes indisponibles</p>
  const signed = (v: number) => formatNumber(v, 0, true)
  return (
    <table className="revisions-table">
      <thead>
        <tr><th />{['Buy', 'Hold', 'Sell', 'Score'].map((h) => <th key={h} className="num">{h}</th>)}</tr>
      </thead>
      <tbody>
        {votes.map((v) => {
          const score = v.scoreFrom != null && v.scoreTo != null
            ? `${formatNumber(v.scoreFrom, 2)} → ${formatNumber(v.scoreTo, 2)}` : null
          return (
            <tr key={v.since} data-since={v.since}>
              <th scope="row">{SINCE_LABELS[v.since]}</th>
              <Cell text={signed(v.buy)} tone={signTone(v.buy, true)} />
              <Cell text={signed(v.hold)} />
              <Cell text={signed(v.sell)} tone={signTone(v.sell, false)} />
              {/* Score de 1 (strong buy) à 5 (strong sell) : une baisse est favorable. */}
              <Cell text={score} tone={signTone(v.scoreChange, false)} />
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function Windows({ windows }: { windows: ActionWindow[] }) {
  return (
    <table className="revisions-table">
      <thead>
        <tr><th />{WINDOW_COLUMNS.map((c) => <th key={c.key} className="num">{c.header}</th>)}</tr>
      </thead>
      <tbody>
        {windows.map((w) => (
          <tr key={w.days} data-days={w.days}>
            <th scope="row">{w.days} jours</th>
            {WINDOW_COLUMNS.map((c) => (
              <Cell key={c.key} text={formatNumber(w[c.key], 0)} tone={w[c.key] > 0 ? c.tone : null} />
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function RecentActions({ actions, currency }: { actions: BrokerAction[]; currency: string | null }) {
  if (actions.length === 0) return <p className="empty">Aucune action de courtier sur 90 jours</p>
  const tones: Partial<Record<BrokerAction['action'], Tone>> = { upgrade: 'good', downgrade: 'bad' }
  return (
    <table className="revisions-table revisions-recent">
      <tbody>
        {actions.map((a, i) => {
          const grades = [a.fromGrade, a.toGrade].filter((g) => g != null).join(' → ')
          const targets = [a.priorTarget, a.target].filter((t) => t != null).map((t) => formatNumber(t, 2)).join(' → ')
          const tone = tones[a.action]
          return (
            <tr key={`${a.date}-${a.firm}-${i}`}>
              <td className="num">{formatDate(a.date)}</td>
              <td>{a.firm}</td>
              <td className={tone ? `tone-${tone}` : undefined}>{ACTION_LABELS[a.action]}</td>
              <td>{grades}</td>
              <td className="num">{targets && (currency ? `${targets} ${currency}` : targets)}</td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function Eps({ rows }: { rows: EpsRevision[] }) {
  if (rows.length === 0) return <p className="empty">Estimations de BPA indisponibles</p>
  const change = (v: number | null) => <Cell text={formatPercent(v, 1, true)} tone={epsRevisionTone(v)} />
  return (
    <table className="revisions-table">
      <thead>
        <tr>
          <th />
          {['BPA attendu', '7 j', '30 j', '90 j', 'Révisions 30 j'].map((h) => <th key={h} className="num">{h}</th>)}
        </tr>
      </thead>
      <tbody>
        {rows.map((e) => {
          const current = formatNumber(e.current, 2)
          const counts = e.upLast30d == null && e.downLast30d == null
            ? null : `↑ ${e.upLast30d ?? ABSENT} · ↓ ${e.downLast30d ?? ABSENT}`
          return (
            <tr key={e.period} data-period={e.period}>
              <th scope="row">{PERIOD_LABELS[e.period]}</th>
              <Cell text={current && e.currency ? `${current} ${e.currency}` : current} />
              {change(e.change7d)}
              {change(e.change30d)}
              {change(e.change90d)}
              <Cell text={counts} />
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
