# analyst-revisions Specification

## Purpose

Mesure comment le jugement des analystes sur une valeur évolue (« dérivée seconde ») : variation des votes buy, hold et sell, calculée sur les votes déjà en cache et servie à la page de la valeur.

## Requirements

### Requirement: Bloc des révisions dans la réponse d'une valeur
La réponse de `GET /api/stocks/{ticker}` SHALL contenir `revisions`, de la forme `{ votes }`, où `votes` est la variation des votes. Le bloc est calculé à chaque réponse sur les votes en cache : il n'appelle pas Yahoo et ne lance aucune récupération.

#### Scenario: Bloc des révisions
- **WHEN** un client ouvre `GET /api/stocks/MSFT`
- **THEN** `revisions` ne contient que `votes`, et aucune récupération n'est lancée pour la valeur

### Requirement: Variation des votes
`revisions.votes` SHALL comparer les votes du mois en cours (`0m` de `consensusTrend`) à ceux de `-1m`, `-2m` puis `-3m`, dans cet ordre. Chaque élément a la forme `{ since, buy, hold, sell, scoreFrom, scoreTo, scoreChange }` : `buy` regroupe strong buy et buy, `sell` regroupe sell et strong sell, chacun étant l'écart du nombre de votes. Il est calculé sur les votes en cache, sans appel Yahoo. Un mois absent de `consensusTrend` ne donne pas d'élément.

#### Scenario: Votes en hausse
- **WHEN** `consensusTrend` donne pour `-1m` 8 strong buy, 20 buy, 10 hold, 1 sell, 0 strong sell, et pour `0m` 10 strong buy, 20 buy, 8 hold, 1 sell, 0 strong sell
- **THEN** l'élément `since` = `-1m` vaut `buy` = 2, `hold` = −2, `sell` = 0, `scoreFrom` = 2,10, `scoreTo` = 2,00 et `scoreChange` = −0,10

#### Scenario: Mois manquant
- **WHEN** `consensusTrend` ne contient que `-1m` et `0m`
- **THEN** `revisions.votes` ne contient que l'élément `since` = `-1m`

#### Scenario: Votes jamais enregistrés
- **WHEN** `consensusTrend` vaut `null` ou ne contient pas `0m`
- **THEN** `revisions.votes` est une liste vide

### Requirement: Score des votes
Le score d'un mois SHALL être la moyenne des votes pondérés de 1 (strong buy) à 5 (strong sell), arrondie à 2 décimales, comme le score moyen Yahoo. Il vaut `null` si le mois ne compte aucun vote ; `scoreChange` (`scoreTo` − `scoreFrom`) vaut alors `null`. Un `scoreChange` négatif est une amélioration.

#### Scenario: Calcul du score
- **WHEN** un mois compte 10 strong buy, 20 buy, 8 hold, 1 sell et 0 strong sell
- **THEN** son score vaut 2,00

#### Scenario: Mois sans vote
- **WHEN** le mois `-3m` ne compte aucun vote
- **THEN** l'élément `since` = `-3m` a `scoreFrom` = `null` et `scoreChange` = `null`
