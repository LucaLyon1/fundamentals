# stock-snapshot Specification

## Purpose

Décrit la fiche de données d'une valeur, c'est-à-dire les champs récupérés depuis Yahoo Finance et les indicateurs calculés à partir d'eux, telle que l'API la sert aux écrans du screener.

## Requirements

### Requirement: Liste des valeurs d'un indice
Le système SHALL exposer `GET /api/markets/{market}/indices/{index}/stocks`. La liste complète de l'indice contient une fiche par constituant, y compris pour les valeurs dont la récupération a échoué. L'endpoint trie et pagine cette liste selon les exigences « Tri côté serveur » et « Pagination ». Le filtrage n'est pas assuré par cet endpoint.

#### Scenario: Indice en cache
- **WHEN** un client appelle `GET /api/markets/us/indices/nasdaq100/stocks` alors que le cache du marché `us` est rempli
- **THEN** la réponse contient une fiche par constituant du Nasdaq 100, et aucune valeur qui n'appartient qu'au S&P 100

### Requirement: Identité de la valeur
Chaque fiche SHALL contenir :
- `ticker` : le ticker Yahoo ;
- `name` : le nom de la société ;
- `sector` : le secteur Yahoo ;
- `currency` : la devise de cotation telle que Yahoo la rapporte ;
- `financialCurrency` : la devise dans laquelle la société publie ses comptes, telle que Yahoo la rapporte ;
- `indices` : les identifiants des indices du marché dont la valeur fait partie.

#### Scenario: Valeur londonienne
- **WHEN** la fiche de `HSBA.L` est servie
- **THEN** elle contient `ticker` = `HSBA.L`, un `name`, un `sector`, `currency` = `GBp`, `financialCurrency` = `USD` et `indices` = `["ftse100"]`

### Requirement: Valorisation
Chaque fiche SHALL contenir :
- `pe` : le P/E trailing (12 derniers mois) ;
- `eps` : l'EPS trailing, exprimé dans la devise des comptes (`financialCurrency`) ;
- `peg` : le ratio PEG ;
- `marketCap` : la capitalisation boursière, sans conversion, dans la devise de cotation. Pour une valeur cotée en pence (`GBp`), elle est exprimée en livres (GBP).

#### Scenario: Valeur bénéficiaire
- **WHEN** Yahoo fournit un P/E trailing de 28,4 pour une valeur
- **THEN** la fiche contient `pe` = 28.4

#### Scenario: Capitalisation d'une valeur cotée en pence
- **WHEN** la fiche de `HSBA.L` est servie, avec un cours de 1 245,4 pence
- **THEN** `marketCap` est de l'ordre de 2 × 10¹¹, c'est-à-dire en livres et non en pence

### Requirement: Dividende
Chaque fiche SHALL contenir :
- `dividendYield` : le rendement du dividende, exprimé en pourcentage (2.35 signifie 2,35 %) ;
- `exDividendDate` : la date ex-dividende la plus récente connue de Yahoo, au format ISO `YYYY-MM-DD`, qu'elle soit passée ou future.

#### Scenario: Valeur qui verse un dividende
- **WHEN** Yahoo rapporte un rendement de 2,35 % et une date ex-dividende au 14 février 2027
- **THEN** la fiche contient `dividendYield` = 2.35 et `exDividendDate` = `2027-02-14`

### Requirement: Société sans dividende
Le système SHALL renvoyer `dividendYield` = 0 pour une société dont les données ont été récupérées mais qui ne verse pas de dividende. La valeur `null` est réservée au cas où le rendement n'a pas pu être récupéré.

#### Scenario: Valeur sans dividende
- **WHEN** les données d'une valeur sont récupérées et Yahoo ne rapporte ni rendement ni montant de dividende
- **THEN** la fiche contient `dividendYield` = 0 et `exDividendDate` = `null`

#### Scenario: Valeur jamais récupérée
- **WHEN** une valeur a le statut `unavailable`
- **THEN** son `dividendYield` est `null`

### Requirement: Consensus des analystes
Chaque fiche SHALL contenir :
- `recommendationScore` : le score moyen Yahoo, de 1 (strong buy) à 5 (strong sell) ;
- `recommendationLabel` : l'étiquette dérivée du score ;
- `analystCount` : le nombre d'analystes ;
- `recommendationBreakdown` : les votes du mois en cours, avec les comptes `strongBuy`, `buy`, `hold`, `sell` et `strongSell`.

#### Scenario: Répartition des votes
- **WHEN** Yahoo rapporte pour le mois en cours 10 strong buy, 20 buy, 8 hold, 1 sell et 0 strong sell
- **THEN** `recommendationBreakdown` vaut `{strongBuy: 10, buy: 20, hold: 8, sell: 1, strongSell: 0}`

### Requirement: Étiquette de consensus
Le système SHALL dériver `recommendationLabel` de `recommendationScore` selon ces seuils :
- score < 1,5 : `strong_buy` ;
- score < 2,5 : `buy` ;
- score < 3,5 : `hold` ;
- score < 4,5 : `sell` ;
- sinon : `strong_sell`.

L'étiquette est nulle si le score est inconnu.

#### Scenario: Score à la frontière
- **WHEN** le score vaut 2.5
- **THEN** l'étiquette est `hold`

#### Scenario: Score faible
- **WHEN** le score vaut 1.3
- **THEN** l'étiquette est `strong_buy`

### Requirement: Objectif de cours et dernière clôture
Chaque fiche SHALL contenir :
- `targetPrice` : l'objectif de cours moyen des analystes ;
- `lastClose` : la clôture de la dernière séance terminée ;
- `lastCloseDate` : la date de cette séance, au format ISO.

Ces prix sont exprimés dans la devise de cotation.

#### Scenario: Clôture de la veille
- **WHEN** les données d'une valeur US sont récupérées un mardi matin, heure de Paris
- **THEN** `lastClose` est la clôture du lundi et `lastCloseDate` est la date de ce lundi

### Requirement: Upside
Le système SHALL calculer :
- `upside` = `targetPrice` − `lastClose` ;
- `upsidePct` = (`targetPrice` / `lastClose` − 1) × 100.

Les deux valeurs sont nulles si l'un des deux prix est absent.

#### Scenario: Upside positif
- **WHEN** `targetPrice` = 120 et `lastClose` = 100
- **THEN** `upside` = 20 et `upsidePct` = 20.0

#### Scenario: Objectif absent
- **WHEN** aucun objectif de cours n'est disponible
- **THEN** `upside` et `upsidePct` sont nuls

### Requirement: Volatilité historique
Le système SHALL calculer `vol10`, `vol20`, `vol30` et `vol50`. Pour N séances, la volatilité est l'écart-type échantillon des N derniers rendements logarithmiques journaliers de clôture, multiplié par √252 et exprimé en pourcentage.

#### Scenario: Historique suffisant
- **WHEN** au moins 51 clôtures journalières sont disponibles
- **THEN** les quatre volatilités sont renseignées, `vol10` étant calculée sur les 10 derniers rendements

#### Scenario: Historique trop court
- **WHEN** seules 25 clôtures sont disponibles, par exemple pour une introduction en bourse récente
- **THEN** `vol10` et `vol20` sont renseignées, `vol30` et `vol50` sont nulles

### Requirement: Prochaine publication de résultats
Chaque fiche SHALL contenir `nextEarningsDate` : la première date de publication des résultats postérieure ou égale à la date du jour, au format ISO. Le champ est nul si Yahoo ne fournit aucune date future.

#### Scenario: Fourchette de dates
- **WHEN** Yahoo annonce les résultats entre le 28 et le 30 janvier 2027
- **THEN** `nextEarningsDate` = `2027-01-28`

### Requirement: Données manquantes
Le système SHALL renvoyer `null` pour tout champ que Yahoo ne fournit pas ou qui ne peut pas être calculé, sauf `dividendYield`, qui suit l'exigence « Société sans dividende ». Un champ manquant ne fait jamais échouer la fiche ni la réponse.

#### Scenario: PEG absent
- **WHEN** Yahoo ne fournit pas de ratio PEG pour une valeur
- **THEN** `peg` est `null`, et les autres champs de la fiche sont renseignés normalement

### Requirement: Pagination
L'endpoint SHALL accepter les paramètres `offset` (entier ≥ 0, 0 par défaut) et `limit` (entier de 1 à 500, sans limite par défaut). Il renvoie les fiches de rang `offset` à `offset + limit − 1` de la liste filtrée (spec `index-filters`) puis triée, et `total`, le nombre de constituants de l'indice. Un paramètre hors bornes donne une erreur 422.

#### Scenario: Première page
- **WHEN** un client appelle l'endpoint du S&P 100 avec `limit=20`
- **THEN** la réponse contient 20 fiches et `total` = 101

#### Scenario: Dernière page incomplète
- **WHEN** un client appelle l'endpoint du S&P 100 avec `offset=100&limit=20`
- **THEN** la réponse contient 1 fiche et `total` = 101

#### Scenario: Sans paramètre
- **WHEN** un client appelle l'endpoint sans `offset` ni `limit`
- **THEN** la réponse contient toutes les fiches de l'indice

#### Scenario: Limite invalide
- **WHEN** un client appelle l'endpoint avec `limit=0`
- **THEN** l'API répond 422

#### Scenario: Pagination d'une liste filtrée
- **WHEN** 12 valeurs du S&P 100 sont du secteur Technology et qu'un client appelle l'endpoint avec `sector=Technology&offset=10&limit=20`
- **THEN** la réponse contient 2 fiches et `total` = 101

### Requirement: Tri côté serveur
L'endpoint SHALL accepter `sort`, une clé de tri, et `order` (`asc` ou `desc`, `asc` par défaut). Il trie toute la liste de l'indice avant la pagination. Les fiches dont la clé vaut `null` sont en fin de liste quel que soit le sens, et les ex æquo gardent l'ordre de l'indice. Sans `sort`, l'ordre est celui de la liste de l'indice.

#### Scenario: Plus fortes capitalisations
- **WHEN** un client appelle l'endpoint avec `sort=marketCap&order=desc&limit=20`
- **THEN** la réponse contient les 20 plus fortes capitalisations de tout l'indice, dans l'ordre décroissant

#### Scenario: Valeurs absentes en fin de liste
- **WHEN** un client trie par `peg`, d'abord en `asc`, puis en `desc`
- **THEN** dans les deux cas, les fiches sans `peg` sont en fin de liste

#### Scenario: Tri par nom
- **WHEN** un client trie par `name` en `asc`
- **THEN** les noms sont classés par ordre alphabétique, sans tenir compte de la casse ni des accents

### Requirement: Clés de tri
Les clés de tri acceptées SHALL être les champs de fiche suivants : `name`, `sector`, `lastClose`, `dayChangePct`, `marketCap`, `vol10`, `vol20`, `vol30`, `vol50`, `pe`, `eps`, `peg`, `dividendYield`, `exDividendDate`, `recommendationScore`, `targetPrice`, `upsidePct`, `nextEarningsDate`. Une autre clé, ou un `order` autre que `asc` ou `desc`, donne une erreur 422.

#### Scenario: Clé inconnue
- **WHEN** un client appelle l'endpoint avec `sort=foo`
- **THEN** l'API répond 422

#### Scenario: Tri par date
- **WHEN** un client trie par `nextEarningsDate` en `asc`
- **THEN** les fiches sont classées de la publication la plus proche à la plus lointaine, celles sans date en fin de liste

### Requirement: Variation du jour
Chaque fiche SHALL contenir :
- `dayChange` = `lastClose` − la clôture de la séance close précédente ;
- `dayChangePct` = (`lastClose` / clôture précédente − 1) × 100.

Ces deux champs sont nuls si l'historique compte moins de deux séances closes.

#### Scenario: Hausse
- **WHEN** la séance précédente a clôturé à 100 et la dernière à 101,84
- **THEN** `dayChange` ≈ 1,84 et `dayChangePct` ≈ 1,84

#### Scenario: Une seule séance
- **WHEN** l'historique d'une valeur ne compte qu'une séance close
- **THEN** `dayChange` et `dayChangePct` sont nuls
