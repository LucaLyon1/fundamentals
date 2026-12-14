# Proposal

> Retiré de l'application le 2026-12-14, à la demande du structureur : le code est enlevé, les tâches sont rouvertes.

## Why

Le structureur part souvent d'un coupon à offrir à son client (« 8 % par an ») et cherche la structure qui le paie. Le sous-onglet Produit ne fait que le calcul direct : il donne le coupon au pair et la valeur au coupon saisi, pas la barrière qui y mène. Le solveur existe déjà dans le backend (`product_analytics.solve`), mais seulement derrière le Terminal, en pause.

## What Changes

- Dans le Résultat du sous-onglet Produit, quand un coupon est saisi, un bloc **« Pricer inverse »** : choix du paramètre (barrière de protection, barrière de coupon pour le Phoenix, maturité) et bouton « Trouver pour 8,00 % ».
- Le résultat donne la valeur trouvée et son coupon au pair, ou la cible hors d'atteinte avec le meilleur coupon possible ; « Appliquer » reporte la valeur dans le mécanisme.
- Nouvel endpoint `POST /api/products/solve`, qui reprend le solveur existant sur la simulation de référence du produit.

## Capabilities

### New Capabilities

### Modified Capabilities

- `product-builder` : pricer inverse du sous-onglet Produit.

## Impact

- Backend : `ProductService.solve`, endpoint `POST /api/products/solve` ; le solveur de `product_analytics` est réutilisé tel quel.
- Frontend : `solveProduct` dans `api.ts`, composant `Solver` dans `StructuringPage.tsx`.
