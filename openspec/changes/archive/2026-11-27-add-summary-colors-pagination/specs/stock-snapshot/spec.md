# Spec Delta

## MODIFIED Requirements

### Requirement: Liste des valeurs d'un indice
Le système SHALL exposer `GET /api/markets/{market}/indices/{index}/stocks`. La liste complète de l'indice contient une fiche par constituant, y compris pour les valeurs dont la récupération a échoué. L'endpoint trie et pagine cette liste selon les exigences « Tri côté serveur » et « Pagination ». Le filtrage n'est pas assuré par cet endpoint.

#### Scenario: Indice en cache
- **WHEN** un client appelle `GET /api/markets/us/indices/nasdaq100/stocks` alors que le cache du marché `us` est rempli
- **THEN** la réponse contient une fiche par constituant du Nasdaq 100, et aucune valeur qui n'appartient qu'au S&P 100

## ADDED Requirements

### Requirement: Pagination
L'endpoint SHALL accepter les paramètres `offset` (entier ≥ 0, 0 par défaut) et `limit` (entier de 1 à 500, sans limite par défaut). Il renvoie les fiches de rang `offset` à `offset + limit − 1` de la liste triée, et `total`, le nombre de constituants de l'indice. Un paramètre hors bornes donne une erreur 422.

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
