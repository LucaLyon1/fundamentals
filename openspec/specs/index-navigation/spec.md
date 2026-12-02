# index-navigation Specification

## Purpose

Permet à l'utilisateur de choisir le marché puis l'indice qu'il veut consulter, et lui indique à tout moment de quand datent les données affichées et où en est leur chargement.

## Requirements

### Requirement: Choix du marché puis de l'indice
La barre supérieure SHALL proposer un sélecteur de marché puis un sélecteur d'indice (`GET /api/markets`) ; changer d'indice remplace le tableau. Sur les onglets globaux (`Screener`, `Macro`, `News`, `Terminal`), ces sélecteurs sont masqués tout en conservant le choix courant pour le retour aux onglets d'indice.

#### Scenario: Ouverture de l'écran
- **WHEN** l'utilisateur ouvre l'application
- **THEN** le marché « États-Unis » et l'indice « S&P 100 » sont sélectionnés, et le tableau affiche les valeurs du S&P 100

#### Scenario: Changement de marché
- **WHEN** l'utilisateur choisit le marché « Europe »
- **THEN** le sélecteur d'indice propose « Euro Stoxx 50 » et « FTSE 100 », le premier est sélectionné, et le tableau affiche les valeurs de l'Euro Stoxx 50

#### Scenario: Changement d'indice
- **WHEN** l'utilisateur passe de « S&P 100 » à « Nasdaq 100 »
- **THEN** le tableau n'affiche plus que les valeurs du Nasdaq 100

#### Scenario: Onglet Screener
- **WHEN** l'utilisateur a choisi le FTSE 100, passe au Screener, puis revient au Dashboard
- **THEN** les sélecteurs sont masqués sur le Screener, et le Dashboard affiche de nouveau le FTSE 100

#### Scenario: Onglet Macro
- **WHEN** l'utilisateur a choisi le Nikkei 225, passe à Macro, puis revient à Secteurs
- **THEN** les sélecteurs sont masqués sur Macro, et Secteurs affiche de nouveau le Nikkei 225

#### Scenario: Onglet News
- **WHEN** l'utilisateur a choisi le Nikkei 225, passe à News, puis revient à Secteurs
- **THEN** les sélecteurs sont masqués sur News, et Secteurs affiche de nouveau le Nikkei 225

#### Scenario: Onglet Terminal
- **WHEN** l'utilisateur a choisi l'Euro Stoxx 50, passe à Terminal, puis revient à Secteurs
- **THEN** les sélecteurs sont masqués sur Terminal, et Secteurs affiche de nouveau l'Euro Stoxx 50

### Requirement: Seul l'indice affiché est demandé
Le frontend SHALL n'interroger que l'indice actuellement sélectionné. Il ne demande jamais les valeurs des autres indices, ni celles des autres marchés, par anticipation.

#### Scenario: Pas de préchargement
- **WHEN** l'utilisateur consulte le S&P 100
- **THEN** aucune requête n'est envoyée pour les indices `nasdaq100`, `eurostoxx50`, `ftse100` ou `nikkei225`

#### Scenario: Réponse d'un indice abandonné
- **WHEN** l'utilisateur change d'indice alors que la réponse de l'indice précédent n'est pas encore arrivée
- **THEN** cette réponse, lorsqu'elle arrive, n'est pas affichée

### Requirement: Fraîcheur des données
La barre supérieure SHALL afficher la date de la dernière clôture (`lastCloseDate` de la réponse, calculée sur tout l'indice) et l'heure du dernier rafraîchissement (`lastRefreshedAt`), en heure locale du navigateur et au format français. Sur l'onglet Screener, elle affiche à la place l'heure du dernier rafraîchissement de l'univers, et un indicateur de chargement tant que celui-ci est en cours.

#### Scenario: Données en cache
- **WHEN** l'indice affiché a été rafraîchi le 27/11/2026 à 12:00 heure de Paris, et sa dernière clôture date du 26/11/2026
- **THEN** la barre affiche « Clôture du 26 nov 26 » et « Mis à jour le 27 nov 26 12:00 »

#### Scenario: Jamais rafraîchi
- **WHEN** `lastRefreshedAt` est `null`
- **THEN** la barre n'affiche pas d'heure de rafraîchissement, mais indique qu'un premier chargement est en cours

#### Scenario: Fraîcheur de l'univers
- **WHEN** l'onglet Screener est affiché et que l'univers a été rafraîchi le 30/11/2026 à 10:15
- **THEN** la barre affiche « Univers mis à jour le 30 nov 26 10:15 »

### Requirement: Progression du chargement
Tant que `refreshing` vaut `true`, la barre supérieure SHALL indiquer qu'un chargement est en cours, et la progression sous la forme « N / total ». N est `okCount` et total est `total`, tous deux calculés par l'API sur tout l'indice, et non sur les seules lignes chargées.

#### Scenario: Premier chargement à mi-parcours
- **WHEN** 40 des 101 valeurs du Nasdaq 100 ont été récupérées pendant le premier chargement, et 20 lignes sont affichées
- **THEN** la barre affiche un indicateur de chargement avec « 40 / 101 »

#### Scenario: Chargement terminé
- **WHEN** `refreshing` passe à `false`
- **THEN** l'indicateur de chargement disparaît

### Requirement: API injoignable
Si l'API ne répond pas ou renvoie une erreur, le frontend SHALL afficher un message d'erreur en français, avec un bouton pour réessayer. Il ne vide pas le tableau déjà affiché.

#### Scenario: Backend arrêté
- **WHEN** le backend n'est pas lancé au moment où l'utilisateur ouvre l'application
- **THEN** un message indique que les données sont indisponibles et propose de réessayer

### Requirement: Fraîcheur des données macro
Sur l'onglet Macro, la barre supérieure SHALL afficher l'heure du dernier rafraîchissement des données macro (`lastRefreshedAt` de `GET /api/macro`), en heure locale du navigateur et au format français, et un indicateur de chargement tant que ce rafraîchissement est en cours.

#### Scenario: Fraîcheur des données macro
- **WHEN** l'onglet Macro est affiché et que les données macro ont été rafraîchies le 01/12/2026 à 08:30
- **THEN** la barre affiche « Macro mise à jour le 01 dec 26 08:30 »

#### Scenario: Rafraîchissement macro en cours
- **WHEN** l'onglet Macro est affiché et qu'un rafraîchissement macro est en cours
- **THEN** la barre affiche un indicateur de chargement « Chargement des données macro… »

### Requirement: News freshness in TopBar
On the `News` tab (`/news`), the top bar SHALL display the last successful market news refresh timestamp (`lastRefreshedAt` from `GET /api/news`) in English and a loading indicator while `refreshing` is `true`.

#### Scenario: News freshness displayed
- **WHEN** the `News` tab is active and `lastRefreshedAt` is `2026-12-02T10:15:00Z`
- **THEN** the top bar displays `"News updated 02 dec 26 10:15"` (in browser local time)

#### Scenario: News refresh in progress
- **WHEN** the `News` tab is active and `refreshing` is `true`
- **THEN** the top bar displays a loading indicator `"Refreshing market news…"`

### Requirement: État du Terminal dans la barre supérieure
Sur l'onglet Terminal (`/terminal`), la barre supérieure SHALL afficher l'état de disponibilité des moteurs IA (Laya ou Jev + Claude, ou indication d'une clé manquante ou d'un serveur Laya injoignable) ainsi que le nom de la vue sauvegardée active le cas échéant.

#### Scenario: Terminal prêt sans vue sauvegardée
- **WHEN** l'onglet Terminal est actif avec les deux moteurs configurés sur un canvas vierge
- **THEN** la barre supérieure affiche l'état prêt (Laya · Claude, ou Jev · Claude selon le moteur System One) sans sélecteurs marché/indice
