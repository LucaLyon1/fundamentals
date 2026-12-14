# Proposal

## Why

Le structureur avance par variantes : il part d'un produit, change une barrière ou la maturité, et veut savoir ce qu'il gagne et ce qu'il perd. Aujourd'hui, modifier le formulaire efface la version précédente ; il faut noter les chiffres à la main pour comparer. La matrice de sensibilité montre un paramètre à la fois ; la comparaison doit mettre côte à côte des structures entières, panier compris.

## What Changes

- Un bouton **« Garder comme variante »** dans le sous-onglet Produit fige le produit en cours (sous-jacents et paramètres) comme variante nommée B, C ou D. On en garde **trois au plus**, conservées dans le navigateur comme le produit en cours.
- Un nouveau sous-onglet **« Comparaison »** (`/structuration/comparaison`) met en colonnes le produit en cours (A) et les variantes :
  - paramètres (panier, mécanisme, maturité, fréquence, barrières, dégressivité, mémoire, observation de la protection, coupon saisi), une valeur qui diffère du produit en cours étant marquée ;
  - résultats de la simulation de référence : coupon au pair, valeur au coupon saisi, rappel anticipé, perte en capital, perte moyenne, durée de vie espérée, part des coupons versés ;
  - le Profil du produit de chaque colonne (mêmes cartes que le Diagnostic) ;
  - l'échéancier en graphique de chaque colonne.
- Chaque variante a **« Reprendre »** (elle remplace le produit en cours dans le formulaire) et **« Retirer »**.
- Aucun endpoint nouveau : chaque colonne reprend le diagnostic existant (`/api/products/diagnosis`).

Hors périmètre :
- plus de trois variantes, des variantes nommées librement ou partagées entre navigateurs ;
- la comparaison dans le rapport PDF ;
- le Monte Carlo de chaque variante (seule la simulation de référence est comparée) ;
- l'édition d'une variante sur place (on la reprend dans le formulaire).

## Capabilities

### New Capabilities
- `product-comparison`: variantes gardées du produit en cours et sous-onglet de comparaison côte à côte.

### Modified Capabilities

## Impact

- Frontend : `product.ts` (variantes, conservation dans le navigateur), `router.ts` (sous-onglet), `StructuringPage.tsx` (bouton, sous-onglet), un composant `ProductComparison.tsx` qui reprend `useProductDiagnosis` et `ScheduleChart`, `app.css`, tests.
- Backend : aucun changement.
- Docs : `DESIGN.md`, `PLAN.md`.
