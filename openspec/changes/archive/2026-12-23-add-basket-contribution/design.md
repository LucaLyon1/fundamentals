# Design

## Decisions

### 1. Mêmes tirages, une valeur en moins

`simulate_paths(drop=i)` tire les mêmes chocs corrélés pour toutes les valeurs, puis calcule le panier sans la valeur `i` (barrière américaine et désactivante comprises, au pas des sous-pas). Alternative écartée : recalculer chaque panier réduit sur sa propre simulation de référence. Mesuré le 2026-12-23 : le bruit dû au seul changement de tirage était de l'ordre du seuil, et LVMH paraissait sans apport (−0,01 pt) quand, sur les mêmes tirages, son retrait coûte 0,56 pt. Les mêmes tirages coûtent aussi moins : pas de nouvelle préparation des données, 2 à 3 s pour quatre valeurs.

Conséquence : le chiffre « sans cette valeur » n'est pas exactement celui que le Résultat affichera après le retrait (autre simulation de référence) ; il en est proche, et c'est la bonne mesure de l'apport.

### 2. Coût pour l'investisseur, seuil proportionnel

Le retrait d'une valeur coûte du coupon ou de la participation (ou relève le prix juste d'un certificat). Il peut aussi en rapporter : un Phoenix sans une valeur peu volatile est plus souvent rappelé, donc paie moins de coupons, et son coupon au pair monte (Coca-Cola dans NVDA, AMD, KO). Une valeur est sans apport si ce coût est sous le seuil et si la perte en capital ne monte pas de plus d'un point. Seuil proportionnel (2 % de la mesure, plancher 0,25 pt de coupon) : un seuil fixe de 0,25 pt ne signalait pas Nestlé dans ASML, BESI, NESN, dont le retrait coûte un peu plus de 0,25 pt sur un coupon élevé.

### 3. Calcul à côté du prix

Le frontend demande l'apport avec le prix, à la même empreinte et au même délai ; la note ne s'affiche que pour la réponse du produit courant, jamais pendant un recalcul.
