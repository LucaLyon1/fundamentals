import { useEffect, useId, useState, type KeyboardEvent } from 'react'
import { searchTickers, type SearchResult } from '../api'
import { useDebounced } from '../useScreener'

export const SEARCH_DEBOUNCE_MS = 300
const MIN_QUERY = 2

interface Props {
  onPick: (result: SearchResult) => void
  /** Champ inactif, avec la raison en placeholder (« 10 sous-jacents au plus »). */
  disabledReason?: string | null
  /** Message sous le champ, après un choix refusé (« ASML.AS est déjà dans la liste »). */
  notice?: string | null
  label?: string
}

type Found = { query: string; results: SearchResult[] } | { query: string; error: true }

/**
 * Champ de recherche de valeur (spec ticker-search) : recherche 300 ms après la dernière frappe, liste des actions
 * et indices (nom, ticker, place ; un indice marqué « Indice »). Flèches pour parcourir, Entrée pour choisir, Échap pour fermer ; le champ se vide au choix.
 */
export function TickerSearchField({ onPick, disabledReason = null, notice = null, label = 'Ajouter une valeur' }: Props) {
  const listId = useId()
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [found, setFound] = useState<Found | null>(null)
  const query = useDebounced(text.trim(), SEARCH_DEBOUNCE_MS)

  useEffect(() => {
    if (query.length < MIN_QUERY) return
    const controller = new AbortController()
    searchTickers(query, controller.signal)
      .then((results) => { setFound({ query, results }); setActive(0) })
      .catch((e: Error) => { if (e.name !== 'AbortError') setFound({ query, error: true }) })
    return () => controller.abort()
  }, [query])

  // Résultats de la saisie courante seulement : une réponse en retard n'est pas montrée.
  const current = found && found.query === text.trim() && text.trim().length >= MIN_QUERY ? found : null
  const results = current && 'results' in current ? current.results : []
  const shown = open && current != null

  const pick = (r: SearchResult) => {
    onPick(r)
    setText('')
    setOpen(false)
  }

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown' && results.length) {
      e.preventDefault()
      setOpen(true)
      setActive((i) => (shown ? Math.min(i + 1, results.length - 1) : 0))
    } else if (e.key === 'ArrowUp' && results.length) {
      e.preventDefault()
      setActive((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter' && shown && results[active]) {
      e.preventDefault()
      pick(results[active])
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="ticker-search">
      <input
        type="search"
        className="filter-search ticker-search-input"
        role="combobox"
        aria-label={label}
        aria-expanded={shown}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={shown && results[active] ? `${listId}-${active}` : undefined}
        placeholder={disabledReason ?? 'Nom ou ticker, ex. ASML, LVMH, Apple'}
        disabled={disabledReason != null}
        value={text}
        onChange={(e) => { setText(e.target.value); setOpen(true) }}
        onKeyDown={onKeyDown}
        onBlur={() => setOpen(false)}
      />
      {shown && (
        <ul id={listId} role="listbox" aria-label="Valeurs trouvées" className="ticker-search-list">
          {'error' in current
            ? <li className="ticker-search-empty micro" role="presentation">Recherche indisponible, réessayez</li>
            : results.length === 0
              ? <li className="ticker-search-empty micro" role="presentation">Aucune valeur trouvée</li>
              : results.map((r, i) => (
                <li key={r.ticker} id={`${listId}-${i}`} role="option" aria-selected={i === active}
                  className="ticker-search-option"
                  // mousedown : avant le blur du champ, qui fermerait la liste.
                  onMouseDown={(e) => { e.preventDefault(); pick(r) }}
                  onMouseEnter={() => setActive(i)}>
                  <span className="ticker-search-name">
                    {r.name}{r.kind === 'index' && <span className="event-tag ticker-search-kind">Indice</span>}
                  </span>
                  <span className="micro">{r.ticker}{r.exchange ? ` · ${r.exchange}` : ''}</span>
                </li>
              ))}
        </ul>
      )}
      {notice && <p className="ticker-search-notice micro" role="status">{notice}</p>}
    </div>
  )
}
