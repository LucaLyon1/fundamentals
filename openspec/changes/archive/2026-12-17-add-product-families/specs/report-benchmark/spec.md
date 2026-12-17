# Spec Delta

## MODIFIED Requirements

### Requirement: Section de comparaison du rapport
Le rapport PDF SHALL contenir une section « Face à des placements simples », placée après le profil de remboursement et avant la distribution du Monte Carlo, pour tout produit calculable. Elle SHALL comparer trois placements : le produit, l'investissement direct dans les sous-jacents et un compte à terme. Sans coupon saisi ni coupon (ou participation) au pair positif, la section SHALL être omise ; un discount ou un bonus a toujours son prix juste et garde la section.

#### Scenario: Place de la section
- **WHEN** le rapport d'un Phoenix worst-of est généré après un Monte Carlo
- **THEN** la section « Face à des placements simples » suit le profil de remboursement et précède la distribution du Monte Carlo

#### Scenario: Bonus
- **WHEN** le rapport d'un bonus est généré
- **THEN** la section « Face à des placements simples » est présente

### Requirement: Définition des placements
Le produit SHALL être pris à sa mesure de référence (`product-mechanisms`) : au coupon saisi, sinon au coupon au pair, à la participation au pair pour une note à capital protégé ou un shark fin, au prix juste pour un discount ou un bonus. Un discount ou un bonus est acheté à son prix juste : pour 100 investis, il détient à l'échéance 100 × remboursement / prix. L'investissement direct SHALL être un panier équipondéré des sous-jacents, acheté au départ, sans rééquilibrage, dividendes réinvestis ; pour une seule valeur, cette valeur. Le compte à terme SHALL rapporter le taux sans risque du produit.

#### Scenario: Libellé d'une valeur seule
- **WHEN** le produit porte sur ASML seule
- **THEN** l'investissement direct est libellé « Investissement direct dans ASML »

#### Scenario: Discount acheté au prix juste
- **WHEN** un discount de prix juste 92 % rembourse 100 % du niveau initial sur une trajectoire
- **THEN** le produit détient 108,70 pour 100 investis à l'échéance de cette trajectoire
