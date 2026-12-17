# Spec Delta

## MODIFIED Requirements

### Requirement: Résultats comparés
Chaque colonne SHALL donner, sur la simulation de référence de son produit (`product-diagnosis`) : son mécanisme, sa mesure au pair, la valeur au coupon saisi s'il y en a un, la probabilité de rappel anticipé, la probabilité de perte en capital, la perte moyenne en cas de perte, la durée de vie espérée et la part des coupons versés, puis son échéancier en graphique. La ligne « Au pair » SHALL nommer la mesure de chaque colonne : « 9,21 % par an », « participation 62,00 % » ou « prix 96,40 % ». Un indicateur sans objet pour le mécanisme d'une colonne s'affiche « — ». Une colonne incalculable SHALL en donner la raison sans empêcher les autres.

#### Scenario: Coupons comparés
- **WHEN** le produit en cours a un coupon au pair de 9,21 % et la variante B de 8,40 %
- **THEN** la ligne « Au pair » affiche 9,21 % par an sous A et 8,40 % par an sous B

#### Scenario: Mécanismes différents
- **WHEN** le produit en cours est un Phoenix et la variante B un shark fin
- **THEN** la ligne « Au pair » affiche le coupon sous A et « participation » suivi de sa valeur sous B, et la probabilité de rappel anticipé de B s'affiche « — »

#### Scenario: Colonne incalculable
- **WHEN** les données d'un sous-jacent de la variante C manquent
- **THEN** la colonne C dit que la valeur est indisponible, et les colonnes A et B restent affichées
