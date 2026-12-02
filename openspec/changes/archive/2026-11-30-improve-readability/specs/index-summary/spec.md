# Spec Delta

## MODIFIED Requirements

### Requirement: Bandeau de synthèse
Le frontend SHALL afficher, entre la barre supérieure et le tableau, cinq tuiles dans cet ordre : PER, DIV%, Consensus, Vol. 30 j, Potentiel. Chaque tuile montre :
- un libellé ;
- la moyenne en chiffre clé (28 px), au format et à la précision de sa colonne ;
- le nombre de valeurs prises en compte, en micro.

#### Scenario: Indice chargé
- **WHEN** le S&P 100 est affiché avec un cache complet
- **THEN** le bandeau montre cinq tuiles, et la tuile PER indique par exemple « 24,3 » et « sur 98 valeurs »

#### Scenario: Moyenne inconnue
- **WHEN** une moyenne de `summary` vaut `null`
- **THEN** sa tuile affiche « — » en Texte 3

### Requirement: Tuile Consensus
La tuile Consensus SHALL afficher le libellé anglais de `summary.recommendationLabel` dans la pastille de son cran (spec `screener-table`), suivi du score moyen à 1 décimale.

#### Scenario: Consensus moyen
- **WHEN** `summary.recommendationScore` vaut 2,14 et `summary.recommendationLabel` vaut `buy`
- **THEN** la tuile affiche « BUY » en `#95EAB5` dans sa pastille, et « 2,1 »

### Requirement: Couleur des tuiles
Les tuiles PER, DIV% et Potentiel SHALL colorer leur moyenne selon l'échelle de couleur de la colonne correspondante (spec `screener-table`).

#### Scenario: Potentiel moyen élevé
- **WHEN** `summary.upsidePct` vaut 12,0
- **THEN** la tuile Potentiel affiche « +12,0 % » dans la couleur du cran « favorable »

#### Scenario: Volatilité non colorée
- **WHEN** `summary.vol30` vaut 52,0
- **THEN** la tuile Vol. 30 j affiche « 52,0 % » en Texte 1
