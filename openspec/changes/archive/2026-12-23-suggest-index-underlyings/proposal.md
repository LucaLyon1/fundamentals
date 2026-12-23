# Proposal

## Why

Depuis `add-index-underlyings`, un panier peut être fait d'indices. Les suggestions restent pourtant des actions de l'univers : pour un worst-of Euro Stoxx 50 / S&P 500, le structureur attend d'autres grands indices (Nikkei 225, DAX…), pas Siemens. Demande de l'utilisateur, 2026-12-23 : « quand le panier est composé d'indices, les suggestions doivent être d'autres indices, et inversement avec les actions ».

## What Changes

- Un panier fait **uniquement d'indices** reçoit des suggestions d'indices, prises dans une liste fixe de 17 grands indices (États-Unis, Europe, Asie-Pacifique), hors ceux du panier. Un panier qui compte au moins une action garde les suggestions d'actions de l'univers, comme aujourd'hui.
- Pour des indices : corrélation et volatilité calculées comme pour une action (historique complet, 1 an quotidien ou 2 ans hebdomadaire si l'Asie se mêle à l'Europe ou aux États-Unis) ; tris par corrélation seulement ; les filtres « Fondamentaux solides » et « Grandes capitalisations » et les colonnes Secteur, PEG et Potentiel n'ont pas d'objet et ne s'affichent pas.
- Une suggestion porte son type (`kind`) ; un indice ajouté depuis les suggestions entre au panier comme indice (marque « Indice », dividende estimé ou inconnu).

## Hors périmètre

- Une liste d'indices configurable, ou les indices sectoriels.
- Un panier mêlant indices et actions : il reçoit des actions (une seule liste à la fois).

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `underlying-suggestions` : nouvelle exigence « Suggestions d'indices ».

## Impact

- Backend : `suggestions.py` (liste des indices candidats, `Suggestion.kind`), `product_service.suggestions` (branche des indices) ; tests `test_api_products.py`.
- Frontend : `api.ts` (`Suggestion.kind`), `ProductSuggestions.tsx` (colonnes, tri et filtres selon le type) ; tests.
- Docs : `DESIGN.md`, `PLAN.md`.
