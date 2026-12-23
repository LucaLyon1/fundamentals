# Proposal

## Why

Pour ajuster un produit, le structureur change un paramètre, relit le coupon au pair et la probabilité de perte, puis recommence. La matrice de sensibilité (spec `product-sensitivity`) montre deux paramètres à la fois, mais elle ne cherche rien : elle ne trouve pas, par exemple, « le coupon le plus haut avec une protection d'au moins 60 % et moins de 10 % de perte ». Décision de l'utilisateur, 2026-12-23 : l'objectif est écrit en texte libre, et la proposition est montrée avant d'être appliquée au produit.

## What Changes

- Nouveau sous-onglet **« Optimisation »** dans Structuration (`/structuration/optimisation`), après « Produit ».
- Le structureur écrit son objectif en une phrase, par exemple « maximiser le coupon avec une barrière de protection d'au moins 60 % et une probabilité de perte sous 10 % ».
- L'IA traduit la phrase en :
  - un **objectif** : maximiser ou minimiser la mesure au pair (coupon, participation ou prix juste), la probabilité de perte, la probabilité de rappel anticipé ou la durée de vie espérée ;
  - **un à trois paramètres libres**, avec leurs bornes ;
  - des **contraintes** sur ces mêmes indicateurs.
  
  Les autres paramètres restent ceux du produit.
- La **recherche est faite par le code**, jamais par l'IA. Elle parcourt la grille des paramètres libres (pas de la matrice de sensibilité) sur la simulation de référence du produit (5 000 trajectoires, graine 42), avec les taux de chaque maturité. Elle retient la meilleure combinaison qui respecte les contraintes, et quatre suivantes.
- Le **résultat** :
  - « Compris : … » et les parties non couvertes ;
  - la proposition (chaque paramètre changé, de sa valeur actuelle à la nouvelle) et ses indicateurs face à ceux du produit actuel ;
  - les alternatives ;
  - le nombre de combinaisons essayées et retenues.
  
  Si aucune combinaison ne respecte les contraintes, le résultat le dit et montre la plus proche.
- **« Appliquer au produit »** recopie les paramètres proposés dans le formulaire du sous-onglet Produit. Rien n'est appliqué sans ce clic.
- Sans clé API, ou si l'IA échoue, le sous-onglet le dit.
- Nouvel endpoint `POST /api/products/optimize`.

## Hors périmètre

- Changer le mécanisme, le mode de panier, la fréquence d'observation ou les sous-jacents : seuls les paramètres numériques de la matrice de sensibilité sont libres.
- Une optimisation continue (solveur) : la grille suit les pas de la matrice de sensibilité (5 points pour une barrière, 12 mois pour la maturité, 1 point pour la dégressivité ou le rebate).
- Plus de trois paramètres libres, ou plusieurs objectifs pondérés.
- Le coupon saisi comme paramètre libre : l'optimisation porte sur la mesure au pair.
- Une conversation à plusieurs tours.

## Capabilities

### New Capabilities

- `product-optimizer` : le sous-onglet Optimisation. Il couvre la traduction de l'objectif, la recherche sur grille, la proposition et ses alternatives, l'application au produit, le comportement sans IA et l'endpoint.

### Modified Capabilities

- `product-builder` : la liste des sous-onglets de Structuration gagne « Optimisation » (exigence de navigation inchangée sur le reste).

## Impact

- **Backend** :
  - `product_analytics.py` : `optimize`, sur les trajectoires partagées par maturité (`paths_by_maturity`) et le moteur de paiements (`_flows`), comme la matrice de sensibilité ;
  - nouveau `product_optimizer.py` : prompt, schéma de sortie, vérification des paramètres et des contraintes ;
  - `product_service.py`, `main.py`.
- **Frontend** :
  - `router.ts` ;
  - nouveau `OptimizerPanel.tsx` ;
  - `api.ts`, `App.tsx` / `StructuringPage.tsx` (application au formulaire) ;
  - `DESIGN.md`.
- **Coût** : un appel Claude (niveau `fast`) par objectif envoyé. La recherche prend une fraction de seconde à quelques secondes (729 combinaisons au plus).
