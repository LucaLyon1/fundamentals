# deep-data-trickle Specification

## Purpose

Garde à jour, en arrière-plan et à un rythme borné, les fiches complètes de toutes les valeurs de l'univers : données de marché, valorisation, consensus et données approfondies. Le Screener peut ainsi filtrer sur ces données pour toutes les valeurs, sans rafale d'appels à Yahoo.

## Requirements

### Requirement: Rafraîchissement au compte-gouttes
Le serveur SHALL rafraîchir en arrière-plan les fiches des valeurs de l'univers, une valeur à la fois. Il marque une pause de `FUNDAMENTALS_TRICKLE_INTERVAL` secondes entre deux valeurs : 3 par défaut, et jamais moins de 3. Le processus démarre avec le serveur et s'arrête avec lui.

#### Scenario: Rythme par défaut
- **WHEN** le serveur tourne sans réglage particulier et que des fiches sont à rafraîchir
- **THEN** deux récupérations successives du compte-gouttes sont séparées d'au moins 3 secondes

#### Scenario: Pause trop courte
- **WHEN** `FUNDAMENTALS_TRICKLE_INTERVAL` vaut 1
- **THEN** la pause appliquée est de 3 secondes

### Requirement: Fiches produites
Chaque récupération du compte-gouttes SHALL produire et enregistrer la fiche de la valeur et ses données approfondies, exactement comme le rafraîchissement de son marché (specs `stock-snapshot`, `stock-details`, `market-data-refresh`). En cas d'échec, elle suit la même règle de tolérance : la fiche précédente passe à `stale`, ou la valeur reste `unavailable`.

#### Scenario: Fiche visible dans le Dashboard
- **WHEN** le compte-gouttes a récupéré `SAP.DE` sans que le marché Europe ait été ouvert
- **THEN** la fiche de `SAP.DE` servie par l'endpoint de l'Euro Stoxx 50 a le statut `ok` et ses données à jour

### Requirement: Ordre de passage
Le compte-gouttes SHALL traiter d'abord les valeurs qui n'ont jamais eu de fiche, puis les fiches les plus anciennes. Une fiche de moins de 24 heures n'est pas reprise. Quand toutes les fiches ont moins de 24 heures, le processus attend sans appeler Yahoo, puis reprend avec la fiche qui atteint la première ses 24 heures.

#### Scenario: Valeur jamais récupérée
- **WHEN** `7203.T` n'a jamais eu de fiche et que les autres fiches datent de 30 heures
- **THEN** le compte-gouttes récupère `7203.T` en premier

#### Scenario: Univers frais
- **WHEN** toutes les fiches ont moins de 24 heures
- **THEN** le compte-gouttes n'envoie aucune requête à Yahoo

### Requirement: Priorité au marché ouvert
Tant qu'un rafraîchissement de marché est en cours, le compte-gouttes SHALL suspendre ses récupérations. Il reprend à la fin de ce rafraîchissement, sans reprendre les fiches que celui-ci vient d'écrire.

#### Scenario: Ouverture d'un marché
- **WHEN** l'utilisateur ouvre le Nikkei 225, dont le marché est périmé, pendant que le compte-gouttes tourne
- **THEN** le compte-gouttes n'envoie aucune requête tant que le rafraîchissement du marché Asie n'est pas terminé

### Requirement: Pause après limitation de débit
Quand une récupération échoue encore pour limitation de débit après ses nouvelles tentatives, le compte-gouttes SHALL suspendre ses récupérations pendant 10 minutes. Un échec d'une autre nature ne provoque pas de pause : le processus passe à la valeur suivante.

#### Scenario: Yahoo limite le débit
- **WHEN** Yahoo répond par une limitation de débit à toutes les tentatives d'une valeur
- **THEN** le compte-gouttes n'envoie plus de requête pendant 10 minutes, puis reprend

### Requirement: Couverture des données approfondies
La réponse de `GET /api/universe` SHALL contenir `deep` : `{ fresh, total, running }`, où :
- `fresh` est le nombre de valeurs de l'univers dont la fiche a moins de 24 heures ;
- `total` est le nombre de valeurs de l'univers ;
- `running` indique si le compte-gouttes est actif, c'est-à-dire ni désactivé, ni en pause après une limitation.

#### Scenario: Premier passage en cours
- **WHEN** le compte-gouttes a récupéré 120 des 542 valeurs depuis un cache vide
- **THEN** `deep` vaut `{ "fresh": 120, "total": 542, "running": true }`

### Requirement: Désactivation du compte-gouttes
Le compte-gouttes SHALL ne pas démarrer quand `FUNDAMENTALS_TRICKLE` vaut `off`.

#### Scenario: Serveur de test
- **WHEN** le serveur démarre avec `FUNDAMENTALS_TRICKLE=off`
- **THEN** aucune requête de compte-gouttes n'est envoyée, et `deep.running` vaut `false`
