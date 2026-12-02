import type { ReactNode } from 'react'
import type { EconomySeries, Macro, MacroGroup, MarketSeries } from '../api'
import { ABSENT, formatDate } from '../format'
import { MACRO_COLUMN_HELP, MACRO_HELP, type Help, type MacroColumnId } from '../help'
import {
  formatEconomyChange, formatEconomyValue, formatMarketChange, formatMarketLevel, formatPeriod,
} from '../macroFormat'
import { useTooltip } from '../useTooltip'
import { DayChange } from './DayChange'
import { HeaderCell } from './HeaderCell'
import { Sparkline } from './Sparkline'

interface Column<S> {
  id: MacroColumnId
  header: string
  align: 'left' | 'right'
  render: (s: S) => ReactNode | null
}

type ChangeKey = 'change1d' | 'change1w' | 'change1m' | 'changeYtd' | 'change1y'

/** Variation d'une série de marché : couleur de marché pour un cours ; signe seul pour le VIX, les taux et les écarts. */
function changeColumn(id: ChangeKey, header: string): Column<MarketSeries> {
  return {
    id, header, align: 'right',
    render: (s) => {
      const v = s[id]
      if (v == null) return null
      if (s.unit === 'price') return <DayChange pct={v} emphasize={id === 'change1d'} />
      return formatMarketChange(s.unit, v)
    },
  }
}

const MARKET_COLUMNS: Column<MarketSeries>[] = [
  { id: 'last', header: 'Dernier', align: 'right', render: (s) => (s.last == null ? null : formatMarketLevel(s.unit, s.last)) },
  { id: 'date', header: 'Date', align: 'right', render: (s) => formatDate(s.lastDate) },
  changeColumn('change1d', '1 j'),
  changeColumn('change1w', '1 sem.'),
  changeColumn('change1m', '1 mois'),
  changeColumn('changeYtd', 'YTD'),
  changeColumn('change1y', '1 an'),
  {
    id: 'trend1y', header: 'Tendance 1 an', align: 'left',
    render: (s) => trend(s.history, '1 an', (v) => formatMarketLevel(s.unit, v)),
  },
]

const ZONES: Record<EconomySeries['zone'], string> = { us: 'États-Unis', ea: 'Zone euro' }

const ECONOMY_COLUMNS: Column<EconomySeries>[] = [
  { id: 'zone', header: 'Zone', align: 'left', render: (s) => ZONES[s.zone] },
  { id: 'value', header: 'Dernier', align: 'right', render: (s) => (s.last == null ? null : formatEconomyValue(s, s.last)) },
  { id: 'period', header: 'Période', align: 'left', render: (s) => (s.period ? formatPeriod(s, s.period) : null) },
  { id: 'previous', header: 'Précédent', align: 'right', render: (s) => (s.previous == null ? null : formatEconomyValue(s, s.previous)) },
  { id: 'change', header: 'Écart', align: 'right', render: (s) => (s.change == null ? null : formatEconomyChange(s, s.change)) },
  { id: 'yearAgo', header: 'Il y a 1 an', align: 'right', render: (s) => (s.yearAgo == null ? null : formatEconomyValue(s, s.yearAgo)) },
  {
    id: 'trend2y', header: 'Tendance 2 ans', align: 'left',
    render: (s) => trend(s.history, '2 ans', (v) => formatEconomyValue(s, v)),
  },
]

function trend(points: MarketSeries['history'], span: string, format: (v: number) => string) {
  if (points.length < 2) return null
  const label = `Tendance sur ${span} : de ${format(points[0].value)} à ${format(points[points.length - 1].value)}`
  return <Sparkline points={points} label={label} />
}

/** Libellé d'une série, en en-tête de ligne : focalisable, il ouvre l'infobulle de la série (pourquoi, calcul, source). */
function SeriesLabel({ label, help }: { label: string; help: Help | undefined }) {
  const tip = useTooltip<HTMLTableCellElement>()
  return (
    <th ref={tip.anchorRef} scope="row" className="sticky series-label" onMouseEnter={tip.open} onMouseLeave={tip.close}>
      <span tabIndex={0} aria-describedby={tip.id} onFocus={tip.open} onBlur={tip.close} onKeyDown={tip.onKeyDown}>
        {label}
      </span>
      {help && (
        <span role="tooltip" id={tip.id} className="tooltip" hidden={!tip.style} style={tip.style ?? undefined}>
          <strong>Pourquoi c’est important</strong>
          <span>{help.why}</span>
          <strong>Calcul et source</strong>
          <span>{help.choices}</span>
        </span>
      )}
    </th>
  )
}

interface TableProps<S extends { id: string; label: string; dataStatus: string }> {
  title: string
  labelColumn: MacroColumnId
  labelHeader: string
  groups: MacroGroup<S>[]
  columns: Column<S>[]
  refreshing: boolean
  className: string
}

/** Une section : un seul tableau, une ligne d'en-tête par groupe, pour que les colonnes s'alignent d'un groupe à l'autre. */
function MacroTable<S extends { id: string; label: string; dataStatus: string }>(
  { title, labelColumn, labelHeader, groups, columns, refreshing, className }: TableProps<S>,
) {
  const width = columns.length + 1
  return (
    <section className="macro-section" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      <div className="table-wrap standalone">
        <table className={`stocks macro-table ${className}`}>
          <thead>
            <tr>
              <HeaderCell help={MACRO_COLUMN_HELP[labelColumn]} align="left" label={labelHeader} sticky />
              {columns.map((c) => <HeaderCell key={c.id} help={MACRO_COLUMN_HELP[c.id]} align={c.align} label={c.header} />)}
            </tr>
          </thead>
          {groups.map((g) => (
            <tbody key={g.id}>
              <tr className="group-row">
                <th colSpan={width} scope="rowgroup"><span className="group-label">{g.label}</span></th>
              </tr>
              {g.series.map((s) => {
                // Jamais récupérée : cellules en chargement pendant un rafraîchissement, « — » sinon.
                const loading = s.dataStatus === 'unavailable' && refreshing
                return (
                  <tr key={s.id} data-series={s.id}>
                    <SeriesLabel label={s.label} help={MACRO_HELP[s.id]} />
                    {columns.map((c) => {
                      const content = loading ? null : c.render(s)
                      return (
                        <td key={c.id} className={c.align === 'right' ? 'num' : undefined}>
                          {loading
                            ? <span className="skeleton" aria-label="Chargement" />
                            : content ?? <span className="absent">{ABSENT}</span>}
                        </td>
                      )
                    })}
                  </tr>
                )
              })}
            </tbody>
          ))}
        </table>
      </div>
    </section>
  )
}

/** Onglet Macro (spec macro-dashboard) : marchés, puis économie, puis la mention des sources. */
export function MacroPage({ data, onInterpret }: { data: Macro; onInterpret?: () => void }) {
  return (
    <div className="macro">
      {onInterpret && (
        <p className="macro-actions">
          <button type="button" className="news-terminal-btn" onClick={onInterpret}>Interpréter le régime macro</button>
        </p>
      )}
      <MacroTable title="Marchés" labelColumn="series" labelHeader="Série" groups={data.markets}
        columns={MARKET_COLUMNS} refreshing={data.refreshing} className="macro-markets" />
      <MacroTable title="Économie" labelColumn="indicator" labelHeader="Indicateur" groups={data.economy}
        columns={ECONOMY_COLUMNS} refreshing={data.refreshing} className="macro-economy" />
      <p className="micro calendar-source">
        Sources : Yahoo Finance et FRED (Réserve fédérale de Saint-Louis). Données de clôture, rafraîchies une fois par jour.
      </p>
    </div>
  )
}
