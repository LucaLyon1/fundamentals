# Tasks

## 1. Backend

- [x] 1.1 `optimize` et la sélection dans `product_analytics.py` (axes au pas, 9 valeurs au plus, combinaisons impossibles, contraintes, égalité au plus proche, plus proche si aucune ne respecte) ; vérifier par des tests : combinaison du produit égale au Diagnostic, pas élargi de 10 à 100 %, contrainte de perte respectée, contraintes impossibles
- [x] 1.2 `product_optimizer.py` : prompt, `OptimizerSpec`, `check` (paramètres permis, bornes, rappel sans barrière, non couvert) ; vérifier par des tests unitaires dont la barrière de coupon d'un reverse convertible
- [x] 1.3 `ProductService.optimize` et route `POST /api/products/optimize` (422, indisponible, refus motivés) ; vérifier avec `ReplayLLMClient` dans `test_api_optimizer.py`

## 2. Frontend

- [x] 2.1 `api.ts`, sous-onglet dans `router.ts` (et tests de la rangée des sous-onglets), `useOptimizer`, `OptimizerPanel.tsx`, application au formulaire ; vérifier dans `OptimizerPanel.test.tsx` les scénarios de la spec
- [x] 2.2 `DESIGN.md` et capture headless du sous-onglet ; vérifier : `npm test` passe, capture conforme

## Workflow follow-up

- Montrer l'optimiseur au structureur avant d'archiver.
