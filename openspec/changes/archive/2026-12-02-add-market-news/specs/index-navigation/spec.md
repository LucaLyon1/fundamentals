# Spec Delta

## MODIFIED Requirements

### Requirement: Choix du marché puis de l'indice
La barre supérieure SHALL proposer un sélecteur de marché et un sélecteur d'indice, alimentés par `GET /api/markets`. Le sélecteur d'indice ne liste que les indices du marché choisi. Changer d'indice remplace le contenu du tableau par celui du nouvel indice. Sur les onglets Screener (`stock-screener`), Macro (`macro-dashboard`) et News (`market-news`), la barre n'affiche pas ces sélecteurs ; le marché et l'indice choisis sont conservés pour le retour aux onglets d'un indice.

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

## ADDED Requirements

### Requirement: News freshness in TopBar
On the `News` tab (`/news`), the top bar SHALL display the last successful market news refresh timestamp (`lastRefreshedAt` from `GET /api/news`) in English and a loading indicator while `refreshing` is `true`.

#### Scenario: News freshness displayed
- **WHEN** the `News` tab is active and `lastRefreshedAt` is `2026-12-02T10:15:00Z`
- **THEN** the top bar displays `"News updated 02 dec 26 10:15"` (in browser local time)

#### Scenario: News refresh in progress
- **WHEN** the `News` tab is active and `refreshing` is `true`
- **THEN** the top bar displays a loading indicator `"Refreshing market news…"`
