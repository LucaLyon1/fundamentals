import { useState, type FormEvent } from 'react'
import { ApiError, fetchTheme, type ThemeResult } from '../api'
import { ABSENT, formatBillions } from '../format'
import { MAX_UNDERLYINGS, type ProductState, type UnderlyingPick } from '../product'

const absent = <span className="absent">{ABSENT}</span>

/**
 * Zone « Panier thématique » du panneau Sous-jacents (spec theme-basket) : un thème en texte libre, l'IA choisit au
 * plus dix valeurs de l'univers ; l'utilisateur ajoute celles qu'il veut. Disponible panier vide.
 */
export function ThemeBasket({ state, onAdd }: { state: ProductState; onAdd: (pick: UnderlyingPick) => unknown }) {
  const [text, setText] = useState('')
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<ThemeResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const inBasket = new Set(state.underlyings.map((u) => u.ticker))
  const full = state.underlyings.length >= MAX_UNDERLYINGS

  const submit = (e: FormEvent) => {
    e.preventDefault()
    setRunning(true)
    setError(null)
    fetchTheme(text.trim())
      .then(setResult)
      .catch((err: Error) => { setResult(null); setError(err instanceof ApiError ? err.message : 'requête impossible') })
      .finally(() => setRunning(false))
  }

  return (
    <section className="theme-basket" aria-labelledby="theme-title">
      <h3 className="group-title" id="theme-title">Panier thématique</h3>
      <form className="screener-agent-form" onSubmit={submit}>
        <input type="text" className="filter-search screener-agent-input" aria-label="Thème" maxLength={200} value={text}
          placeholder="Ex. : pétrole, luxe, semi-conducteurs, défense européenne" onChange={(e) => setText(e.target.value)} />
        <button type="submit" className="filter-trigger is-on" disabled={!text.trim() || running}>
          {running ? 'Recherche…' : 'Proposer'}
        </button>
      </form>
      {error && <p className="micro screen-warning" role="alert">Agent IA indisponible : {error}</p>}
      {result && !result.available && <p className="micro screen-warning" role="alert">Agent IA indisponible : {result.reason}</p>}
      {result?.available && (<>
        <p className="micro theme-understood" role="status"><span className="screener-agent-label">Compris :</span> {result.understood}</p>
        {result.picks.length === 0
          ? <p className="empty">Aucune valeur de l'univers ne relève de ce thème.</p>
          : (
            <div className="term-table-wrap">
              <table className="term-table product-table theme-table">
                <thead>
                  <tr>
                    <th scope="col"><span className="visually-hidden">Ajouter</span></th>
                    <th scope="col">Société</th>
                    <th scope="col">Secteur</th>
                    <th scope="col" className="num">Cap. (Md€)</th>
                    <th scope="col">Lien avec le thème</th>
                  </tr>
                </thead>
                <tbody>
                  {result.picks.map((p) => (
                    <tr key={p.ticker}>
                      <td className="product-suggestion-add">
                        {inBasket.has(p.ticker)
                          ? <span className="micro">Dans le panier</span>
                          : <button type="button" className="filter-trigger" aria-label={`Ajouter ${p.ticker}`} disabled={full}
                              onClick={() => onAdd({ ticker: p.ticker, name: p.name, exchange: null, kind: 'stock' })}>Ajouter</button>}
                      </td>
                      <th scope="row" className="product-name">
                        <span className="company">
                          <span className="company-name">{p.name}</span>
                          <span className="micro">{p.ticker}</span>
                        </span>
                      </th>
                      <td className="product-sector">{p.sector ?? absent}</td>
                      <td className="num">{formatBillions(p.marketCapEur) ?? absent}</td>
                      <td className="theme-reason">{p.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        <p className="micro product-suggestions-note">
          Valeurs choisies par l'IA parmi les actions de l'application, d'après leur nom, leur secteur et leur marché ; à vérifier.
          {full && ` Panier complet : ${MAX_UNDERLYINGS} sous-jacents au plus.`}
        </p>
      </>)}
    </section>
  )
}
