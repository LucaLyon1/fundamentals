# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: État du Terminal dans la barre supérieure
Sur l'onglet Terminal (`/terminal`), la barre supérieure SHALL afficher l'état de disponibilité des moteurs IA (Laya ou Jev + Claude, ou indication d'une clé manquante ou d'un serveur Laya injoignable) ainsi que le nom de la vue sauvegardée active le cas échéant.

#### Scenario: Terminal prêt sans vue sauvegardée
- **WHEN** l'onglet Terminal est actif avec les deux moteurs configurés sur un canvas vierge
- **THEN** la barre supérieure affiche l'état prêt (Laya · Claude, ou Jev · Claude selon le moteur System One) sans sélecteurs marché/indice
