## ADDED Requirements

### Requirement: Pricer inverse
Quand un coupon est saisi, le Résultat SHALL proposer de résoudre un paramètre (barrière de protection, barrière de coupon pour le Phoenix, ou maturité) : la valeur la plus protectrice dont le coupon au pair atteint le coupon saisi, les autres paramètres fixés. Valeurs entières, sur la simulation de référence : le coupon trouvé est égal ou un peu supérieur à la cible.

#### Scenario: Barrière pour un coupon cible
- **WHEN** l'utilisateur saisit un coupon de 8 % et résout la barrière de protection
- **THEN** le Résultat donne la barrière la plus protectrice dont le coupon au pair atteint 8 %, avec ce coupon, et « Appliquer » la reporte dans le champ Barrière de protection

#### Scenario: Cible hors d'atteinte
- **WHEN** aucune valeur du paramètre ne donne un coupon au pair de 8 %
- **THEN** le Résultat le dit, avec le meilleur coupon possible et la valeur qui le donne

#### Scenario: Paramètre sans objet
- **WHEN** l'utilisateur résout la barrière de coupon d'une Athena par l'API
- **THEN** la réponse donne le motif : le mécanisme n'a pas de barrière de coupon

#### Scenario: Combinaisons qui atteignent la cible
- **WHEN** le structureur résout la barrière de protection pour un coupon de 15 %
- **THEN** un graphique donne, à chaque maturité annuelle de 1 à 8 ans et à celle du produit, la barrière la plus protectrice qui atteint 15 %, la zone des combinaisons qui l'atteignent aussi, le produit actuel en anneau, et au survol la barrière et le coupon au pair de chaque maturité ; en résolvant la maturité, l'ordonnée est la barrière de protection
