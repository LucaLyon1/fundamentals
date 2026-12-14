## 1. Pricer inverse

- [ ] 1.1 Backend : `ProductService.solve` et `POST /api/products/solve` (422 sans coupon cible), sur le solveur de `product_analytics`. Vérifié par `test_api_products.py` (valeur trouvée, même coupon au pair une fois appliquée, motif pour l'Athena, 422)
- [ ] 1.2 Frontend : bloc « Pricer inverse » du Résultat, résultat valable pour le produit et le paramètre résolus, « Appliquer ». Vérifié par un test de composant et une capture
- [ ] 1.3 `DESIGN.md` (Résultat) et README backend (endpoint). Vérifier à la relecture
- [ ] 1.4 Frontière : `product_analytics.frontier` (une valeur par maturité, par dichotomie sur les mêmes trajectoires) dans la réponse de `/solve`, graphique `FrontierChart` sous le résultat. Vérifié par `test_api_products.py` (la frontière égale le solveur à la maturité du produit), un test de composant et une capture
