# Spec Delta

## MODIFIED Requirements

### Requirement: Indicateurs du produit
Après la durée de vie, la section Produit SHALL afficher la mesure de référence du mécanisme (coupon, participation ou prix juste), les probabilités de rappel anticipé, d'aller à l'échéance, de perte en capital et de franchissement de la protection, la perte moyenne en cas de perte, la part moyenne des coupons versés, et les quantiles P10, P50 et P90 du total remboursé. Un indicateur sans objet pour le mécanisme SHALL être omis : rappel et échéance sans barrière de rappel, part des coupons sans coupon, franchissement sans barrière de protection ni barrière du bonus. Le shark fin ajoute la probabilité que la barrière désactivante soit touchée.

#### Scenario: Probabilités complémentaires
- **WHEN** la probabilité de rappel anticipé vaut 72 %
- **THEN** la probabilité d'aller à l'échéance affichée vaut 28 %

#### Scenario: Indicateurs d'un shark fin
- **WHEN** le diagnostic d'un shark fin est affiché
- **THEN** la section Produit donne la participation de référence, la probabilité de perte en capital, la probabilité que la barrière désactivante soit touchée et les quantiles du total remboursé, sans rappel, coupons ni franchissement de la protection

#### Scenario: Barrière du bonus
- **WHEN** le diagnostic d'un bonus est affiché
- **THEN** la probabilité de franchissement donnée est celle que la barrière du bonus soit touchée

### Requirement: Échéancier des probabilités
La section Produit SHALL se terminer par l'échéancier : pour chaque observation, le mois, la barrière de rappel, la barrière de coupon (Phoenix), la probabilité de rappel à cette date et la probabilité de coupon ; à l'échéance, la probabilité d'y arriver. Il s'affiche en graphique à barres (rappel et coupon côte à côte, barre de l'échéance évidée), barrières et probabilités au survol, et le tableau reste ouvrable dessous. Un mécanisme observé à l'échéance seulement SHALL n'afficher que le tableau de son unique ligne, sans graphique.

#### Scenario: Somme des rappels
- **WHEN** l'échéancier d'un Phoenix trimestriel de 3 ans est affiché
- **THEN** les probabilités de rappel des 11 premières observations et celle d'arriver à l'échéance totalisent 100 %

#### Scenario: Survol d'une observation
- **WHEN** l'utilisateur survole la troisième observation du graphique d'un Phoenix
- **THEN** une infobulle donne « Observation 3 · mois 9 », les barrières de rappel et de coupon, et les deux probabilités

#### Scenario: Échéancier d'un discount
- **WHEN** le diagnostic d'un discount de 12 mois est affiché
- **THEN** l'échéancier est un tableau d'une ligne, l'échéance au mois 12 avec le cap, sans graphique

### Requirement: Simulation du diagnostic
Le diagnostic SHALL utiliser la simulation de référence du produit (5 000 trajectoires, graine 42), à la même mesure de référence que le sous-onglet Produit, et porter la mention de simulation indicative.

#### Scenario: Cohérence avec le sous-onglet Produit
- **WHEN** l'utilisateur passe du sous-onglet Produit au Diagnostic sans rien changer
- **THEN** le coupon de référence affiché est le même au centième près

#### Scenario: Prix juste identique
- **WHEN** le sous-onglet Produit affiche un prix juste de 92,00 % pour un discount, et que l'utilisateur ouvre le Diagnostic
- **THEN** le Diagnostic donne le même prix juste de 92,00 %
