# Design

Rappel : les specs font foi sur tout autre document (ce design, DESIGN.md, PLAN.md, README).

## Context

- `product_analytics.pricing_grid` (Terminal, en pause) calcule déjà une grille 5 × 5 barrière de protection × maturité : `grid_axis` centre et décale les axes, `paths_by_maturity` tire une simulation par taux distinct à la plus longue maturité puis la tronque, `_flows` recalcule le franchissement d'une barrière américaine pour une autre barrière sur les mêmes trajectoires. La case du produit égale la term sheet au bit près.
- `ProductService._context` construit les termes, le marché et le taux du sous-onglet Produit ; `/price`, `/diagnosis` et `/monte-carlo` en partent, et `field_errors` valide les paramètres (422 par champ).
- Le Terminal a une modale d'agrandissement (`ZoomDialog`, `<dialog>` natif, `showModal` avec repli pour jsdom) et une carte de chaleur (`PricingGridView`, classes `term-heat*`, teinte `color-mix` de `--series-1`).

## Goals / Non-Goals

**Goals:**
- Une seule fonction de grille générale, lignes × colonnes, dont la grille du Terminal devient un cas particulier sans changer ses chiffres.
- Une matrice en 1 à 2 s pour les axes de paramètres, au plus ~6 s pour la volatilité.

**Non-Goals:**
- Pas de cache des matrices : chaque ouverture ou changement d'axe recalcule.
- Pas de refonte de la `PricingGridCard` du Terminal.

## Decisions

**1. `sensitivity_grid(terms, market, rates, row, column)` dans `product_analytics`.** Les axes sont des noms de paramètre (`protection_barrier_pct`, `coupon_barrier_pct`, `autocall_barrier_pct`, `autocall_step_down_pct`, `maturity_months`) ou `vol`. Les valeurs viennent de `grid_axis` avec un pas par paramètre (5, 5, 5, 1, 12) dans `BOUNDS` ; la volatilité a des décalages fixes (−4 à +4 points).
- Simulations : si un axe est la maturité, `paths_by_maturity` ; si un axe est la volatilité, une simulation par décalage (`_bumped`, plancher `MIN_VOL`), en tronquant comme ci-dessus si l'autre axe est la maturité ; sinon une seule `simulate_paths`. Chaque case appelle `_flows` sur les termes modifiés, puis `_fair` et `_loss`.
- `pricing_grid` est réécrite comme `sensitivity_grid(…, row=_row_param(terms), column="maturity_months")`, à condition que ses tests restent verts. Sinon (note protégée, plancher) elle reste telle quelle : on ne la touche pas pour la forcer.
- Alternative écartée : une fonction par paire d'axes, qui duplique la logique de simulation.

**2. Combinaison impossible.** Avant de pricer une case, on applique les règles de `field_errors` qui lient deux champs : barrière de coupon au-dessus de la barrière de rappel, et maturité non multiple de la période (impossible ici par construction, pas de 12 mois). Une case qui viole une règle porte `reason` et aucun coupon. C'est vérifié par case plutôt que par axe, car c'est la paire qui est invalide.

**3. Endpoint `POST /api/products/sensitivity`.**
- `SensitivityIn(ProductPriceIn)` avec `row` et `column` en `Literal`. Un axe inconnu donne le 422 de pydantic ; `main.py` ajoute le 422 « axe égal aux lignes » et « barrière de coupon sans objet pour l'Athena » sur le modèle du 422 de `/monte-carlo`.
- Réponse : `rows`, `columns` (valeurs numériques ; décalages pour la volatilité), `cells[row][col] = {fairPct | null, lossProbability, reason | null}`, `productRow`, `productColumn`, et `provenance`.
- Les taux par maturité viennent de `data.product_rates`, comme le solveur retiré.

**4. Frontend.**
- `Field` reçoit un `action` facultatif : le bouton icône, en coin du libellé (glyphe ▦, `aria-label` « Sensibilité de … »).
- `SensitivityDialog` reprend le schéma de `ZoomDialog` : `<dialog>`, `showModal` avec repli, fermeture par Échap, « × » ou clic sur le fond, focus rendu au bouton.
- La matrice reprend le balisage et les classes `term-heat*` de `PricingGridView`. Les styles sont dupliqués sous un préfixe `product-` si les classes du Terminal dépendent de son conteneur.
- La requête part de `productRequest(state, config)`, l'empreinte déjà utilisée par `useProductPrice` ; un hook local garde la dernière matrice pendant le recalcul (opacité 50 %, comme le résultat).
- Alternative écartée : un popover non modal. La matrice est large (6 colonnes) et masquerait le formulaire.

## Risks / Trade-offs

- [Axe volatilité × maturité : 5 simulations à 96 mois, ~6 s] → bouton désactivé et matrice précédente estompée pendant le calcul. Mesurer à l'implémentation ; au-delà de 8 s, limiter l'axe volatilité aux paramètres non maturité.
- [Barrière américaine et changement de barrière de protection] → déjà traité par `_flows` (minimum cumulé) ; un test compare une case à `/price` sur les mêmes paramètres.
- [Réécrire `pricing_grid` pourrait changer les chiffres du Terminal] → ne la réécrire que si ses tests restent identiques (décision 1).
- [jsdom n'implémente pas `showModal`] → même repli que `ZoomDialog`.

## Migration Plan

Ajout pur : un endpoint et un composant. Retour arrière : retirer l'icône et l'endpoint ; aucune donnée stockée.
