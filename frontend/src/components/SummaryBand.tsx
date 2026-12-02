import type { ReactNode } from 'react'
import type { IndexSummary, Mean } from '../api'
import { peTone, upsideTone, type Tone } from '../colorScale'
import { ABSENT, formatNumber, formatPercent } from '../format'
import { useTooltip } from '../useTooltip'

interface TileProps {
  label: string
  mean: Mean
  /** Valeur formatée ; `null` si la moyenne est inconnue. */
  value: ReactNode | null
  tone?: Tone | null
  method: string
}

/** Tuile : libellé, moyenne en chiffre clé, décompte ; infobulle de méthode au survol et au focus. */
function Tile({ label, mean, value, tone, method }: TileProps) {
  const tip = useTooltip<HTMLDivElement>()
  return (
    <div
      ref={tip.anchorRef}
      className="summary-tile"
      tabIndex={0}
      aria-describedby={tip.id}
      onMouseEnter={tip.open}
      onMouseLeave={tip.close}
      onFocus={tip.open}
      onBlur={tip.close}
      onKeyDown={tip.onKeyDown}
    >
      <span className="summary-label">{label}</span>
      <span className={`summary-value num${value == null ? ' absent' : tone ? ` tone-${tone}` : ''}`}>
        {value ?? ABSENT}
      </span>
      <span className="micro">sur {mean.count} valeur{mean.count > 1 ? 's' : ''}</span>
      <span role="tooltip" id={tip.id} className="tooltip" hidden={!tip.style} style={tip.style ?? undefined}>
        <strong>Méthode</strong>
        <span>{method}</span>
      </span>
    </div>
  )
}

/** Bandeau de synthèse : moyennes sur toutes les valeurs de l'indice (spec index-summary). */
export function SummaryBand({ summary }: { summary: IndexSummary }) {
  const { pe, dividendYield, buyCount, vol30, upsidePct } = summary

  return (
    <section className="summary" aria-label="Synthèse de l’indice">
      <Tile
        label="PER" mean={pe} value={formatNumber(pe.value, 1)} tone={peTone(pe.value)}
        method="Moyenne harmonique des PER positifs de toutes les valeurs de l’indice, à parts égales : c’est le PER d’un portefeuille équipondéré. Les PER négatifs ou inconnus sont exclus."
      />
      <Tile
        label="DIV%" mean={dividendYield} value={formatPercent(dividendYield.value)}
        method="Moyenne à parts égales sur toutes les valeurs de l’indice. Une société sans dividende compte pour 0 % ; un rendement inconnu est exclu."
      />
      <Tile
        label="Au moins Buy" mean={buyCount} value={formatNumber(buyCount.value, 0)}
        method="Nombre de valeurs de l’indice dont le consensus est Buy ou Strong Buy (score moyen Yahoo inférieur à 2,5), parmi celles qui ont un consensus."
      />
      <Tile
        label="Vol. 30 j" mean={vol30} value={formatPercent(vol30.value)}
        method="Moyenne à parts égales des volatilités 30 j de toutes les valeurs de l’indice. Ce n’est pas la volatilité d’un portefeuille, plus basse grâce à la diversification."
      />
      <Tile
        label="Potentiel" mean={upsidePct} value={formatPercent(upsidePct.value, 1, true)} tone={upsideTone(upsidePct.value)}
        method="Moyenne à parts égales des potentiels (objectif ÷ clôture − 1) de toutes les valeurs de l’indice."
      />
    </section>
  )
}
