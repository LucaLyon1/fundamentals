# Spec Delta

## MODIFIED Requirements

### Requirement: Coupon si ajoutée
Chaque suggestion SHALL proposer le calcul de la mesure au pair du produit en cours (`product-mechanisms`) avec cette valeur en dernier sous-jacent : « Coupon si ajoutée », « Participation si ajoutée » ou « Prix si ajoutée ». Le résultat s'affiche avec son écart en points à la mesure au pair en cours. Il SHALL rester affiché tant que le produit en cours ne change pas. Un calcul impossible SHALL en donner la raison sur la ligne.

#### Scenario: Effet sur le coupon
- **WHEN** le coupon au pair en cours vaut 9,21 % et celui avec Thales en plus 11,02 %
- **THEN** la ligne de Thales affiche « 11,02 % (+1,81 pt) »

#### Scenario: Effet sur le prix d'un discount
- **WHEN** le produit en cours est un discount au prix juste de 92,00 % et que ce prix vaut 89,50 % avec Thales en plus
- **THEN** le bouton de la ligne de Thales s'appelle « Prix si ajoutée » et la ligne affiche « 89,50 % (−2,50 pt) »
