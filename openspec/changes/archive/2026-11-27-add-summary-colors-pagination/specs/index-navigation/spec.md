# Spec Delta

## MODIFIED Requirements

### Requirement: Fraîcheur des données
La barre supérieure SHALL afficher la date de la dernière clôture (`lastCloseDate` de la réponse, calculée sur tout l'indice) et l'heure du dernier rafraîchissement (`lastRefreshedAt`), en heure locale du navigateur et au format français.

#### Scenario: Données en cache
- **WHEN** l'indice affiché a été rafraîchi le 27/11/2026 à 12:00 heure de Paris, et sa dernière clôture date du 26/11/2026
- **THEN** la barre affiche la clôture du 26/11/2026 et un rafraîchissement le 27/11/2026 à 12:00

#### Scenario: Jamais rafraîchi
- **WHEN** `lastRefreshedAt` est `null`
- **THEN** la barre n'affiche pas d'heure de rafraîchissement, mais indique qu'un premier chargement est en cours

### Requirement: Progression du chargement
Tant que `refreshing` vaut `true`, la barre supérieure SHALL indiquer qu'un chargement est en cours, et la progression sous la forme « N / total ». N est `okCount` et total est `total`, tous deux calculés par l'API sur tout l'indice, et non sur les seules lignes chargées.

#### Scenario: Premier chargement à mi-parcours
- **WHEN** 40 des 101 valeurs du Nasdaq 100 ont été récupérées pendant le premier chargement, et 20 lignes sont affichées
- **THEN** la barre affiche un indicateur de chargement avec « 40 / 101 »

#### Scenario: Chargement terminé
- **WHEN** `refreshing` passe à `false`
- **THEN** l'indicateur de chargement disparaît
