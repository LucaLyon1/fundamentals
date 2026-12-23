# Spec Delta

## MODIFIED Requirements

### Requirement: Onglet Structuration
L'onglet global « Structuration » SHALL porter, sous son en-tête d'écran (`app-shell`), une navigation par sous-onglets. C'est la seule navigation horizontale de l'écran. Le sous-onglet « Produit » a l'URL `/structuration` ; un sous-onglet suivant a l'URL `/structuration/<sous-onglet>`. Changer de sous-onglet ajoute une entrée à l'historique, sans recharger la page.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur clique sur Structuration dans la barre latérale
- **THEN** l'URL devient `/structuration`, le sous-onglet « Produit » est le sous-onglet courant, et le formulaire du produit est affiché

#### Scenario: Une seule navigation horizontale
- **WHEN** le sous-onglet Diagnostic est affiché
- **THEN** l'écran montre la barre latérale et, sous l'en-tête « Structuration », une seule rangée de navigation : Produit, Optimisation, Diagnostic, Monte Carlo, Backtest, Comparaison

#### Scenario: Sous-onglet inconnu
- **WHEN** l'utilisateur ouvre `/structuration/inconnu`
- **THEN** le sous-onglet « Produit » s'affiche
