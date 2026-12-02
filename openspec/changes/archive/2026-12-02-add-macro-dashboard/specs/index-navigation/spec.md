# Spec Delta

## MODIFIED Requirements

### Requirement: Choix du marché puis de l'indice
La barre supérieure SHALL proposer un sélecteur de marché et un sélecteur d'indice, alimentés par `GET /api/markets`. Le sélecteur d'indice ne liste que les indices du marché choisi. Changer d'indice remplace le contenu du tableau par celui du nouvel indice. Sur les onglets Screener, qui couvre tous les marchés (spec `stock-screener`), et Macro (spec `macro-dashboard`), la barre n'affiche pas ces sélecteurs ; le marché et l'indice choisis sont conservés pour le retour aux onglets d'un indice.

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

## ADDED Requirements

### Requirement: Fraîcheur des données macro
Sur l'onglet Macro, la barre supérieure SHALL afficher l'heure du dernier rafraîchissement des données macro (`lastRefreshedAt` de `GET /api/macro`), en heure locale du navigateur et au format français, et un indicateur de chargement tant que ce rafraîchissement est en cours.

#### Scenario: Fraîcheur des données macro
- **WHEN** l'onglet Macro est affiché et que les données macro ont été rafraîchies le 01/12/2026 à 08:30
- **THEN** la barre affiche « Macro mise à jour le 01 dec 26 08:30 »

#### Scenario: Rafraîchissement macro en cours
- **WHEN** l'onglet Macro est affiché et qu'un rafraîchissement macro est en cours
- **THEN** la barre affiche un indicateur de chargement « Chargement des données macro… »
