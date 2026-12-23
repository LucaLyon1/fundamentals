import { useState, type FormEvent } from 'react'
import { ApiError, askScreenerAgent, type ScreenerAgentResult } from '../api'
import { ABSENT, formatPercent } from '../format'

const REGIONS: Record<string, string> = { us: 'États-Unis', europe: 'Europe', asia: 'Asie' }
const pct = (v: number | null, signed = false) => formatPercent(v, 1, signed) ?? ABSENT

/**
 * Agent du Screener (spec screener-agent) : une phrase traduite en critères. Pour des actions, la requête remonte au
 * constructeur (comme un screen ouvert) ; pour des indices, les indices retenus s'affichent ici.
 */
export function ScreenerAgent({ onQuery }: { onQuery: (query: NonNullable<ScreenerAgentResult['query']>) => void }) {
  const [text, setText] = useState('')
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<ScreenerAgentResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const phrase = text.trim()
    if (!phrase || running) return
    setRunning(true)
    setError(null)
    askScreenerAgent(phrase)
      .then((out) => {
        setResult(out)
        if (out.available && out.query) onQuery(out.query)
      })
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : 'Agent IA indisponible.'))
      .finally(() => setRunning(false))
  }

  return (
    <section className="screener-agent" aria-label="Agent du Screener">
      <form className="screener-agent-form" onSubmit={submit}>
        <input type="text" className="filter-search screener-agent-input" aria-label="Décrire un screen" maxLength={500} value={text}
          placeholder="Décrire un screen : « valeurs européennes peu volatiles avec un PEG sous 1,5 », « indices les moins volatils »"
          onChange={(e) => setText(e.target.value)} />
        <button type="submit" className="filter-trigger is-on" disabled={!text.trim() || running}>
          {running ? 'Traduction…' : 'Screener'}
        </button>
      </form>
      {error && <p className="micro screen-warning" role="alert">Agent IA indisponible : {error}</p>}
      {result && !result.available && <p className="micro screen-warning" role="alert">Agent IA indisponible : {result.reason}</p>}
      {result?.available && (
        <div className="screener-agent-feedback" role="status">
          <p className="micro"><span className="screener-agent-label">Compris :</span> {result.understood}</p>
          {result.unsupported.length > 0 && (
            <p className="micro screen-warning"><span className="screener-agent-label">Non couvert :</span> {result.unsupported.join(' · ')}</p>
          )}
        </div>
      )}
      {result?.available && result.indices && <IndexTable result={result} />}
    </section>
  )
}

function IndexTable({ result }: { result: ScreenerAgentResult }) {
  const rows = result.indices ?? []
  return (
    <section className="panel screener-agent-indices" aria-labelledby="agent-indices">
      <h3 className="group-title" id="agent-indices">Indices</h3>
      <p className="micro screener-count">
        <span className="num">{rows.length}</span> indice{rows.length > 1 ? 's' : ''} retenu{rows.length > 1 ? 's' : ''} sur{' '}
        <span className="num">{result.indexTotal}</span>
        {result.indexMissing.length > 0 && <> · écartés faute d’historique : {result.indexMissing.join(', ')}</>}
      </p>
      {rows.length > 0 && (
        <div className="term-table-wrap">
          <table className="term-table">
            <thead>
              <tr>
                <th scope="col">Indice</th>
                <th scope="col">Région</th>
                <th scope="col">Devise</th>
                <th scope="col" className="num">Vol. 1 an</th>
                <th scope="col" className="num">Perf. 1 m</th>
                <th scope="col" className="num">Perf. 3 m</th>
                <th scope="col" className="num">Vs haut 52 s</th>
                <th scope="col" className="num">DIV%</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.ticker}>
                  <td>{r.name} <span className="micro">{r.ticker}</span></td>
                  <td>{REGIONS[r.market] ?? r.market}</td>
                  <td>{r.currency ?? ABSENT}</td>
                  <td className="num">{pct(r.vol252)}</td>
                  <td className="num">{pct(r.perf1m, true)}</td>
                  <td className="num">{pct(r.perf3m, true)}</td>
                  <td className="num">{pct(r.fromHigh52w, true)}</td>
                  <td className="num">{pct(r.dividendYield)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
