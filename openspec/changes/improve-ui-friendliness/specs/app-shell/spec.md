## ADDED Requirements

### Requirement: Action principale
Un écran SHALL avoir au plus une action principale, dans un rendu que n'a aucun autre bouton ni aucun choix sélectionné. Les actions principales sont : « Rapport » (sous-onglet Produit), « Lancer la simulation » ou « Relancer la simulation » (sous-onglet Monte Carlo), « Structurer » (barre de sélection du Dashboard et du Screener) et « Ajouter au produit » (page d'une valeur). Inactive, une action principale garde sa forme et passe en rendu atténué.

#### Scenario: Monte Carlo
- **WHEN** le sous-onglet Monte Carlo est affiché, 20 000 trajectoires choisies
- **THEN** « Lancer la simulation » est la seule action principale, et le choix « 20 000 trajectoires » garde le rendu d'un choix sélectionné, différent de celui de l'action

#### Scenario: Une seule par écran
- **WHEN** le sous-onglet Produit est affiché avec un produit calculable
- **THEN** « Rapport » est la seule action principale de l'écran, et « Garder comme variante » a le rendu d'un bouton secondaire

#### Scenario: Action inactive
- **WHEN** le sous-onglet Produit est affiché sans sous-jacent
- **THEN** « Rapport » garde la forme d'une action principale, en rendu atténué et inactif
