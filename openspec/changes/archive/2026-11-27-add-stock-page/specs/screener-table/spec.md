# Spec Delta

## ADDED Requirements

### Requirement: Lien vers la page de la valeur
Dans la colonne Société, le nom et le ticker d'une valeur SHALL former un lien vers `/valeur/{ticker}` (spec `stock-page`). Un clic simple ouvre la page dans l'application, sans recharger. Un clic avec Ctrl, Cmd ou la molette l'ouvre dans un nouvel onglet. Le lien est atteignable au clavier.

#### Scenario: Clic sur le ticker
- **WHEN** l'utilisateur clique sur « AAPL » dans le tableau du S&P 100
- **THEN** la page d'Apple s'affiche et l'URL devient `/valeur/AAPL`

#### Scenario: Nouvel onglet
- **WHEN** l'utilisateur clique sur « Apple Inc. » en maintenant Ctrl
- **THEN** la page d'Apple s'ouvre dans un nouvel onglet, et le tableau reste affiché dans l'onglet courant
