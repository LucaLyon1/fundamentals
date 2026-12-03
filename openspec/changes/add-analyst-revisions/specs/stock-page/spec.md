# Spec Delta

## ADDED Requirements

### Requirement: Section Révisions des analystes
La page SHALL afficher une section « Révisions des analystes » sur toute la largeur, entre le graphique et le consensus, d'une part, et les données approfondies, d'autre part. Sous le titre, une ligne en micro : « Dérivée seconde : comment évolue le jugement des analystes ». La section a trois groupes titrés, dans cet ordre : Votes, Actions des courtiers, Révisions de BPA.

#### Scenario: Ordre des sections
- **WHEN** l'utilisateur ouvre la page de `AAPL`
- **THEN** la section « Révisions des analystes » apparaît sous le graphique et le consensus, et au-dessus des données approfondies

### Requirement: Révisions en cours de chargement
Tant que `revisions.actions` et `revisions.eps` valent `null`, les groupes Actions des courtiers et Révisions de BPA SHALL indiquer « Chargement des révisions… » si `revisions.refreshing` vaut `true`, et « Révisions indisponibles » sinon. Le groupe Votes ne dépend pas de la récupération et s'affiche toujours.

#### Scenario: Première ouverture
- **WHEN** la page s'ouvre avec `revisions.actions` = `null` et `revisions.refreshing` = `true`
- **THEN** le groupe Votes est affiché, et les deux autres groupes indiquent « Chargement des révisions… »

#### Scenario: Récupération échouée
- **WHEN** `revisions.actions` vaut `null` et `revisions.refreshing` vaut `false`
- **THEN** les groupes Actions des courtiers et Révisions de BPA indiquent « Révisions indisponibles »

### Requirement: Affichage de la variation des votes
Le groupe Votes SHALL afficher une ligne par élément de `revisions.votes` (« Depuis −1 mois », « Depuis −3 mois ») avec les écarts Buy, Hold et Sell signés (« +2 », « −2 », « 0 ») et le score « 2,10 → 2,00 ». Un écart Buy positif ou Sell négatif est favorable, l'inverse défavorable ; Hold n'est pas coloré ; un score qui baisse est favorable, qui monte défavorable. Sans élément : « Votes indisponibles ».

#### Scenario: Amélioration du consensus
- **WHEN** l'élément `since` = `-1m` vaut `buy` = 2, `hold` = −2, `sell` = 0, `scoreFrom` = 2,10 et `scoreTo` = 2,00
- **THEN** la ligne « Depuis −1 mois » affiche « +2 » en couleur favorable, « −2 » sans couleur, « 0 » sans couleur et « 2,10 → 2,00 » en couleur favorable

#### Scenario: Score inconnu
- **WHEN** `scoreFrom` vaut `null`
- **THEN** la colonne du score affiche « — »

### Requirement: Affichage des actions des courtiers
Le groupe Actions des courtiers SHALL afficher un tableau de deux lignes (« 30 jours », « 90 jours ») et des colonnes Relèvements, Abaissements, Initiations, Maintiens, Objectifs relevés et Objectifs abaissés. Un relèvement ou un objectif relevé non nul est favorable ; un abaissement ou un objectif abaissé non nul est défavorable ; les autres colonnes et les zéros ne sont pas colorés.

#### Scenario: Décompte affiché
- **WHEN** la fenêtre de 30 jours compte 2 relèvements et 0 abaissement
- **THEN** la ligne « 30 jours » affiche « 2 » en couleur favorable dans Relèvements et « 0 » sans couleur dans Abaissements

### Requirement: Liste des actions récentes
Sous le décompte, le groupe Actions des courtiers SHALL lister `revisions.actions.recent` : date (« 12 nov 26 »), courtier, type d'action (Relèvement, Abaissement, Initiation, Maintien, Réitération), opinion avant → après et objectif avant → après, avec la devise de cotation. Relèvement est en couleur favorable, Abaissement en défavorable. Une donnée absente n'est pas affichée. Sans action : « Aucune action de courtier sur 90 jours ».

#### Scenario: Relèvement listé
- **WHEN** `recent` contient l'action de Morgan Stanley du 2026-11-12, `upgrade`, de Equal-Weight à Overweight, objectif de 140 à 165, sur une valeur cotée en USD
- **THEN** la ligne affiche « 12 nov 26 », « Morgan Stanley », « Relèvement » en couleur favorable, « Equal-Weight → Overweight » et « 140,00 → 165,00 USD »

#### Scenario: Initiation sans opinion d'avant
- **WHEN** une action `init` n'a pas de `fromGrade` ni de `priorTarget`
- **THEN** la ligne affiche seulement l'opinion après et l'objectif après

#### Scenario: Aucune action
- **WHEN** `revisions.actions.recent` est vide
- **THEN** le groupe affiche le décompte à zéro, puis « Aucune action de courtier sur 90 jours »

### Requirement: Affichage des révisions de BPA
Le groupe Révisions de BPA SHALL afficher une ligne par élément de `revisions.eps` (Trimestre en cours, Trimestre suivant, Exercice en cours, Exercice suivant) : BPA attendu à 2 décimales avec sa devise, variations 7 j, 30 j et 90 j signées à 1 décimale (« +3,3 % »), et révisions sur 30 jours (« ↑ 5 · ↓ 1 »). Une variation inconnue affiche « — ». Sans élément : « Estimations de BPA indisponibles ».

#### Scenario: Ligne de l'exercice en cours
- **WHEN** l'élément `0y` vaut `current` = 6,20, `change30d` = 3,33, `upLast30d` = 5, `downLast30d` = 1, en USD
- **THEN** la ligne « Exercice en cours » affiche « 6,20 USD », « +3,3 % » dans la colonne 30 j et « ↑ 5 · ↓ 1 »

### Requirement: Seuils de la variation du BPA
La couleur des variations du BPA attendu SHALL suivre l'échelle de connotation : +5 % ou plus très favorable, de +1 % à moins de +5 % favorable, entre −1 % et +1 % (exclus) neutre, de −5 % (exclu) à −1 % défavorable, −5 % ou moins très défavorable.

#### Scenario: Révision forte à la baisse
- **WHEN** `change90d` vaut −7,2
- **THEN** il s'affiche « −7,2 % » dans le cran « très défavorable »

#### Scenario: Variation faible
- **WHEN** `change7d` vaut 0,4
- **THEN** il s'affiche « +0,4 % » dans le cran « neutre »

## MODIFIED Requirements

### Requirement: Chargement de la page
Tant que la dernière réponse a `refreshing` = `true`, `news.refreshing` = `true` ou `revisions.refreshing` = `true`, la page SHALL redemander l'endpoint de la valeur toutes les 2,5 s, et mettre à jour ses sections. L'interrogation s'arrête quand les trois valent `false`, ou quand l'utilisateur quitte la page.

#### Scenario: Actualités qui arrivent
- **WHEN** la page s'ouvre avec `news.refreshing` = `true`
- **THEN** la page interroge l'API jusqu'à ce que `news.refreshing` vaille `false`, puis affiche les articles sans action de l'utilisateur

#### Scenario: Révisions qui arrivent
- **WHEN** la page s'ouvre avec `revisions.refreshing` = `true`, alors que `refreshing` et `news.refreshing` valent `false`
- **THEN** la page interroge l'API jusqu'à ce que `revisions.refreshing` vaille `false`, puis affiche les révisions sans action de l'utilisateur

#### Scenario: Départ de la page
- **WHEN** l'utilisateur revient au tableau pendant une interrogation
- **THEN** plus aucune requête n'est envoyée pour cette valeur
