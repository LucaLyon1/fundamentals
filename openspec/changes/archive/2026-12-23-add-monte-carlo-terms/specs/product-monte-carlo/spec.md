## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Résultat périmé
Quand le produit change après une simulation, le résultat SHALL rester affiché, marqué « Produit modifié depuis la simulation », avec le bouton « Relancer la simulation ». Chaque paramètre simulé qui diffère du produit en cours SHALL être marqué, en mots et pas seulement en couleur, avec sa valeur en cours.

#### Scenario: Barrière modifiée
- **WHEN** l'utilisateur modifie la barrière de protection après une simulation, puis revient au sous-onglet Monte Carlo
- **THEN** l'ancien résultat est atténué, marqué périmé, et le bouton propose de relancer

#### Scenario: Paramètre changé marqué
- **WHEN** la simulation a porté sur une protection de 60 % à maturité et le structureur l'a passée à 65 %
- **THEN** la ligne « Barrière de protection 60 % à maturité » est marquée et suivie de « en cours : 65 % à maturité », et les autres lignes ne sont pas marquées
