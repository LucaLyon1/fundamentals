# report-benchmark Specification

## Purpose

Mettre le produit structuré en regard de placements simples dans le rapport PDF remis au client : l'investissement direct dans ses sous-jacents et un compte à terme, sur les mêmes trajectoires simulées, pour montrer ce que le produit change à la dispersion des issues.

## Requirements

### Requirement: Section de comparaison du rapport
Le rapport PDF SHALL contenir une section « Face à des placements simples », placée après le profil de remboursement et avant la distribution du Monte Carlo, pour tout produit calculable. Elle SHALL comparer trois placements : le produit, l'investissement direct dans les sous-jacents et un compte à terme. Sans coupon saisi ni coupon (ou participation) au pair positif, la section SHALL être omise ; un discount ou un bonus a toujours son prix juste et garde la section.

#### Scenario: Place de la section
- **WHEN** le rapport d'un Phoenix worst-of est généré après un Monte Carlo
- **THEN** la section « Face à des placements simples » suit le profil de remboursement et précède la distribution du Monte Carlo

#### Scenario: Bonus
- **WHEN** le rapport d'un bonus est généré
- **THEN** la section « Face à des placements simples » est présente

### Requirement: Placements comparés
Les trois placements SHALL être évalués sur les trajectoires de la simulation de référence du rapport (5 000 trajectoires, graine 42), chacun jusqu'à l'échéance du produit : après un rappel anticipé, le montant reçu du produit SHALL être placé au taux sans risque jusqu'à l'échéance.

#### Scenario: Rappel anticipé
- **WHEN** un Phoenix de trois ans est rappelé au bout d'un an sur une trajectoire
- **THEN** le montant reçu du produit est placé deux ans au taux sans risque, et les trois placements de cette trajectoire sont annualisés sur trois ans

### Requirement: Définition des placements
Le produit SHALL être pris à sa mesure de référence (`product-mechanisms`) : au coupon saisi, sinon au coupon au pair, à la participation au pair pour une note à capital protégé ou un shark fin, au prix juste pour un discount ou un bonus. Un discount ou un bonus est acheté à son prix juste : pour 100 investis, il détient à l'échéance 100 × remboursement / prix. L'investissement direct SHALL être un panier équipondéré des sous-jacents, acheté au départ, sans rééquilibrage, dividendes réinvestis ; pour une seule valeur, cette valeur. Le compte à terme SHALL rapporter le taux sans risque du produit.

#### Scenario: Libellé d'une valeur seule
- **WHEN** le produit porte sur ASML seule
- **THEN** l'investissement direct est libellé « Investissement direct dans ASML »

#### Scenario: Discount acheté au prix juste
- **WHEN** un discount de prix juste 92 % rembourse 100 % du niveau initial sur une trajectoire
- **THEN** le produit détient 108,70 pour 100 investis à l'échéance de cette trajectoire

### Requirement: Mesures de la comparaison
Pour chaque placement, la section SHALL donner le rendement annualisé au 5e centile, médian et au 95e centile, avec une barre de dispersion du 5e au 95e centile, sa médiane marquée, sur une échelle commune aux trois placements où le zéro est repéré, et la probabilité de perte en capital.

#### Scenario: Compte à terme
- **WHEN** le taux sans risque du produit vaut 2,5 % en continu
- **THEN** les trois centiles du compte à terme valent 2,53 % et sa probabilité de perte 0 %

#### Scenario: Perte en capital
- **WHEN** le montant détenu à l'échéance par le produit est sous le nominal dans 12 % des trajectoires
- **THEN** la probabilité de perte du produit affichée est de 12 %

### Requirement: Rendement annualisé d'une trajectoire
Le rendement annualisé d'une trajectoire SHALL être le montant détenu à l'échéance rapporté au nominal, annualisé sur la maturité du produit. Pour le produit, ce montant SHALL être le remboursement et les coupons, sans réinvestissement des coupons, placés au taux sans risque après un rappel.

#### Scenario: Montant à l'échéance
- **WHEN** un placement détient 112 % du nominal à l'échéance d'un produit de trois ans
- **THEN** son rendement annualisé sur cette trajectoire est de 3,85 %

### Requirement: Constats de la comparaison
La section SHALL dire, en fréquences sur 10, à quelle fréquence le produit fait mieux que l'investissement direct, puis que le compte à terme, trajectoire par trajectoire, à l'échéance du produit.

#### Scenario: Produit face au panier
- **WHEN** le rendement annualisé du produit dépasse celui de l'investissement direct sur 61 % des trajectoires et celui du compte à terme sur 83 %
- **THEN** la section dit « Le produit fait mieux que l'investissement direct 6 fois sur 10, et que le compte à terme 8 fois sur 10. »

### Requirement: Note de la simulation neutre au risque
La section SHALL expliquer que les trajectoires sont celles de la valorisation (neutres au risque) : en valeur actualisée moyenne, les placements se valent, et la comparaison porte sur la dispersion des issues, non sur un rendement espéré. Pour un produit au coupon saisi, la note SHALL donner sa valeur en pourcentage du nominal, face à 100 % pour les deux autres placements.

#### Scenario: Coupon saisi
- **WHEN** le produit est pris à un coupon saisi qui lui donne une valeur de 97,8 % du nominal
- **THEN** la note dit que le produit vaut 97,8 % du nominal, face à 100 % pour l'investissement direct et le compte à terme
