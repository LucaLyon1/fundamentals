# Spec Delta

## MODIFIED Requirements

### Requirement: Résultats de la simulation
Le résultat SHALL afficher le nombre de trajectoires et la durée du calcul, la mesure au pair du mécanisme (coupon, participation ou prix juste), la durée de vie espérée, la probabilité de rappel anticipé, la probabilité de perte en capital, la perte moyenne en cas de perte et les quantiles P10, P50, P90 du total remboursé, à la mesure de référence. La probabilité de rappel anticipé SHALL être omise pour un mécanisme sans barrière de rappel.

#### Scenario: Simulation de 20 000 trajectoires
- **WHEN** la simulation de 20 000 trajectoires se termine
- **THEN** le résultat affiche « 20 000 trajectoires », la durée du calcul et les indicateurs du produit

#### Scenario: Monte Carlo d'un capital protégé
- **WHEN** la simulation d'une note à capital protégé se termine
- **THEN** le résultat affiche la participation au pair, sans probabilité de rappel anticipé

### Requirement: Convergence du coupon au pair
Le résultat SHALL tracer la mesure au pair du mécanisme (coupon, participation ou prix juste) cumulée après chaque bloc de 5 000 trajectoires, pour juger de la stabilité de l'estimation.

#### Scenario: Quatre blocs
- **WHEN** la simulation porte sur 20 000 trajectoires
- **THEN** le graphique de convergence a quatre points, le dernier égal au coupon au pair affiché

#### Scenario: Convergence d'un prix juste
- **WHEN** la simulation d'un bonus porte sur 20 000 trajectoires
- **THEN** le graphique de convergence trace le prix juste en quatre points, le dernier égal au prix juste affiché
