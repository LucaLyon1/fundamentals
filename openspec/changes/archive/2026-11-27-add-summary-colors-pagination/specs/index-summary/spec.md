# Spec Delta

## Purpose

Résume un indice en quelques moyennes : valorisation, dividende, consensus, risque et potentiel. Elles sont calculées sur toutes ses valeurs, comme pour un portefeuille à parts égales, et affichées au-dessus du tableau.

## ADDED Requirements

### Requirement: Synthèse dans la réponse de l'indice
La réponse de `GET /api/markets/{market}/indices/{index}/stocks` SHALL contenir un objet `summary`, calculé sur toutes les valeurs de l'indice, quels que soient `offset` et `limit`. Une valeur entre dans la synthèse si sa fiche a des données, c'est-à-dire si son `dataStatus` vaut `ok` ou `stale`.

#### Scenario: Première page seulement
- **WHEN** un client demande les 20 premières valeurs du S&P 100, dont le cache est complet
- **THEN** `summary` porte sur les 101 valeurs de l'indice

#### Scenario: Démarrage à froid
- **WHEN** aucune valeur de l'indice n'a encore de données
- **THEN** chaque moyenne de `summary` vaut `null` et chaque décompte vaut 0

### Requirement: Moyennes de la synthèse
`summary` SHALL contenir cinq moyennes équipondérées, chacune avec le nombre de valeurs prises en compte :
- `pe` : moyenne harmonique des `pe` strictement positifs ;
- `dividendYield` : moyenne arithmétique des `dividendYield` connus, 0 compris ;
- `recommendationScore` : moyenne des `recommendationScore` ;
- `vol30` : moyenne des `vol30` ;
- `upsidePct` : moyenne des `upsidePct`.

Chacune vaut `null` si aucune valeur n'y entre.

#### Scenario: PER harmonique
- **WHEN** les valeurs de l'indice ont des `pe` de 10, 20, 40 et `null`
- **THEN** `summary.pe` vaut 3 / (1/10 + 1/20 + 1/40) ≈ 17,14, sur 3 valeurs

#### Scenario: Société sans dividende
- **WHEN** trois valeurs ont des `dividendYield` de 0, 2 et 4, et une quatrième vaut `null`
- **THEN** `summary.dividendYield` vaut 2,0, sur 3 valeurs

#### Scenario: PER négatif ou absent
- **WHEN** une valeur a un `pe` nul ou négatif
- **THEN** elle n'entre pas dans `summary.pe`

### Requirement: Étiquette du consensus moyen
`summary` SHALL contenir `recommendationLabel`, l'étiquette du score moyen, dérivée selon les seuils de l'exigence « Étiquette de consensus » de `stock-snapshot`. Elle vaut `null` si le score moyen est `null`.

#### Scenario: Consensus moyen à l'achat
- **WHEN** le score moyen de l'indice vaut 2,1
- **THEN** `summary.recommendationLabel` vaut `buy`

### Requirement: Bandeau de synthèse
Le frontend SHALL afficher, entre la barre supérieure et le tableau, cinq tuiles dans cet ordre : PER, Rendement, Consensus, Vol. 30 j, Potentiel. Chaque tuile montre :
- un libellé ;
- la moyenne en chiffre clé (24 px), au format et à la précision de sa colonne ;
- le nombre de valeurs prises en compte, en micro.

#### Scenario: Indice chargé
- **WHEN** le S&P 100 est affiché avec un cache complet
- **THEN** le bandeau montre cinq tuiles, et la tuile PER indique par exemple « 24,3 » et « sur 98 valeurs »

#### Scenario: Moyenne inconnue
- **WHEN** une moyenne de `summary` vaut `null`
- **THEN** sa tuile affiche « — » en Texte 3

### Requirement: Tuile Consensus
La tuile Consensus SHALL afficher le libellé français de `summary.recommendationLabel` dans la couleur de son cran, suivi du score moyen à 1 décimale.

#### Scenario: Consensus moyen
- **WHEN** `summary.recommendationScore` vaut 2,14 et `summary.recommendationLabel` vaut `buy`
- **THEN** la tuile affiche « Achat » en `#B4B5FF` et « 2,1 »

### Requirement: Couleur des tuiles
Les tuiles PER, Rendement, Vol. 30 j et Potentiel SHALL colorer leur moyenne selon l'échelle de couleur de la colonne correspondante (spec `screener-table`).

#### Scenario: Potentiel moyen élevé
- **WHEN** `summary.upsidePct` vaut 12,0
- **THEN** la tuile Potentiel affiche « +12,0 % » dans la couleur du cran « favorable »

### Requirement: Infobulle des tuiles
Chaque tuile SHALL ouvrir au survol et au focus une infobulle qui indique la méthode de la moyenne : équipondérée sur toutes les valeurs de l'indice, moyenne harmonique pour le PER, sociétés sans dividende comptées à 0 %.

#### Scenario: Infobulle du PER
- **WHEN** l'utilisateur survole la tuile PER
- **THEN** l'infobulle précise qu'il s'agit d'une moyenne harmonique des PER positifs, sur tout l'indice

### Requirement: Mise à jour pendant un chargement
Pendant un chargement, le bandeau SHALL se mettre à jour à chaque réponse, au même rythme que le tableau.

#### Scenario: Premier chargement
- **WHEN** 40 des 101 valeurs du Nasdaq 100 ont été récupérées
- **THEN** les tuiles portent sur ces 40 valeurs au plus, et leur décompte augmente aux réponses suivantes
