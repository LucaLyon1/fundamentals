# analyst-revisions Specification

## Purpose

Mesure comment le jugement des analystes sur une valeur évolue (« dérivée seconde ») : variation des votes, actions des courtiers et révisions des estimations de BPA. Ces données sont servies à la page de la valeur, et récupérées auprès de Yahoo à la demande.

## Requirements

### Requirement: Bloc des révisions dans la réponse d'une valeur
La réponse de `GET /api/stocks/{ticker}` SHALL contenir `revisions`, avec :
- `votes` : la variation des votes ;
- `actions` : les actions des courtiers ;
- `eps` : les révisions de BPA ;
- `fetchedAt` : l'horodatage ISO 8601 UTC de la dernière récupération réussie, ou `null` ;
- `refreshing` : `true` si une récupération est en cours pour cette valeur.

Tant que les révisions n'ont jamais été récupérées, `actions` et `eps` valent `null`.

#### Scenario: Révisions jamais récupérées
- **WHEN** un client ouvre `GET /api/stocks/MSFT` pour la première fois
- **THEN** `revisions.actions` et `revisions.eps` valent `null`, `revisions.fetchedAt` vaut `null` et `revisions.refreshing` vaut `true`

#### Scenario: Révisions en cache
- **WHEN** les révisions de `AAPL` ont été récupérées il y a 3 heures
- **THEN** `revisions.actions` et `revisions.eps` contiennent ces données, `revisions.fetchedAt` vaut l'heure de récupération et `revisions.refreshing` vaut `false`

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

### Requirement: Décompte des actions des courtiers
`revisions.actions.windows` SHALL contenir deux éléments, sur 30 puis 90 jours avant la date de la réponse, de la forme `{ days, upgrades, downgrades, initiations, maintained, targetRaised, targetLowered }`. L'action Yahoo `up` compte un relèvement, `down` un abaissement, `init` une initiation, `main` et `reit` un maintien. Un objectif est relevé si l'objectif après l'action dépasse l'objectif d'avant, et abaissé s'il lui est inférieur.

#### Scenario: Fenêtres
- **WHEN** sur les 90 derniers jours, Yahoo rapporte 3 actions `up` (dont 2 de moins de 30 jours), 1 action `down` vieille de 45 jours et 2 actions `main`
- **THEN** l'élément `days` = 30 a `upgrades` = 2 et `downgrades` = 0, et l'élément `days` = 90 a `upgrades` = 3, `downgrades` = 1 et `maintained` = 2

#### Scenario: Objectif relevé lors d'un maintien
- **WHEN** un courtier maintient Buy il y a 10 jours en passant son objectif de 140 à 165
- **THEN** l'action compte dans `maintained` et dans `targetRaised` des deux fenêtres

#### Scenario: Objectif inconnu
- **WHEN** Yahoo ne fournit pas l'objectif d'avant d'une action
- **THEN** elle ne compte ni dans `targetRaised` ni dans `targetLowered`

### Requirement: Actions récentes des courtiers
`revisions.actions.recent` SHALL lister au plus 10 actions des 90 derniers jours, de la plus récente à la plus ancienne, de la forme `{ date, firm, action, fromGrade, toGrade, priorTarget, target }`. `action` vaut `upgrade`, `downgrade`, `init`, `maintain` ou `reiterate`. Les opinions sont celles du courtier, telles que Yahoo les donne. Une donnée absente vaut `null`. Une action au code inconnu n'est ni listée ni comptée.

#### Scenario: Relèvement
- **WHEN** Morgan Stanley passe de Equal-Weight à Overweight le 2026-11-12, avec un objectif de 140 à 165
- **THEN** l'action a `date` = `2026-11-12`, `firm` = « Morgan Stanley », `action` = `upgrade`, `fromGrade` = « Equal-Weight », `toGrade` = « Overweight », `priorTarget` = 140 et `target` = 165

#### Scenario: Plus de 10 actions
- **WHEN** Yahoo rapporte 25 actions sur les 90 derniers jours
- **THEN** `revisions.actions.recent` contient les 10 plus récentes, et les fenêtres comptent les 25

#### Scenario: Aucune action
- **WHEN** Yahoo ne rapporte aucune action de courtier pour la valeur
- **THEN** `revisions.actions.recent` est vide et tous les compteurs valent 0

### Requirement: Révisions de BPA
`revisions.eps` SHALL lister, dans l'ordre `0q`, `+1q`, `0y`, `+1y` (trimestre en cours, trimestre suivant, exercice en cours, exercice suivant), les éléments `{ period, current, change7d, change30d, change90d, upLast30d, downLast30d, currency }`. `current` est le BPA moyen attendu. Une période que Yahoo ne fournit pas est absente.

#### Scenario: Quatre périodes
- **WHEN** Yahoo fournit la tendance des estimations pour `0q`, `+1q`, `0y` et `+1y`
- **THEN** `revisions.eps` contient 4 éléments, dans cet ordre

#### Scenario: Nombre de révisions
- **WHEN** sur 30 jours, 5 analystes ont relevé leur BPA de l'exercice en cours et 1 l'a abaissé
- **THEN** l'élément `0y` a `upLast30d` = 5 et `downLast30d` = 1

### Requirement: Variation du BPA attendu
`change7d`, `change30d` et `change90d` SHALL valoir, en %, (BPA attendu actuel − BPA attendu il y a 7, 30 ou 90 jours) / |BPA attendu il y a 7, 30 ou 90 jours| × 100. La valeur absolue garde le sens de la révision quand le BPA est négatif. La variation vaut `null` si l'un des deux BPA est inconnu, ou si le BPA d'avant vaut 0.

#### Scenario: Hausse
- **WHEN** le BPA attendu de l'exercice en cours vaut 6,20 et valait 6,00 il y a 30 jours
- **THEN** `change30d` vaut 3,33

#### Scenario: Perte qui se réduit
- **WHEN** le BPA attendu vaut −0,80 et valait −1,00 il y a 90 jours
- **THEN** `change90d` vaut 20,0

#### Scenario: BPA d'avant nul
- **WHEN** le BPA attendu valait 0 il y a 7 jours
- **THEN** `change7d` vaut `null`

### Requirement: Récupération à la demande, en arrière-plan
Quand l'endpoint d'une valeur est appelé et que ses révisions n'ont jamais été récupérées, ou l'ont été il y a plus de 24 heures, le système SHALL lancer leur récupération en arrière-plan et répondre immédiatement avec le cache existant et `revisions.refreshing` = `true`. Yahoo n'est jamais appelé pendant la requête HTTP. Seules les valeurs dont on ouvre la page sont récupérées.

#### Scenario: Première ouverture
- **WHEN** un client ouvre la page de `MSFT`, dont les révisions n'ont jamais été récupérées
- **THEN** la réponse arrive sans attendre, avec `revisions.refreshing` = `true`, et une réponse ultérieure contient les révisions

#### Scenario: Cache récent
- **WHEN** les révisions de `MSFT` ont été récupérées il y a 10 heures
- **THEN** aucun appel Yahoo n'est lancé pour ses révisions

#### Scenario: Rafraîchissement du marché
- **WHEN** le marché `us` est rafraîchi
- **THEN** aucune révision n'est récupérée pour ses valeurs

### Requirement: Une seule récupération des révisions par valeur
Le système SHALL exécuter au plus une récupération des révisions à la fois pour une même valeur. Elle suit la politique de tentatives du rafraîchissement des marchés : jusqu'à 3 tentatives, avec un délai croissant, en cas de rate-limit ou d'erreur transitoire.

#### Scenario: Requêtes simultanées
- **WHEN** cinq requêtes sur la page de `MSFT` arrivent pendant que ses révisions sont en cours de récupération
- **THEN** une seule récupération est en cours

### Requirement: Échec de récupération des révisions
En cas d'échec après les tentatives prévues, le système SHALL conserver les révisions déjà en cache, sans mettre à jour `fetchedAt`. Aucune nouvelle récupération n'est lancée pour cette valeur pendant 15 minutes. Une valeur pour laquelle Yahoo ne rapporte aucune action ni aucune estimation n'est pas un échec : ses listes sont vides et `fetchedAt` est mis à jour.

#### Scenario: Yahoo indisponible
- **WHEN** la récupération des révisions de `AAPL` échoue, alors que celles de la veille sont en cache
- **THEN** la réponse suivante contient les révisions de la veille et `revisions.refreshing` = `false`, sans nouvel appel à Yahoo

#### Scenario: Nouvel essai après échec
- **WHEN** la page de `AAPL` est ouverte 15 minutes après l'échec de la récupération de ses révisions
- **THEN** une nouvelle récupération est lancée

#### Scenario: Valeur sans suivi
- **WHEN** Yahoo ne rapporte ni action de courtier ni estimation de BPA pour `9984.T`
- **THEN** `revisions.actions.recent` et `revisions.eps` sont vides, et `revisions.fetchedAt` vaut l'heure de la récupération

### Requirement: Persistance des révisions
Le système SHALL conserver les révisions en cache entre deux redémarrages du serveur.

#### Scenario: Redémarrage
- **WHEN** le serveur redémarre une heure après la récupération des révisions de `AAPL`
- **THEN** la page de `AAPL` sert ces révisions sans appeler Yahoo
