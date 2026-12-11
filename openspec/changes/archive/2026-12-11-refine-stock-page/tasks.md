# Tasks

## 1. Page d'une valeur (frontend)

- [x] 1.1 Retirer de `ConsensusDetail.tsx` le titre « Objectifs de cours », `TargetRangeView` et les propriétés devenues inutiles, et de `app.css` les styles `.target-*`. Vérifier par `StockPage.test.tsx` que la section Consensus n'affiche plus ni titre ni fourchette.
- [x] 1.2 Dans `StockPage.tsx`, ranger les indicateurs des familles Dividende et Agenda dans la famille Marché, sur la page seulement. Vérifier par `StockPage.test.tsx` le scénario « Dividende et agenda dans la famille Marché », et que `StocksTable.test.tsx` garde ses groupes « Dividende » et « Agenda ».
- [x] 1.3 Réordonner les groupes de `Fundamentals.tsx` : Bilan, Rentabilité, Croissance, Risque. Vérifier par `StockPage.test.tsx` le scénario « Ordre des groupes ».
- [x] 1.4 Limiter `NewsList.tsx` aux cinq premiers articles. Vérifier par `StockPage.test.tsx` le scénario « Plus de cinq articles ».
- [x] 1.5 Mettre à jour la page d'une valeur dans `DESIGN.md`, et ajouter la ligne du change à `PLAN.md`.

## 2. Intégration

- [x] 2.1 Exécuter `openspec validate refine-stock-page --strict`, `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.

## Workflow follow-up

- Archiver le change après revue.
