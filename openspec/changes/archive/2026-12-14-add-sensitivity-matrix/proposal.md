# Proposal

## Why

Le structureur raisonne en arbitrages (« barrière à 55 ou à 60 ? sur 3 ou sur 5 ans ? ») et lit ces arbitrages dans une matrice, pas dans un chiffre isolé. Le sous-onglet Produit ne donne que le coupon au pair du produit saisi : pour comparer, il faut retaper les paramètres un à un. La grille de sensibilité existe déjà dans le backend (`product-analytics`), mais seulement derrière le Terminal, en pause, et figée sur barrière de protection × maturité. Le pricer inverse, retiré le 2026-12-14, n'a pas convaincu ; la matrice répond au même besoin en montrant toutes les combinaisons voisines.

## What Changes

- Dans le formulaire du sous-onglet Produit, une petite icône en coin des champs **barrière de protection**, **barrière de coupon** (Phoenix), **barrière de rappel**, **dégressivité** et **maturité** ouvre une modale « Sensibilité ».
- La modale montre une matrice 5 × 5 : en lignes, le paramètre cliqué (cinq valeurs centrées sur la valeur saisie) ; en colonnes, un second axe **au choix dans la modale**, la maturité par défaut, sinon un autre de ces paramètres ou la volatilité (toutes les volatilités décalées de −4 à +4 points, pas de 2).
- Chaque case donne le coupon au pair, avec la probabilité de perte en capital en petit, sur une teinte claire proportionnelle au coupon ; la case du produit saisi est encadrée. Une combinaison impossible (barrière de coupon au-dessus de la barrière de rappel) ou sans coupon positif au pair affiche un tiret.
- Nouvel endpoint `POST /api/products/sensitivity` : corps de `/price`, paramètre en lignes et axe en colonnes ; même graine et mêmes trajectoires que le coupon au pair affiché, si bien que la case du produit redonne exactement ce coupon.

Hors périmètre :
- reporter une case dans le formulaire au clic (pas de bouton « Appliquer ») ;
- la matrice dans le rapport PDF ;
- d'autres mesures que le coupon au pair et la probabilité de perte (valeur au coupon saisi, durée de vie, probabilité de rappel) ;
- d'autres axes de marché que la volatilité (corrélation, dividendes, taux) ;
- un pas ou un nombre de valeurs réglables ;
- le Terminal, en pause, et sa `PricingGridCard`, inchangés.

## Capabilities

### New Capabilities
- `product-sensitivity`: matrice de sensibilité du coupon au pair d'un produit du sous-onglet Produit, ouverte depuis un paramètre du formulaire, avec un second axe au choix.

### Modified Capabilities

## Impact

- Backend : `product_analytics` (une grille générale, lignes × colonnes, qui reprend `grid_axis`, `paths_by_maturity` et `_flows` de la grille du Terminal), `ProductService` et `main.py` (nouvel endpoint), tests `test_product_analytics.py` et `test_api_products.py`.
- Frontend : `StructuringPage.tsx` (icône des champs), un composant de modale (sur le modèle de la modale d'agrandissement du Terminal, `<dialog>` natif), `api.ts`, `app.css` (en reprenant la carte de chaleur `term-heat` du Terminal), tests de composant.
- Docs : `DESIGN.md` (formulaire et modale), README backend (endpoint), `PLAN.md` (ligne `add-sensitivity-matrix`).
- Aucune dépendance nouvelle. Aucun changement des endpoints existants.
