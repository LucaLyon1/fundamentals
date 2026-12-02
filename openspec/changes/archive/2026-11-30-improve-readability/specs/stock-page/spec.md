# Spec Delta

## MODIFIED Requirements

### Requirement: En-tête de la valeur
L'en-tête SHALL afficher le nom (titre d'écran, 24 px), le ticker en micro, le secteur, la dernière clôture en chiffre clé suivie du code de sa devise, la variation du jour au format de la colonne Var. j, et la date de clôture.

#### Scenario: En-tête d'Apple
- **WHEN** la page de `AAPL` est affichée, avec une clôture à 355,58 USD au 25/11/2026 en hausse de 0,43 %
- **THEN** l'en-tête montre « Apple Inc. », « AAPL », « Technology », « 355,58 USD », « ▲ +0,4 % » et « Clôture du 25/11/2026 »

### Requirement: Indicateurs de la valeur
La page SHALL reprendre, groupés par famille, les indicateurs du tableau, dans l'ordre de ses familles : Cap. ; PER, EPS, PEG ; Consensus, Objectif, Potentiel ; volatilités 10, 30 et 50 j ; DIV%, EX-DIV ; Résultats. Formats, précision, cellule de consensus, valeurs absentes et échelle de couleur sont ceux du tableau. Les montants sont suivis du code de la devise de la valeur.

#### Scenario: Indicateurs colorés
- **WHEN** la page d'une valeur au PEG de 0,8 est affichée
- **THEN** son PEG s'affiche « 0,8 » dans le cran « très favorable »

### Requirement: Évolution du consensus
La section Consensus SHALL afficher, pour chaque mois de `consensusTrend`, une barre empilée Buy / Hold / Sell (mêmes regroupements et couleurs que la barre du tableau), avec le libellé du mois (« Mois en cours », « −1 mois »…) et les nombres de votes (« 26 buy · 13 hold · 6 sell »).

#### Scenario: Quatre mois
- **WHEN** `consensusTrend` contient 4 mois
- **THEN** la section affiche 4 barres, de « −3 mois » à « Mois en cours »
