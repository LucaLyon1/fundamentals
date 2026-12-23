# Proposal

## Why

Demande du structureur relayée le 2026-12-23 : être prévenu quand une valeur du panier n'apporte rien au produit (elle ne change presque rien et devrait être retirée). Dans un worst-of, chaque valeur ajoute du risque ; une valeur qui ne paie pas ce risque en coupon alourdit le produit pour rien.

## What Changes

- Après chaque calcul du produit, le backend le recalcule sans chacune de ses valeurs, sur les mêmes tirages que la simulation de référence du produit entier.
- Une valeur est **sans apport** quand la retirer coûte à l'investisseur moins de 2 % de la mesure au pair (coupon ou participation ; au moins 0,25 point de coupon, 1 point de participation) ou moins de 0,25 point de prix juste, sans accroître la perte en capital de plus d'un point.
- Sous la table des sous-jacents, une note dit, pour chaque valeur sans apport, la mesure au pair et la perte en capital sans elle face à celles du produit, avec « Retirer <nom> ». Rien ne s'affiche quand chaque valeur compte.
- Nouvel endpoint `POST /api/products/contribution`.
- Pas d'IA : un calcul, reproductible, disponible sans clé.

## Hors périmètre

- Proposer une valeur de remplacement : c'est le rôle des Suggestions.
- L'apport dans le Diagnostic ou le rapport PDF.

## Capabilities

### New Capabilities

- `basket-contribution` : apport de chaque valeur au produit, et note des valeurs sans apport.

### Modified Capabilities

Aucune.

## Impact

- Backend : `structurer.simulate_paths(drop=…)`, `ProductService.contribution`, route dans `main.py`, tests `test_api_contribution.py` et `test_structurer.py`.
- Frontend : `api.ts`, `useContribution`, note dans le panneau Sous-jacents (`StructuringPage.tsx`), `app.css`, `BasketContribution.test.tsx`.
- Docs : `DESIGN.md` (sous-onglet Produit).
