# Tasks

## 1. Backend

- [x] 1.1 `suggestions.py` : liste `INDEX_CANDIDATES` (ticker Yahoo, libellé, devise, marché) et `Suggestion.kind` ; `product_service.suggestions` : panier fait uniquement d'indices, suggestions d'indices (corrélation et volatilité comme une action, tri par corrélation, filtres ignorés). Vérifier par `test_api_products.py` : scénarios « Panier d'indices » et « Panier mêlé »

## 2. Frontend

- [x] 2.1 `api.ts` : `Suggestion.kind` ; `ProductSuggestions.tsx` : panier d'indices, tris par corrélation seuls, sans filtres ni colonnes Secteur, PEG, Potentiel ; titre de colonne « Indice » ; ajout avec `kind`. Vérifier par `ProductSuggestions` (tests du sous-onglet) : scénarios « Panier d'indices » et « Indice ajouté »
- [x] 2.2 `DESIGN.md` et `PLAN.md`

## 3. Vérification

- [x] 3.1 Sur Yahoo réel : panier ^STOXX50E + ^GSPC, suggestions d'indices avec corrélation et volatilité ; capture Chrome sans tête ; pytest, vitest, oxlint, `openspec validate suggest-index-underlyings --strict`
