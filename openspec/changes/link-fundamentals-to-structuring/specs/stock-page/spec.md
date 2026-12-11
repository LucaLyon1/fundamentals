## ADDED Requirements

### Requirement: Ajout au produit
L'en-tête de la page d'une valeur SHALL porter un bouton « Ajouter au produit », qui ajoute la valeur à la fin des sous-jacents du produit en cours (`product-builder`) et confirme l'ajout avec un lien « Ouvrir le produit ». Si la valeur y est déjà, le bouton indique « Dans le produit » ; si le produit compte dix sous-jacents, il est inactif.

#### Scenario: Ajout d'une valeur
- **WHEN** le produit en cours porte sur ASML.AS et SAP.DE, et l'utilisateur clique sur « Ajouter au produit » depuis la page de MC.PA
- **THEN** le produit porte sur ASML.AS, SAP.DE et MC.PA, et la page affiche « Ajoutée au produit · Ouvrir le produit »

#### Scenario: Valeur déjà dans le produit
- **WHEN** la page de SAP.DE est ouverte alors que SAP.DE est un sous-jacent du produit
- **THEN** le bouton indique « Dans le produit » et n'ajoute rien
