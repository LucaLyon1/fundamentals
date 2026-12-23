# Spec Delta

## ADDED Requirements

### Requirement: Backtest du rapport
Le rapport SHALL contenir, avant l'avertissement, la partie « Backtest historique » : le backtest roulé sur l'horizon choisi dans le sous-onglet Backtest (10 ans par défaut), avec les chiffres de l'écran, la courbe de valeur avec ses crises et ses fins de roll, la table des crises traversées et les avertissements du backtest, sans le commentaire IA. Un backtest refusé SHALL laisser la partie avec sa raison.

#### Scenario: Backtest sur 20 ans
- **WHEN** le structureur a choisi 20 ans dans le sous-onglet Backtest et génère le rapport
- **THEN** la partie Backtest historique porte sur 20 ans, avec les mêmes chiffres que l'écran

#### Scenario: Historique trop court
- **WHEN** aucun roll n'arrive à son terme sur l'historique commun
- **THEN** la partie dit « Backtest impossible » avec la raison, et le reste du rapport est inchangé

## MODIFIED Requirements

### Requirement: Sections du rapport
Le PDF SHALL suivre la structure du rapport de référence du structureur, en cinq parties : page de garde ; paramètres et diagnostic ; détails par actif, corrélation et simulation ; backtest historique ; avertissement. Les chiffres propres à l'application (coupon au pair, tableau du risque worst-of, résultats simulés, échéancier, profil de remboursement, distribution du Monte Carlo) complètent la partie où ils se rattachent.

#### Scenario: Ordre d'un Phoenix worst-of
- **WHEN** le rapport d'un Phoenix worst-of de trois valeurs est généré après un Monte Carlo
- **THEN** le PDF donne, dans l'ordre : page de garde ; paramètres, profil de risque, indicateurs clés, risque worst-of ; détails par actif, corrélation, simulation Monte Carlo, résultats simulés, échéancier, profil de remboursement, distribution ; backtest historique ; avertissement

#### Scenario: Panier équipondéré sans Monte Carlo
- **WHEN** le rapport d'une Athena équipondérée est généré sans simulation de Monte Carlo
- **THEN** le PDF ne contient ni le bloc Risque worst-of ni la distribution du Monte Carlo ; le bloc Simulation reprend la simulation de référence

### Requirement: Endpoint du rapport
`POST /api/products/report` SHALL recevoir le corps de `POST /api/products/price` et, en option, le nombre de trajectoires de la dernière simulation de Monte Carlo et l'horizon du backtest (5, 10 ou 20 ans, ou max ; 10 ans par défaut), et rendre le PDF (`application/pdf`) avec son nom de fichier. Erreurs : 422 pour un produit invalide, 503 si le rendu est indisponible.

#### Scenario: Produit invalide
- **WHEN** la requête porte une maturité de 120 mois
- **THEN** la réponse est une erreur 422, sans PDF

#### Scenario: Horizon refusé
- **WHEN** la requête porte un horizon de backtest de 7 ans
- **THEN** la réponse est une erreur 422 sur le champ horizon
