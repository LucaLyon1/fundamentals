# market-universe Specification

## Purpose

Définit les marchés que l'outil couvre, les indices proposés dans chaque marché et la liste des valeurs qui composent chaque indice. L'utilisateur travaille ainsi toujours sur un univers explicite et stable : un marché, puis un indice.

## Requirements

### Requirement: Marchés disponibles
Le système SHALL proposer exactement trois marchés :
- `us` (« États-Unis ») ;
- `europe` (« Europe ») ;
- `asia` (« Asie »).

Chaque marché a un identifiant stable, un libellé en français et la liste ordonnée de ses indices. Chaque indice a une devise de référence (`currency`) : la devise de cotation de la majorité de ses constituants.

#### Scenario: Liste des marchés
- **WHEN** un client appelle `GET /api/markets`
- **THEN** la réponse contient les marchés `us`, `europe` et `asia`, chacun avec son identifiant, son libellé et ses indices ; chaque indice a un identifiant, un libellé, un nombre de valeurs et une devise de référence

#### Scenario: Devises de référence
- **WHEN** un client appelle `GET /api/markets`
- **THEN** `sp100` et `nasdaq100` ont `currency` = `USD`, `eurostoxx50` a `EUR`, `ftse100` a `GBp` et `nikkei225` a `JPY`

### Requirement: Indices par marché
Le système SHALL proposer les indices suivants, chacun défini par une liste de constituants embarquée dans le projet :
- `us` : `sp100` (« S&P 100 ») et `nasdaq100` (« Nasdaq 100 ») ;
- `europe` : `eurostoxx50` (« Euro Stoxx 50 ») et `ftse100` (« FTSE 100 ») ;
- `asia` : `nikkei225` (« Nikkei 225 »).

Chaque constituant est identifié par son ticker Yahoo Finance.

#### Scenario: Constituants du Nasdaq 100
- **WHEN** la liste de l'indice `nasdaq100` est chargée
- **THEN** elle contient `AAPL` et `ASML`, mais pas `JPM`, qui n'appartient qu'au S&P 100

#### Scenario: Suffixes de place
- **WHEN** les listes des indices européens sont chargées
- **THEN** les tickers portent les suffixes de place Yahoo (par exemple `MC.PA` dans `eurostoxx50` et `HSBA.L` dans `ftse100`)

### Requirement: Pas de vue fusionnée
Le système SHALL servir les valeurs indice par indice. Aucun endpoint ne renvoie l'ensemble fusionné des constituants d'un marché.

#### Scenario: Marché sans indice
- **WHEN** un client appelle `GET /api/markets/us/stocks`
- **THEN** la réponse a le statut 404

### Requirement: Valeur appartenant à plusieurs indices
Une valeur qui appartient à plusieurs indices d'un même marché SHALL figurer dans la liste de chacun de ces indices, avec des données identiques. Son champ `indices` donne les identifiants de tous les indices du marché dont elle fait partie.

#### Scenario: Valeur commune au S&P 100 et au Nasdaq 100
- **WHEN** un client consulte successivement `sp100` puis `nasdaq100`
- **THEN** `AAPL` figure dans les deux listes, avec les mêmes données et `indices` = `["sp100", "nasdaq100"]`

### Requirement: Marché ou indice inconnu
Le système SHALL répondre par une erreur 404 quand le marché demandé n'existe pas, ou quand l'indice demandé n'appartient pas au marché.

#### Scenario: Marché inexistant
- **WHEN** un client appelle `GET /api/markets/mars/indices/sp100/stocks`
- **THEN** la réponse a le statut 404 et un message indiquant que le marché est inconnu

#### Scenario: Indice hors du marché
- **WHEN** un client appelle `GET /api/markets/us/indices/ftse100/stocks`
- **THEN** la réponse a le statut 404 et un message indiquant que l'indice n'appartient pas au marché
