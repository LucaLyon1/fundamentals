# stock-news Specification

## Purpose

Fournit les dernières actualités d'une valeur à sa page individuelle. Elles sont récupérées auprès de Yahoo à la demande, en arrière-plan, et gardées en cache quelques heures pour ménager Yahoo.

## Requirements

### Requirement: Actualités dans la réponse d'une valeur
La réponse de `GET /api/stocks/{ticker}` SHALL contenir `news`, avec :
- `items` : au plus 10 articles, du plus récent au plus ancien ;
- `fetchedAt` : l'horodatage ISO 8601 UTC de la dernière récupération réussie, ou `null` ;
- `refreshing` : `true` si une récupération est en cours pour cette valeur.

#### Scenario: Actualités en cache
- **WHEN** les actualités de `AAPL` ont été récupérées il y a une heure
- **THEN** `news.items` contient ces articles, `news.fetchedAt` vaut l'heure de récupération et `news.refreshing` vaut `false`

### Requirement: Format d'un article
Chaque article SHALL contenir :
- `title` : le titre ;
- `publisher` : le nom de la source ;
- `publishedAt` : la date de publication, ISO 8601 UTC ;
- `url` : le lien vers l'article ;
- `summary` : le résumé, ou `null`.

Un article sans titre ou sans lien est écarté, de même qu'un doublon (même lien ou même titre qu'un article déjà retenu).

#### Scenario: Article Yahoo
- **WHEN** Yahoo renvoie un article titré « Apple gains smartphone share », publié par « Yahoo Finance » le 2026-11-27 à 13:41:24 UTC
- **THEN** l'article a `title` = « Apple gains smartphone share », `publisher` = « Yahoo Finance » et `publishedAt` = `2026-11-27T13:41:24Z`

#### Scenario: Doublon
- **WHEN** Yahoo renvoie deux fois l'article « Allstate Joins Growing List of Companies Hit by Tech Outages »
- **THEN** il n'apparaît qu'une fois dans `news.items`

#### Scenario: Article incomplet
- **WHEN** un article de Yahoo n'a pas de lien
- **THEN** il n'apparaît pas dans `news.items`

### Requirement: Récupération à la demande, en arrière-plan
Quand l'endpoint d'une valeur est appelé et que ses actualités n'ont jamais été récupérées, ou l'ont été il y a plus de 6 heures, le système SHALL lancer leur récupération en arrière-plan et répondre immédiatement avec le cache existant et `news.refreshing` = `true`. Yahoo n'est jamais appelé pendant la requête HTTP.

#### Scenario: Première ouverture
- **WHEN** un client ouvre la page de `MSFT`, dont les actualités n'ont jamais été récupérées
- **THEN** la réponse arrive sans attendre, avec `news.items` vide et `news.refreshing` = `true`, et une réponse ultérieure contient les articles

#### Scenario: Cache récent
- **WHEN** les actualités de `MSFT` ont été récupérées il y a 2 heures
- **THEN** aucun appel Yahoo n'est lancé

### Requirement: Une seule récupération par valeur
Le système SHALL exécuter au plus une récupération d'actualités à la fois pour une même valeur. Elle suit la politique de tentatives du rafraîchissement des marchés : jusqu'à 3 tentatives, avec un délai croissant, en cas de rate-limit ou d'erreur transitoire.

#### Scenario: Requêtes simultanées
- **WHEN** cinq requêtes sur la page de `MSFT` arrivent pendant que ses actualités sont en cours de récupération
- **THEN** une seule récupération est en cours

### Requirement: Échec de récupération
En cas d'échec après les tentatives prévues, le système SHALL conserver les actualités déjà en cache, sans mettre à jour `fetchedAt`. Aucune nouvelle récupération n'est lancée pour cette valeur pendant 15 minutes, pour que l'interrogation périodique de la page ne relance pas Yahoo en boucle.

#### Scenario: Yahoo indisponible
- **WHEN** la récupération des actualités de `AAPL` échoue, alors que des articles de la veille sont en cache
- **THEN** la réponse suivante contient les articles de la veille et `news.refreshing` = `false`, sans nouvel appel à Yahoo

#### Scenario: Nouvel essai après échec
- **WHEN** la page de `AAPL` est ouverte 15 minutes après l'échec de la récupération de ses actualités
- **THEN** une nouvelle récupération est lancée

### Requirement: Persistance des actualités
Le système SHALL conserver les actualités en cache entre deux redémarrages du serveur.

#### Scenario: Redémarrage
- **WHEN** le serveur redémarre une heure après la récupération des actualités de `AAPL`
- **THEN** la page de `AAPL` sert ces actualités sans appeler Yahoo
