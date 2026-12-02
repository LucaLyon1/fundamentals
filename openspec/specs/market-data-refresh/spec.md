# market-data-refresh Specification

## Purpose

Encadre la fraîcheur des données servies par le screener : quand le cache est rafraîchi depuis Yahoo Finance, ce qui est servi pendant un rafraîchissement, et comment les échecs et le rate-limit sont absorbés sans bloquer le marché.

## Requirements

### Requirement: Unité de rafraîchissement : le marché
Le système SHALL rafraîchir un marché entier en une fois. Toutes les valeurs de ses indices sont récupérées, et une valeur commune à plusieurs indices ne l'est qu'une fois. La fraîcheur est suivie par marché, pas par indice.

#### Scenario: Deux indices d'un même marché
- **WHEN** un client ouvre `nasdaq100` alors que le marché `us` est périmé, puis ouvre `sp100` une fois le rafraîchissement terminé
- **THEN** le rafraîchissement a récupéré toutes les valeurs US, chacune une seule fois, et `sp100` est servi sans nouvel appel à Yahoo

### Requirement: Métadonnées de fraîcheur
La réponse de `GET /api/markets/{market}/indices/{index}/stocks` SHALL contenir :
- `market` : l'identifiant du marché ;
- `index` : l'identifiant de l'indice ;
- `lastRefreshedAt` : l'horodatage ISO 8601 UTC de la fin du dernier rafraîchissement terminé, ou `null` si aucun n'a jamais eu lieu ;
- `refreshing` : `true` si un rafraîchissement du marché est en cours.

#### Scenario: Cache rempli, aucun rafraîchissement en cours
- **WHEN** le marché a été rafraîchi il y a 3 heures
- **THEN** `lastRefreshedAt` vaut l'horodatage de ce rafraîchissement et `refreshing` vaut `false`

### Requirement: Rafraîchissement au plus une fois par 24 heures
Le système SHALL considérer les données d'un marché comme périmées quand son dernier rafraîchissement terminé remonte à plus de 24 heures, ou quand il n'y en a jamais eu. Un marché non périmé n'est pas rafraîchi automatiquement.

#### Scenario: Données fraîches
- **WHEN** un client demande un marché rafraîchi il y a 2 heures
- **THEN** aucun appel à Yahoo n'est déclenché et les données en cache sont servies

#### Scenario: Données périmées
- **WHEN** un client demande un marché rafraîchi il y a 26 heures
- **THEN** un rafraîchissement du marché démarre en arrière-plan

### Requirement: Service sans attente pendant un rafraîchissement
Le système SHALL répondre immédiatement avec le contenu du cache, même périmé, sans attendre la fin du rafraîchissement. Au premier démarrage, le cache est vide : la réponse liste alors les valeurs de l'indice avec leurs seuls champs d'identité connus et `refreshing` = `true`.

#### Scenario: Données périmées servies
- **WHEN** un client demande un marché périmé dont le cache est rempli
- **THEN** la réponse contient les fiches en cache et `refreshing` = `true`

#### Scenario: Démarrage à froid
- **WHEN** un client demande un indice dont le marché n'a jamais été rafraîchi
- **THEN** la réponse contient une fiche par valeur de l'indice, avec les champs de données à `null`, `lastRefreshedAt` = `null` et `refreshing` = `true`

### Requirement: Visibilité progressive pendant un rafraîchissement
Le système SHALL rendre chaque valeur visible dans l'API dès que sa récupération est terminée, sans attendre la fin du rafraîchissement du marché. Un client peut ainsi interroger l'endpoint à intervalles réguliers tant que `refreshing` vaut `true`, et afficher les lignes au fur et à mesure.

#### Scenario: Démarrage à froid en cours
- **WHEN** un client interroge `nasdaq100` pendant le premier rafraîchissement du marché `us`, alors que 40 de ses valeurs ont déjà été récupérées
- **THEN** ces 40 fiches ont `dataStatus` = `ok`, les autres ont `dataStatus` = `unavailable`, et `refreshing` vaut `true`

### Requirement: Un seul rafraîchissement par marché
Le système SHALL exécuter au plus un rafraîchissement à la fois pour un même marché. Les requêtes reçues pendant un rafraîchissement n'en déclenchent pas un nouveau.

#### Scenario: Requêtes simultanées
- **WHEN** dix requêtes arrivent sur un marché périmé pendant que son rafraîchissement est en cours
- **THEN** un seul rafraîchissement de ce marché est en cours

### Requirement: Tolérance aux échecs par valeur
Le système SHALL isoler les échecs de récupération valeur par valeur. Une valeur en échec :
- conserve sa dernière fiche en cache si elle en a une ;
- sinon, elle est servie avec ses seuls champs d'identité.

Les autres valeurs du marché sont rafraîchies normalement.

#### Scenario: Ticker en erreur
- **WHEN** la récupération d'une valeur échoue pendant le rafraîchissement d'un marché de 100 valeurs
- **THEN** les 99 autres fiches sont mises à jour et la valeur en échec garde sa fiche précédente

### Requirement: Statut et date des données par valeur
Chaque fiche SHALL contenir :
- `dataStatus` : `ok`, `stale` ou `unavailable` ;
- `asOf` : l'horodatage ISO 8601 UTC de la dernière récupération réussie de la valeur, ou `null`.

Le statut `stale` signale une fiche conservée après un échec. Le statut `unavailable` signale une valeur jamais récupérée avec succès.

#### Scenario: Fiche conservée après échec
- **WHEN** une valeur a échoué au dernier rafraîchissement mais avait réussi la veille
- **THEN** sa fiche a `dataStatus` = `stale` et `asOf` vaut l'horodatage de la veille

### Requirement: Gestion du rate-limit
Le système SHALL limiter le nombre de requêtes simultanées vers Yahoo. Il SHALL retenter une valeur, avec un délai croissant, quand Yahoo répond par une limitation de débit ou une erreur transitoire. Une valeur toujours en échec après les tentatives prévues est traitée comme un échec par valeur.

#### Scenario: Limitation temporaire
- **WHEN** Yahoo répond par une erreur de limitation de débit pour une valeur, puis répond normalement à la tentative suivante
- **THEN** la fiche de la valeur est mise à jour avec `dataStatus` = `ok`

### Requirement: Persistance du cache
Le système SHALL conserver le cache entre deux redémarrages du serveur.

#### Scenario: Redémarrage
- **WHEN** le serveur redémarre une heure après un rafraîchissement réussi
- **THEN** la première requête sur ce marché sert les données en cache sans appeler Yahoo

### Requirement: Rafraîchissement forcé en ligne de commande
Le système SHALL fournir une commande en ligne qui rafraîchit immédiatement un marché donné, ou tous les marchés, ou la couche légère de l'univers (spec `universe-quotes`), quelle que soit la fraîcheur du cache. La commande attend la fin du rafraîchissement, puis affiche :
- le nombre de valeurs réussies ;
- le nombre de valeurs en échec.

#### Scenario: Préchauffage d'un marché
- **WHEN** l'utilisateur lance la commande de rafraîchissement pour le marché `asia`
- **THEN** les 225 valeurs du Nikkei sont récupérées, le cache est mis à jour et la commande affiche le décompte des succès et des échecs

#### Scenario: Rafraîchissement de l'univers
- **WHEN** l'utilisateur lance `python -m app.cli refresh universe`
- **THEN** la couche légère des 542 valeurs est récupérée par appels groupés, et la commande affiche le décompte des succès et des échecs

### Requirement: Progression et clôture sur tout l'indice
La réponse de `GET /api/markets/{market}/indices/{index}/stocks` SHALL aussi contenir, calculés sur tout l'indice quelle que soit la page demandée :
- `okCount` : le nombre de valeurs dont `dataStatus` vaut `ok` ;
- `lastCloseDate` : la plus récente `lastCloseDate` des valeurs, ou `null` si aucune n'est connue.

#### Scenario: Progression sur tout l'indice
- **WHEN** un client demande les 20 premières valeurs du Nasdaq 100, alors que 40 de ses 101 valeurs ont été récupérées
- **THEN** `okCount` vaut 40 et `total` vaut 101

#### Scenario: Date de clôture sur tout l'indice
- **WHEN** les valeurs de la page demandée ont clôturé le 25/11/2026, et une valeur d'une autre page le 26/11/2026
- **THEN** `lastCloseDate` vaut `2026-11-26`
