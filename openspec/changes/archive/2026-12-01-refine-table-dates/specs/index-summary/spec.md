## MODIFIED Requirements

### Requirement: Couleur des tuiles
Les tuiles PER et Potentiel SHALL colorer leur moyenne selon l'échelle de couleur de la colonne correspondante (spec `screener-table`). Les autres tuiles restent en Texte 1.

#### Scenario: Potentiel moyen élevé
- **WHEN** `summary.upsidePct` vaut 12,0
- **THEN** la tuile Potentiel affiche « +12,0 % » dans la couleur du cran « favorable »

#### Scenario: Volatilité non colorée
- **WHEN** `summary.vol30` vaut 52,0
- **THEN** la tuile Vol. 30 j affiche « 52,0 % » en Texte 1

#### Scenario: Rendement non coloré
- **WHEN** `summary.dividendYield` vaut 5,4
- **THEN** la tuile DIV% affiche « 5,4 % » en Texte 1
