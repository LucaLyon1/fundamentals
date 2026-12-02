# universe-quotes Specification

## Purpose

Tient à jour, pour toutes les valeurs de tous les marchés, une couche légère de données récupérée par appels groupés : cotation, valorisation, consensus, volatilité, performances et capitalisation en euros. Le Screener multi-marchés s'appuie dessus.

## Requirements

### Requirement: Univers complet
L'univers SHALL regrouper toutes les valeurs des listes d'indices de tous les marchés, chacune une seule fois. Chaque valeur porte son marché et la liste de ses indices, comme les fiches de `stock-snapshot`.

#### Scenario: Valeur commune à deux indices
- **WHEN** l'univers est construit
- **THEN** `AAPL` y figure une seule fois, avec le marché `us` et les indices `["sp100", "nasdaq100"]`

#### Scenario: Taille de l'univers
- **WHEN** les listes d'indices sont celles du 30/11/2026
- **THEN** l'univers compte 542 valeurs : 167 aux États-Unis, 150 en Europe, 225 en Asie

### Requirement: Récupération groupée
Le rafraîchissement de l'univers SHALL obtenir :
- les cotations de toutes les valeurs, et les taux de change de l'euro, en une seule requête de cotation groupée ;
- les clôtures quotidiennes des 6 derniers mois par requêtes d'historiques groupées, de 20 valeurs au plus chacune.

Les requêtes sont envoyées l'une après l'autre, sans parallélisme. Chacune est retentée avec un délai croissant en cas de limitation de débit ou d'erreur transitoire.

#### Scenario: Nombre de requêtes
- **WHEN** l'univers de 542 valeurs est rafraîchi
- **THEN** le rafraîchissement envoie 1 requête de cotation et 28 requêtes d'historiques, hors nouvelles tentatives

### Requirement: Champs de cotation
Chaque valeur de l'univers SHALL contenir, à partir de la cotation groupée :
- `currency` et `marketCap` (devise de cotation, sans conversion) ;
- `pe` (PER trailing) et `forwardPe` (PER prévisionnel) ;
- `priceToBook` ;
- `dividendYield` en %, qui suit la règle « Société sans dividende » de `stock-snapshot`.

Un champ que Yahoo ne fournit pas vaut `null`.

#### Scenario: Pas de dividende
- **WHEN** Yahoo ne rapporte pour une valeur ni rendement ni montant de dividende
- **THEN** son `dividendYield` vaut 0

### Requirement: Consensus et résultats de la cotation
Chaque valeur SHALL contenir, à partir de la cotation groupée :
- `recommendationScore`, la note moyenne des analystes, et `recommendationLabel`, l'étiquette dérivée de cette note selon les seuils de `stock-snapshot` ;
- `nextEarningsDate`, la prochaine date de résultats, si elle est postérieure ou égale à la date du jour.

#### Scenario: Consensus
- **WHEN** Yahoo rapporte pour une valeur une note moyenne « 2.0 - Buy »
- **THEN** son `recommendationScore` vaut 2.0 et son `recommendationLabel` vaut `buy`

#### Scenario: Résultats passés
- **WHEN** la date de résultats rapportée par Yahoo est antérieure à la date du jour
- **THEN** `nextEarningsDate` vaut `null`

### Requirement: Champs calculés sur l'historique
Chaque valeur SHALL contenir, calculés sur ses clôtures des séances terminées :
- `lastClose` et `lastCloseDate` ;
- `dayChangePct` ;
- `vol10`, `vol30` et `vol50`, selon la formule de `stock-snapshot` ;
- `perf1m` et `perf3m`, en %, la dernière clôture rapportée à celle d'il y a 21 et 63 séances.

Un champ dont l'historique est trop court vaut `null`.

#### Scenario: Performance sur un mois
- **WHEN** la dernière clôture vaut 110 et celle d'il y a 21 séances 100
- **THEN** `perf1m` vaut 10,0

#### Scenario: Introduction récente
- **WHEN** une valeur ne compte que 40 séances closes
- **THEN** `perf1m` et `vol30` sont renseignés, `perf3m` et `vol50` valent `null`

### Requirement: Écarts aux repères de cours
Chaque valeur SHALL contenir, en %, l'écart de `lastClose` :
- à son plus haut sur 52 semaines (`fromHigh52w`, négatif ou nul) ;
- à son plus bas sur 52 semaines (`fromLow52w`, positif ou nul) ;
- à sa moyenne mobile 200 jours (`fromMa200`).

Chaque écart vaut `null` si son repère est inconnu.

#### Scenario: Sous la moyenne mobile
- **WHEN** la dernière clôture vaut 90 et la moyenne mobile 200 jours 100
- **THEN** `fromMa200` vaut −10,0

### Requirement: Capitalisation en euros
Chaque valeur SHALL contenir `marketCapEur`, sa capitalisation convertie en euros au taux du rafraîchissement. Une capitalisation en pence (GBp) est d'abord ramenée aux livres (GBP). `marketCapEur` vaut `null` si la capitalisation ou le taux de sa devise est inconnu.

#### Scenario: Valeur américaine
- **WHEN** une valeur cotée en USD a une capitalisation de 1 100 milliards et que 1 € vaut 1,10 $
- **THEN** son `marketCapEur` vaut 1 000 milliards

#### Scenario: Valeur londonienne
- **WHEN** une valeur cotée en GBp a une capitalisation de 170 milliards et que 1 € vaut 0,85 £
- **THEN** son `marketCapEur` vaut 200 milliards

### Requirement: Taux de change publiés
La réponse de l'univers SHALL contenir `fx` : la date des taux et le nombre d'unités de chaque devise de l'univers (USD, GBP, JPY) pour 1 euro. Toute interface qui affiche un montant converti peut ainsi indiquer le taux et sa date.

#### Scenario: Taux du jour
- **WHEN** l'univers a été rafraîchi le 30/11/2026
- **THEN** `fx` contient la date du 30/11/2026 et un taux pour USD, GBP et JPY

### Requirement: Fraîcheur de l'univers
L'univers SHALL être considéré comme périmé quand son dernier rafraîchissement terminé remonte à plus de 24 heures, ou quand il n'y en a jamais eu. Une requête sur l'univers périmé lance un rafraîchissement en arrière-plan et répond aussitôt avec le cache, accompagné de `refreshing` = `true`. Un seul rafraîchissement de l'univers s'exécute à la fois.

#### Scenario: Premier appel
- **WHEN** l'univers n'a jamais été rafraîchi et qu'un client appelle `GET /api/universe`
- **THEN** la réponse arrive aussitôt, avec les 542 valeurs et leurs seuls champs d'identité, et `refreshing` = `true`

#### Scenario: Univers frais
- **WHEN** l'univers a été rafraîchi il y a 3 heures
- **THEN** aucun rafraîchissement n'est lancé

### Requirement: Tolérance aux échecs de l'univers
Un échec de la requête de cotation SHALL laisser l'univers en cache intact, et ne met pas à jour sa date de rafraîchissement. Un échec d'une requête d'historiques, ou une valeur absente de la réponse de cotation, ne touche que les valeurs concernées. Elles gardent leurs champs précédents, avec le statut `stale`, ou restent `unavailable` si elles n'en ont jamais eu.

#### Scenario: Paquet d'historiques en échec
- **WHEN** une des 28 requêtes d'historiques échoue après ses nouvelles tentatives
- **THEN** les 20 valeurs de ce paquet gardent leurs volatilités et performances précédentes, avec le statut `stale`, et les autres valeurs sont à jour

### Requirement: Endpoint de l'univers
L'API SHALL exposer `GET /api/universe`, qui renvoie `{ lastRefreshedAt, refreshing, total, okCount, fx, stocks }`. `stocks` liste toutes les valeurs de l'univers, triées par ticker, avec leur identité (`ticker`, `name`, `market`, `indices`), les champs de la couche légère, `dataStatus` et `asOf`.

#### Scenario: Réponse complète
- **WHEN** un client appelle `GET /api/universe` avec un univers frais
- **THEN** la réponse contient 542 valeurs, `total` = 542, et pour chacune son marché, ses indices et `marketCapEur`
