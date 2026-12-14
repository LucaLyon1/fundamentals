# Tasks

## 1. Grille générale (backend)

- [x] 1.1 `sensitivity_grid` dans `product_analytics` : axes de paramètres (pas 5 / 5 / 5 / 1 / 12 mois, `grid_axis` dans `BOUNDS`) et axe volatilité (−4 à +4 points, plancher `MIN_VOL`), simulations partagées selon les axes, case impossible avec motif. Vérifié par `test_product_analytics.py` : lignes 10 à 30 % pour une protection à 15 %, case du produit égale au coupon au pair de `price`, barrière de coupon au-dessus du rappel en case impossible, colonne de volatilité 0 égale au produit
- [x] 1.2 `pricing_grid` reprise sur `sensitivity_grid` seulement si les tests de la grille du Terminal restent verts sans modification ; sinon laissée telle quelle. Vérifié par `pytest tests/test_product_analytics.py`

## 2. Endpoint

- [x] 2.1 `SensitivityIn` / `SensitivityOut`, `ProductService.sensitivity` et `POST /api/products/sensitivity` (422 : paramètres invalides, axe inconnu, axe égal aux lignes, barrière de coupon pour l'Athena). Vérifié par `test_api_products.py` (matrice 5 × 5, case du produit égale à `/price`, même réponse deux fois, les trois 422) et une mesure du temps sur un panier de 3 valeurs (axe maturité, axe volatilité)
- [x] 2.2 README backend : ligne de l'endpoint et décompte des endpoints de l'onglet Structuration. Vérifier à la relecture

## 3. Modale (frontend)

- [x] 3.1 `api.ts` : types et `productSensitivity`. Icône « Sensibilité de … » en coin des cinq champs (barrière de coupon pour le Phoenix seulement), désactivée si le produit est incalculable. Vérifié par un test de composant (icônes présentes, absentes pour l'Athena sur la barrière de coupon, désactivées sur saisie invalide)
- [x] 3.2 `SensitivityDialog` : titre, choix de l'axe (maturité par défaut, protection pour des lignes de maturité, sans le paramètre des lignes), matrice en carte de chaleur avec perte en second, case du produit encadrée, tirets et infobulles, légende et mention de simulation, chargement estompé, erreur avec « Réessayer », fermeture par Échap, « × » ou fond avec retour du focus. Vérifié par un test de composant (requête envoyée, axe changé puis recalcul, case encadrée, infobulle, fermeture et focus) et une capture de la modale
- [x] 3.3 `DESIGN.md` : icône des champs et modale de sensibilité ; `PLAN.md` : ligne `add-sensitivity-matrix`. Vérifier à la relecture

## 4. Vérification d'ensemble

- [x] 4.1 Suites complètes : `pytest`, `vitest`, `tsc -b`, `oxlint` ; `openspec validate add-sensitivity-matrix --strict`
- [x] 4.2 Essai réel par le structureur sur deux ou trois produits, retours notés

## Workflow follow-up

- Archiver le change une fois l'essai réel concluant.
