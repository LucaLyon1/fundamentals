# product-monte-carlo Specification

## Purpose

Permet au structureur de lancer lui-même une simulation de Monte Carlo du produit composé, avec plus de trajectoires que la simulation de référence, et d'en voir les distributions.

## Requirements

### Requirement: Sous-onglet Monte Carlo
L'onglet Structuration SHALL proposer, après « Diagnostic », le sous-onglet « Monte Carlo » à l'URL `/structuration/monte-carlo`. Il propose le nombre de trajectoires, 5 000, 20 000 (par défaut) ou 50 000, et un bouton « Lancer la simulation ». La simulation ne part qu'à la demande.

#### Scenario: Ouverture du sous-onglet
- **WHEN** l'utilisateur ouvre le sous-onglet Monte Carlo pour la première fois
- **THEN** 20 000 trajectoires sont proposées, aucun résultat n'est affiché, et aucune simulation n'est lancée

### Requirement: Simulation par blocs reproductible
La simulation SHALL tirer ses trajectoires par blocs de 5 000, le bloc `i` (à partir de 0) avec la graine `42 + i`. Un même produit et un même nombre de trajectoires donnent les mêmes résultats ; une simulation de 5 000 trajectoires donne exactement ceux du Diagnostic.

#### Scenario: 5 000 trajectoires
- **WHEN** l'utilisateur lance 5 000 trajectoires sans avoir changé le produit
- **THEN** le coupon au pair, la durée de vie espérée et la probabilité de perte sont ceux du Diagnostic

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

### Requirement: Distribution du total remboursé
Le résultat SHALL tracer l'histogramme du total remboursé (remboursement et coupons, en % du nominal, non actualisé), par classes de 5 points, avec le nominal, P10, P50 et P90 en repères, et la part des trajectoires en perte.

#### Scenario: Repères de l'histogramme
- **WHEN** l'histogramme d'un Phoenix est affiché
- **THEN** il porte un repère à 100 % du nominal et les repères P10, P50 et P90, et indique la part des trajectoires sous 100 %

### Requirement: Distribution de la durée de vie
Le résultat SHALL tracer, pour chaque date d'observation, la probabilité que le produit s'arrête à cette date (rappel ou échéance), avec la durée de vie espérée en repère.

#### Scenario: Somme des barres
- **WHEN** la distribution de la durée de vie d'un Phoenix trimestriel de 3 ans est affichée
- **THEN** elle compte 12 barres qui totalisent 100 %, et un repère à la durée de vie espérée

### Requirement: Échantillon de trajectoires
Le résultat SHALL tracer 100 trajectoires du niveau du panier aux dates d'observation, prises dans le premier bloc, chacune arrêtée à sa fin de vie, avec les barrières de rappel, de coupon (Phoenix) et de protection en repères.

#### Scenario: Trajectoire rappelée
- **WHEN** une trajectoire de l'échantillon est rappelée à la quatrième observation
- **THEN** sa ligne s'arrête à la quatrième observation

### Requirement: Résultat périmé
Quand le produit change après une simulation, le résultat SHALL rester affiché, marqué « Produit modifié depuis la simulation », avec le bouton « Relancer la simulation ». Chaque paramètre simulé qui diffère du produit en cours SHALL être marqué, en mots et pas seulement en couleur, avec sa valeur en cours.

#### Scenario: Barrière modifiée
- **WHEN** l'utilisateur modifie la barrière de protection après une simulation, puis revient au sous-onglet Monte Carlo
- **THEN** l'ancien résultat est atténué, marqué périmé, et le bouton propose de relancer

#### Scenario: Paramètre changé marqué
- **WHEN** la simulation a porté sur une protection de 60 % à maturité et le structureur l'a passée à 65 %
- **THEN** la ligne « Barrière de protection 60 % à maturité » est marquée et suivie de « en cours : 65 % à maturité », et les autres lignes ne sont pas marquées

### Requirement: Endpoint du Monte Carlo
`POST /api/products/monte-carlo` SHALL recevoir le corps de `POST /api/products/price` et un nombre de trajectoires parmi 5 000, 20 000 et 50 000, et rendre les indicateurs, la convergence, l'histogramme, la distribution de la durée de vie et l'échantillon. Un autre nombre donne une erreur 422.

#### Scenario: Nombre refusé
- **WHEN** la requête demande 30 000 trajectoires
- **THEN** la réponse est une erreur 422 qui liste les nombres acceptés

### Requirement: Paramètres simulés
Le résultat SHALL afficher, à côté de ses indicateurs, les paramètres du produit tel qu'il était au lancement de la simulation, avec les lignes et libellés des paramètres de la Comparaison (`product-comparison`). Les lignes sans objet pour le mécanisme SHALL être omises.

#### Scenario: Phoenix worst-of
- **WHEN** la simulation d'un Phoenix worst-of sur ASML, SAP et SIE de 3 ans, trimestriel, rappel 100 %, coupon 70 % avec mémoire, protection 60 % à maturité se termine
- **THEN** à côté des indicateurs s'affichent Sous-jacents « ASML.AS, SAP.DE, SIE.DE », Mécanisme « Autocall Phoenix », Panier « Worst-of », Maturité « 3 ans », Observations « Trimestrielle », Barrière de rappel « 100 % », Barrière de coupon « 70 %, mémoire », Barrière de protection « 60 % à maturité », sans ligne Plancher, Cap ni Bonus

#### Scenario: Discount
- **WHEN** la simulation d'un discount de 12 mois au cap de 100 % se termine
- **THEN** les paramètres affichés sont les sous-jacents, le mécanisme, la maturité, les observations « À l’échéance » et le cap « 100 % »

### Requirement: Paramètre de chaque indicateur
Chaque indicateur du résultat qui dépend d'un paramètre SHALL le nommer dans sa note : la barrière de rappel pour le rappel anticipé ; les termes de l'échéance du mécanisme (protection, plancher ou cap) pour la perte en capital ; la maturité pour la durée de vie espérée ; pour la mesure au pair, la barrière de coupon et la fréquence d'un Phoenix, le plancher d'un capital protégé ou le cap d'un discount.

#### Scenario: Notes d'un Phoenix
- **WHEN** la simulation du Phoenix ci-dessus se termine avec une durée de vie espérée de 17 mois
- **THEN** la note du rappel anticipé dit « barrière de rappel 100 % », celle de la perte en capital « protection 60 % à maturité », celle de la durée de vie « 17 mois, sur 36 au plus », et celle du coupon au pair « barrière de coupon 70 %, trimestriel »

#### Scenario: Perte moyenne gardée
- **WHEN** la perte moyenne en cas de perte vaut 31 %
- **THEN** la note de la perte en capital donne aussi « perte moyenne 31 % »
