# Tasks

## 1. Suggestions (backend)

- [x] 1.1 Module de suggestions : rendements 6 mois (fiches de l'univers, historique long pour un sous-jacent hors univers), corrélation moyenne, filtre « Fondamentaux solides », tri avec inconnu en dernier, dix au plus ; volatilité sur la durée du produit des dix valeurs rendues (historique long à la demande). Vérifié par des tests unitaires (moyenne 0,20 / 0,40 → 0,30, valeur sans corrélation écartée, filtre PEG 3,1, tri par potentiel, tickers du panier exclus, volatilité « — » sur un historique trop court)
- [x] 1.2 `SuggestionsIn` / `SuggestionsOut`, `ProductService.suggestions`, `POST /api/products/suggestions` (422 : aucun ticker, plus de neuf, tri inconnu, maturité hors bornes). Vérifié par `test_api_products.py` et une mesure du temps sur le cache réel
- [x] 1.3 README backend : ligne de l'endpoint. Vérifier à la relecture

## 2. Panneau (frontend)

- [x] 2.1 `api.ts` et `ProductSuggestions` : panneau sous les sous-jacents, messages sans sous-jacent et à dix, tri et filtres (dont « Grandes capitalisations »), trois par trois avec « Voir plus », PEG et potentiel colorés, « Ajouter ». Vérifié par un test de composant (requête au changement du panier, du tri et du filtre ; ajout en dernière ligne)
- [x] 2.2 « Coupon si ajoutée » : appel de `/price` avec la suggestion en plus, coupon et écart en points, résultat gardé tant que le produit ne change pas, raison d'un échec. Vérifié par un test de composant (« 11,02 % (+1,81 pt) », résultat effacé quand le produit change) et une capture
- [x] 2.3 `DESIGN.md` (panneau des suggestions) et `PLAN.md`. Vérifier à la relecture

## 3. Vérification d'ensemble

- [x] 3.1 `pytest`, `vitest`, `tsc -b`, `oxlint` ; `openspec validate add-worst-of-screener --strict`
- [x] 3.2 Essai réel par le structureur : compléter un panier de deux valeurs à l'aide des suggestions

## Workflow follow-up

- Archiver le change une fois l'essai réel concluant.
