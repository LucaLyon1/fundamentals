import type { StockNews } from '../api'
import { formatDateTime } from '../format'

/** Articles affichés au plus, les premiers dans l'ordre servi (spec stock-page). */
const MAX_NEWS = 5

/** Dernières actualités : titre en lien (nouvel onglet), source, date locale, résumé sur deux lignes. */
export function NewsList({ news }: { news: StockNews }) {
  return (
    <section className="panel news">
      <h2 className="section-title">Actualités</h2>
      {news.items.length > 0 ? (
        <ul className="news-list">
          {news.items.slice(0, MAX_NEWS).map((item) => (
            <li key={item.url}>
              <a href={item.url} target="_blank" rel="noopener noreferrer" className="news-title">{item.title}</a>
              <span className="micro">
                {item.publisher && <>{item.publisher} · </>}
                <span className="num">{formatDateTime(item.publishedAt)}</span>
              </span>
              {item.summary && <p className="news-summary">{item.summary}</p>}
            </li>
          ))}
        </ul>
      ) : news.refreshing ? (
        <p className="empty" role="status">Chargement des actualités…</p>
      ) : (
        <p className="empty">Aucune actualité récente</p>
      )}
      {news.items.length > 0 && news.refreshing && <p className="micro" role="status">Chargement des actualités…</p>}
    </section>
  )
}
