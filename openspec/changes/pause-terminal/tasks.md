# Tasks

## 1. Navigation

- [x] 1.1 `router.ts` : retirer `terminal` de `Route`, de `TABS` et de `parseRoute`. Vérifier par `router.test.tsx` et `tabs.test.tsx` : six onglets, `/terminal` donne le Dashboard
- [x] 1.2 `App.tsx` : ne plus appeler `useTerminal`, ne plus rendre `TerminalPage`, retirer la prop `terminal` de `TopBar` et le libellé de retour `/terminal`. Vérifier par `TopBar.test.tsx` et un test d'`App` qui ne trouve aucune requête vers `/api/terminal/*`

## 2. Passerelles

- [x] 2.1 `App.tsx` : ne plus passer `onAnalyzeInTerminal` à `StockPage`, `ScreenerPage` et `NewsPage`, ni `onInterpret` à `MacroPage`. Vérifier par `StockPage.test.tsx`, `MacroPage.test.tsx` et `NewsPage.test.tsx` : aucun bouton vers le Terminal
- [x] 2.2 Adapter les tests du Terminal qui passaient par la route (`TerminalPage.test.tsx`, `useTerminal.test.ts`) pour qu'ils rendent les composants directement. Vérifier : `npm test` et `pytest` passent en entier

## 3. Documentation

- [x] 3.1 `DESIGN.md` : six onglets, mention du Terminal en pause ; `PLAN.md` : ligne du change. Vérifier à la relecture qu'aucune capture ni règle ne décrit encore l'onglet Terminal comme visible
- [x] 3.2 Essai réel avec `.\start.ps1` : parcourir les six onglets et une page de valeur, ouvrir `/terminal`. Vérifier qu'aucun bouton ne mène au Terminal et que `/terminal` affiche le Dashboard

## Workflow follow-up

- Archiver ce change avant `add-product-builder`, dont les deltas `index-tabs` et `index-navigation` partent de l'état à six onglets.
