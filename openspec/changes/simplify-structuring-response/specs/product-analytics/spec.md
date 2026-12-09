# Spec Delta

## ADDED Requirements

### Requirement: Cartes d'analyse sur demande
Tout tour de structuration qui simule un produit SHALL calculer aussi son backtest (si l'historique suffit), sa grille et ses sensibilités, pour les faits du Structureur et la carte « Le produit en clair ». La `BacktestCard`, la `PricingGridCard` et la `SensitivityCard` ne SHALL être affichées que si l'utilisateur les demande. Affichées ensemble, elles suivent la `ScenarioStressCard` dans cet ordre : backtest, grille, sensibilités.

#### Scenario: Tour sans demande de détail
- **WHEN** l'utilisateur demande un Phoenix worst-of sur trois valeurs à long historique, sans demander de détail
- **THEN** le canvas ne montre ni `BacktestCard`, ni `PricingGridCard`, ni `SensitivityCard`, et la carte « Le produit en clair » donne les fréquences du backtest

#### Scenario: Grille demandée
- **WHEN** un Phoenix est affiché et que l'utilisateur demande « montre la grille des coupons »
- **THEN** la `PricingGridCard` de ce produit est ajoutée au canvas, avec la cellule du produit mise en évidence

## REMOVED Requirements

### Requirement: Cartes d'analyse dans le canvas
**Reason**: Afficher d'office backtest, grille et sensibilités surcharge la réponse pour un utilisateur qui n'est pas structureur.
**Migration**: Voir « Cartes d'analyse sur demande » ici, et « Détails sur demande » dans `product-structurer`. Les cartes restent calculées à chaque tour ; elles s'affichent quand l'utilisateur les demande, ou par les boutons de détail de la carte « Le produit en clair ».
