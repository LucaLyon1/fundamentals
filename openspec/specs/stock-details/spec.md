# stock-details Specification

## Purpose

Sert, pour une valeur donnée, tout ce qu'affiche sa page individuelle : sa fiche, son historique de cours, ses données approfondies et le détail du consensus des analystes. Ces données sont récupérées lors du rafraîchissement du marché, sans appel Yahoo supplémentaire.

## Requirements

### Requirement: Endpoint d'une valeur
Le système SHALL exposer `GET /api/stocks/{ticker}`, où `ticker` est le ticker Yahoo d'un constituant de l'univers. La réponse contient `market`, `indices`, `lastRefreshedAt`, `refreshing`, `stock` (la fiche, identique à celle de la liste de l'indice), `history`, `details`, `consensusTrend`, `targetRange`, `news` (spec `stock-news`) et `revisions` (spec `analyst-revisions`). Un ticker absent de l'univers donne une erreur 404.

#### Scenario: Valeur connue
- **WHEN** un client appelle `GET /api/stocks/AAPL`
- **THEN** la réponse contient `market` = `us`, `indices` = `["sp100", "nasdaq100"]` et la fiche de `AAPL`

#### Scenario: Ticker inconnu
- **WHEN** un client appelle `GET /api/stocks/ZZZZ`
- **THEN** l'API répond 404

### Requirement: Fraîcheur de la page d'une valeur
L'endpoint d'une valeur SHALL appliquer les règles de fraîcheur du marché de la valeur (spec `market-data-refresh`). Si le marché est périmé, il lance le rafraîchissement du marché en arrière-plan, et répond immédiatement avec le cache et `refreshing` = `true`.

#### Scenario: Marché périmé
- **WHEN** un client ouvre `GET /api/stocks/HSBA.L` alors que le marché `europe` a été rafraîchi il y a 26 heures
- **THEN** la réponse arrive sans attendre, avec `refreshing` = `true`, et un rafraîchissement du marché `europe` démarre

### Requirement: Historique de cours
`history` SHALL lister les clôtures des séances closes des 6 derniers mois, de la plus ancienne à la plus récente. Chaque point a la forme `{ date, close }`, avec `date` au format ISO et `close` dans la devise de cotation. La liste est vide tant que l'historique n'a pas été enregistré.

#### Scenario: Historique enregistré
- **WHEN** le marché de la valeur a été rafraîchi depuis la mise en place de cet endpoint
- **THEN** `history` contient une centaine de points, et son dernier point a la date et la valeur de `stock.lastCloseDate` et `stock.lastClose`

#### Scenario: Cache antérieur
- **WHEN** la fiche en cache date d'avant l'enregistrement des historiques
- **THEN** `history` est une liste vide, et `details`, `consensusTrend` et `targetRange` valent `null`

### Requirement: Données approfondies
`details` SHALL contenir ces champs, chacun valant `null` si Yahoo ne le fournit pas :
- `totalRevenue`, `totalDebt`, `totalCash`, `freeCashflow` : montants dans la devise des comptes ;
- `revenueGrowth`, `earningsGrowth` : croissance sur un an, en % ;
- `grossMargin`, `operatingMargin`, `profitMargin`, `returnOnEquity` : en % ;
- `debtToEquity` : ratio (0,84 signifie 84 %) ;
- `beta` ;
- `fiftyTwoWeekHigh`, `fiftyTwoWeekLow` : dans la devise de cotation.

#### Scenario: Pourcentages
- **WHEN** Yahoo rapporte `operatingMargins` = 0,33 et `revenueGrowth` = 0,117
- **THEN** `details.operatingMargin` vaut 33,0 et `details.revenueGrowth` vaut 11,7

#### Scenario: Dette sur fonds propres
- **WHEN** Yahoo rapporte `debtToEquity` = 84,286
- **THEN** `details.debtToEquity` vaut 0,84286

### Requirement: Détail du consensus
`consensusTrend` SHALL lister les votes des analystes pour le mois en cours et les trois mois précédents, du plus ancien au plus récent. Chaque élément a la forme `{ period, strongBuy, buy, hold, sell, strongSell }`, avec `period` ∈ `-3m`, `-2m`, `-1m`, `0m`. Un mois que Yahoo ne fournit pas est absent de la liste.

#### Scenario: Quatre mois de votes
- **WHEN** Yahoo fournit les recommandations des périodes `0m` à `-3m`
- **THEN** `consensusTrend` contient 4 éléments, dans l'ordre `-3m`, `-2m`, `-1m`, `0m`

### Requirement: Fourchette des objectifs de cours
`targetRange` SHALL contenir `low`, `mean`, `median` et `high`, les objectifs de cours des analystes dans la devise de cotation, chacun valant `null` si Yahoo ne le fournit pas.

#### Scenario: Fourchette complète
- **WHEN** Yahoo rapporte un objectif bas de 250, moyen de 345,63, médian de 355 et haut de 425
- **THEN** `targetRange` vaut `{ low: 250, mean: 345.63, median: 355, high: 425 }`

### Requirement: Enregistrement lors du rafraîchissement du marché
Le système SHALL enregistrer l'historique, les données approfondies, le détail du consensus et la fourchette des objectifs à chaque récupération réussie d'une valeur, pendant le rafraîchissement de son marché, sans appel Yahoo supplémentaire. En cas d'échec, les données précédentes sont conservées.

#### Scenario: Rafraîchissement d'un marché
- **WHEN** le marché `us` est rafraîchi
- **THEN** le nombre d'appels Yahoo par valeur est le même qu'avant ce change, et l'endpoint de chaque valeur US sert un historique et des données approfondies

#### Scenario: Échec d'une valeur
- **WHEN** la récupération d'une valeur échoue alors que ses détails avaient été enregistrés la veille
- **THEN** l'endpoint de la valeur sert les détails de la veille
