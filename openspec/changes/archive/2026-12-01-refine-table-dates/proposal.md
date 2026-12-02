# Proposal

## Why

L'utilisateur demande trois retouches après `improve-readability` et `summary-buy-count` :
- la couleur du DIV% n'aide pas : un rendement élevé peut aussi venir d'un cours en chute. La règle retenue garde la couleur pour la variation, la valorisation et le potentiel ;
- les dates « JJ/MM/AAAA » sont longues et se lisent mal dans une colonne de chiffres ;
- le tableau, passé à 14 px, manque d'air entre ses colonnes.

## What Changes

- **DIV% non coloré** dans le tableau, la synthèse et l'onglet Secteurs. Ses seuils disparaissent, et ses infobulles indiquent « Non coloré ».
- **Format des dates « JJ mmm AA »** (« 11 dec 27 ») dans toute l'application :
  - le jour sur deux chiffres ;
  - le mois abrégé en trois lettres minuscules, sans accent ni point ;
  - l'année sur deux chiffres.
  
  Avec l'heure, on écrit « 27 nov 26 12:00 ». Les en-têtes de jour du calendrier gardent leur forme longue (« Mardi · 1er décembre 2026 »).
- **Tableaux plus aérés** (Dashboard, Secteurs, Calendrier) :
  - texte des cellules à 13 px ;
  - en-têtes, surtitres et micro à 11 px ;
  - 24 px entre deux colonnes, au lieu de 20.

## Capabilities

### Modified Capabilities
- `screener-table` : format des dates, échelle de couleur sans DIV%, seuils de l'EPS seul, taille du texte des tableaux.
- `index-summary` : tuile DIV% non colorée.
- `stock-page` : dates de l'en-tête, du graphique et des actualités au nouveau format.

## Impact

- Frontend uniquement :
  - `format.ts` (`formatDate`, `formatDateTime`) ;
  - `colorScale.ts`, d'où `yieldTone` et `YIELD_BANDS` sont supprimés ;
  - `columns.tsx`, `SummaryBand`, `SectorsTable` et `help.ts` ;
  - `tokens.css` et `app.css`.
- Deux changes en cours sont alignés sur le nouveau format de date :
  - `compact-market-cap` : la phrase sur les dates dans « Format des nombres » ;
  - `add-stock-screener` : les exemples de « Fraîcheur des données ».
- DESIGN.md : typographie des tableaux, format des dates, échelle de connotation.

## Hors périmètre

- Le texte courant hors tableaux, qui reste à 14 px.
