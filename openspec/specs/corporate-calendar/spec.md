# corporate-calendar Specification

## Purpose

Rassemble les publications de résultats et les détachements de dividende à venir des valeurs d'un indice. L'utilisateur voit d'un coup d'œil ce qui arrive dans les prochains jours.

## Requirements

### Requirement: Endpoint du calendrier
L'API SHALL exposer `GET /api/markets/{market}/indices/{index}/calendar`, qui renvoie `{ market, index, refreshing, from, to, events: [...] }`. `from` est la date du jour, et `to` la dernière date de l'horizon, au format ISO. L'endpoint accepte les paramètres de filtre de la liste des valeurs (`q`, `sector`, `consensus`, `positiveUpside`), avec les mêmes règles et les mêmes erreurs 422. Un marché inconnu, ou un indice qui n'appartient pas au marché, donne une erreur 404.

#### Scenario: Indice inconnu
- **WHEN** un client appelle l'endpoint avec l'indice `ftse100` sous le marché `us`
- **THEN** l'API répond 404

#### Scenario: Filtre de secteur
- **WHEN** un client appelle l'endpoint avec `sector=Energy`
- **THEN** chaque événement de la réponse concerne une valeur du secteur Energy

### Requirement: Horizon du calendrier
L'endpoint SHALL accepter un paramètre `days` parmi 7, 30 et 90, qui vaut 30 par défaut. Il ne renvoie que les événements dont la date est comprise entre la date du jour et la date du jour + `days` − 1, bornes incluses. Une autre valeur de `days` donne une erreur 422.

#### Scenario: Horizon de 7 jours
- **WHEN** nous sommes le 30/11/2026 et qu'un client appelle l'endpoint avec `days=7`
- **THEN** `from` vaut `2026-11-30`, `to` vaut `2026-12-06`, et aucun événement n'est postérieur au 06/12/2026

#### Scenario: Horizon invalide
- **WHEN** un client appelle l'endpoint avec `days=10`
- **THEN** l'API répond 422

### Requirement: Événements d'une valeur
Chaque valeur retenue SHALL produire au plus deux événements :
- un événement `earnings`, à la date `nextEarningsDate` ;
- un événement `exDividend`, à la date `exDividendDate`.

Un événement n'est produit que si sa date est connue et comprise dans l'horizon : une date ex-dividende passée n'en produit pas. Chaque événement contient `date`, `type` et la fiche complète de la valeur.

#### Scenario: Résultats dans l'horizon
- **WHEN** une valeur a `nextEarningsDate` = `2026-12-03`, nous sommes le 30/11/2026 et `days` = 7
- **THEN** la réponse contient un événement `earnings` daté du `2026-12-03` pour cette valeur

#### Scenario: Ex-dividende passé
- **WHEN** une valeur a `exDividendDate` = `2026-11-14` et que nous sommes le 30/11/2026
- **THEN** la réponse ne contient aucun événement `exDividend` pour cette valeur

#### Scenario: Deux événements le même jour
- **WHEN** une valeur publie ses résultats et détache son dividende le même jour, dans l'horizon
- **THEN** la réponse contient deux événements pour cette valeur, l'un `earnings` et l'autre `exDividend`

### Requirement: Ordre des événements
Les événements SHALL être triés par date croissante. Pour une même date, ils sont triés par capitalisation décroissante, les capitalisations inconnues en dernier. Pour une même valeur, l'événement `earnings` précède l'événement `exDividend`.

#### Scenario: Même jour
- **WHEN** deux valeurs publient le même jour, avec des capitalisations de 50 Md et 300 Md
- **THEN** l'événement de la valeur à 300 Md précède celui de la valeur à 50 Md

### Requirement: Onglet Calendrier corporate
L'onglet Calendrier corporate SHALL afficher les événements de l'horizon, regroupés par date. Chaque groupe commence par un en-tête de jour, suivi d'une ligne par événement, dans l'ordre de la réponse. Au-dessus de la liste, un sélecteur d'horizon propose « 7 j », « 30 j » et « 90 j », et un décompte indique « N événements ».

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre l'onglet Calendrier corporate du S&P 100
- **THEN** le sélecteur est sur « 30 j », et les événements des 30 prochains jours s'affichent, regroupés par jour

#### Scenario: Changement d'horizon
- **WHEN** l'utilisateur choisit « 7 j »
- **THEN** seuls les événements des 7 prochains jours restent affichés, et le décompte se met à jour

### Requirement: En-tête de jour
L'en-tête d'un jour SHALL afficher « Aujourd'hui » ou « Demain » pour ces deux dates, sinon le jour de la semaine. Suivent la date au format « 3 décembre 2026 » et, en micro, l'écart « dans N jours » à partir de deux jours.

#### Scenario: Aujourd'hui
- **WHEN** nous sommes le 30/11/2026 et qu'un groupe porte sur le 30/11/2026
- **THEN** son en-tête affiche « Aujourd'hui · 30 novembre 2026 »

#### Scenario: Jour plus lointain
- **WHEN** nous sommes le 30/11/2026 et qu'un groupe porte sur le 03/12/2026
- **THEN** son en-tête affiche « Jeudi · 3 décembre 2026 » et « dans 3 jours » en micro

### Requirement: Ligne d'un événement
La ligne d'un événement SHALL afficher : Société (nom et ticker en micro), Secteur, Événement (« Résultats » ou « Ex-div »), Cap., Consensus, Potentiel et DIV%. Les cellules suivent les formats, les unités d'en-tête, les couleurs et les règles d'absence du Dashboard (spec `screener-table`). Le consensus s'affiche en pastille suivie du score, sans barre de répartition.

#### Scenario: Publication de résultats
- **WHEN** Apple publie ses résultats dans l'horizon, avec un consensus Buy à 2,0 et un potentiel de +8,4 %
- **THEN** sa ligne affiche « Apple Inc. », « AAPL », « Résultats », la pastille BUY suivie de « 2,0 », et « +8,4 % » dans la couleur du cran « favorable »

### Requirement: Lien vers la page de la valeur depuis le calendrier
Dans la colonne Société du calendrier, le nom et le ticker SHALL former un lien vers `/valeur/{ticker}`, avec le même comportement que dans le Dashboard. Le lien de retour de la page de la valeur ramène au calendrier, dans l'horizon et avec les filtres quittés.

#### Scenario: Aller-retour
- **WHEN** l'utilisateur, sur l'horizon « 7 j », ouvre la page de `AAPL` depuis le calendrier, puis clique sur le lien de retour
- **THEN** le calendrier réapparaît sur l'horizon « 7 j »

### Requirement: Conservation de l'horizon
L'horizon choisi SHALL être conservé au changement d'onglet, de marché ou d'indice, et au retour depuis la page d'une valeur.

#### Scenario: Changement d'indice
- **WHEN** l'horizon « 90 j » est choisi et que l'utilisateur passe du S&P 100 au Nasdaq 100
- **THEN** le calendrier du Nasdaq 100 s'affiche sur l'horizon « 90 j »

### Requirement: Calendrier vide
Quand la réponse ne contient aucun événement, l'onglet SHALL afficher « Aucun événement ne correspond à ces filtres » et le bouton « Effacer les filtres » si un filtre est actif, ou « Aucun événement dans les N prochains jours » sinon.

#### Scenario: Aucun événement sans filtre
- **WHEN** aucune valeur de l'indice n'a d'événement dans les 7 prochains jours, sans filtre actif
- **THEN** l'onglet affiche « Aucun événement dans les 7 prochains jours »

#### Scenario: Aucun événement avec filtre
- **WHEN** la recherche « zzzz » est active
- **THEN** l'onglet affiche « Aucun événement ne correspond à ces filtres » et le bouton « Effacer les filtres »

### Requirement: Mise à jour du calendrier pendant un chargement
Tant que `refreshing` vaut `true`, le frontend SHALL redemander le calendrier toutes les 2,5 s, avec l'horizon et les filtres en cours. L'interrogation s'arrête quand `refreshing` vaut `false`, ou quand l'utilisateur quitte l'onglet ou change d'indice.

#### Scenario: Premier chargement
- **WHEN** l'onglet Calendrier corporate est affiché pendant le premier chargement d'un indice
- **THEN** les événements apparaissent au fil des réponses, sans action de l'utilisateur

### Requirement: Source des dates
L'onglet SHALL indiquer, sous la liste, que les dates proviennent de Yahoo Finance et peuvent être estimées ou modifiées par les sociétés.

#### Scenario: Mention affichée
- **WHEN** l'onglet Calendrier corporate est affiché
- **THEN** une mention en micro indique « Source : Yahoo Finance. Dates susceptibles d'évoluer. »
