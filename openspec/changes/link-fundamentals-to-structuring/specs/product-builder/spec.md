## ADDED Requirements

### Requirement: Sous-jacents reçus d'un autre onglet
Une sélection envoyée par « Structurer » (Dashboard ou Screener) SHALL remplacer les sous-jacents du produit en cours, dans l'ordre reçu, en gardant le mécanisme et les paramètres. Un ajout depuis la page d'une valeur SHALL ajouter la valeur à la fin, sans doublon, dans la limite de dix.

#### Scenario: Remplacement par une sélection
- **WHEN** le produit en cours est une Athena annuelle sur AAPL, et l'utilisateur structure NVDA et MSFT depuis le Dashboard
- **THEN** le produit est une Athena annuelle sur NVDA et MSFT, et il est recalculé

#### Scenario: Retour en arrière
- **WHEN** l'utilisateur a remplacé les sous-jacents par une sélection puis utilise le bouton retour du navigateur
- **THEN** l'onglet d'origine s'affiche, et le produit garde les nouveaux sous-jacents
