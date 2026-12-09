# Tasks

## 1. Frontend

- [x] 1.1 `StructureMenu.tsx` : contexte `TerminalActionsContext`, phrase de structuration par mécanisme et nombre de valeurs, menu sur `FilterMenu` ; `TerminalPage.tsx` fournit le contexte. Vérifier par les tests Vitest de la tâche 1.3.
- [x] 1.2 `GenUIRenderer.tsx` et `cards.tsx` : sélection pour `DropScreenCard` et `FundamentalsTableCard`, cases par ligne et « tout cocher », limite de dix, aucune case dans la modale agrandie ; styles dans `app.css`. Vérifier par `npm run lint` et `npm run build`.
- [x] 1.3 Tests Vitest : tout cocher, limite de dix, phrase envoyée pour trois valeurs et pour une seule (note : panier équipondéré), consigne et choix inactifs sans sélection, choix inactifs pendant un tour, pas de cases sans contexte ni dans la modale. Vérifier par `npm test`.
- [x] 1.4 `DESIGN.md` : cases de sélection et menu « Structurer » des tableaux de valeurs ; relecture.

## 2. Routage et validation

- [x] 2.1 `evals/routing_structurer.jsonl` : demandes du menu (trois valeurs, une valeur) avec un `DropScreenCard` sur le canvas, intention attendue `structuring` ; vérifier que le jeu se recharge (`read_rows`) sans erreur.
- [x] 2.2 Exécuter `openspec validate add-table-structuring --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`.
- [x] 2.3 Essai réel : « Donne-moi 5 valeurs qui ont baissé sans raison », cocher trois valeurs, « Autocall Phoenix » ; le tour doit aboutir à la term sheet worst-of de ces trois valeurs.
