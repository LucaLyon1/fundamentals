# Tasks

## 1. Cartes et retraits (frontend)

- [x] 1.1 Dans `MacroPage.tsx`, réduire `VALUATION` à `['cape']` et `MARKETS` à `['hy-spread']`, et mettre à jour les commentaires (« trois cartes »). Réécrire les tests de `MacroPage.test.tsx` : scénario « Ouverture de l'onglet » (cartes `cape`, « Courbe des taux américains », `hy-spread`, dans l'ordre, 2 `article[data-series]`) ; scénario « Séries retirées de l'onglet » (aucune carte `buffett`, `tobin-q`, `sp500-m2` ni `vix`) ; scénario « Premier chargement » (courbe des taux sans point à 2 ans, CAPE et écart high yield en chargement) ; `SHOWN` = `cape`, `hy-spread`. Vérifier `npm test -- MacroPage`.
- [x] 1.2 Retirer de `ValuationTile` la ligne de l'estimation, et la règle `.tile-estimate` d'`app.css` (design, décision 3). Dans `MacroTiles.test.tsx`, remplacer le test du Q de Tobin par le scénario « Carte du CAPE » (« 39,4 », « nov 26 », « 97e centile depuis 1881 », médiane en tirets, ton très défavorable, sans ligne d'estimation) et retirer le test de l'estimation de Buffett. Vérifier `npm test -- MacroTiles`.
- [x] 1.3 Retirer les crans du VIX de `STRESS_BANDS` (`colorScale.ts`). Dans `MacroTiles.test.tsx`, faire passer les tests de `MarketTile` qui utilisaient le VIX à l'écart high yield : scénarios « Carte de l'écart high yield » (« 1 an +40 pb », sans date), « Seuils de l'écart high yield » (240, 300, 400, 600 et 800 pb), « Hausse de l'écart high yield » (« +12 pb » sans couleur), et les états chargement, « — » et `stale`. Adapter `colorScale.test.ts` s'il couvre le VIX. Vérifier `npm test -- MacroTiles colorScale`.
- [x] 1.4 Retirer `vix`, `buffett`, `tobin-q` et `sp500-m2` de `MACRO_HELP` (`help.ts`), avec toute constante devenue inutile (`YAHOO` si plus aucune entrée ne la cite). Vérifier par le test « chaque carte a son aide » de `MacroPage.test.tsx` et `npm test -- help`.

## 2. Grille (frontend)

- [x] 2.1 Dans `app.css`, passer `.macro-board` à 2 colonnes × 2 rangées, CAPE en pleine largeur par `.macro-board > :first-child`, retirer `grid-column: span 2` de `.macro-curve`, et adapter les points de rupture : sous 1 100 px, 2 colonnes à hauteur libre avec le CAPE en pleine largeur ; sous 640 px, une colonne (design, décision 1). Mettre à jour le commentaire de la grille. Vérifier `npm run lint` et `npm run build`.
- [x] 2.2 Mettre à jour la section Macro de `DESIGN.md` : trois cartes, grille (CAPE en pleine largeur, courbe des taux et écart high yield à parts égales), carte de valorisation sans estimation, carte de marché limitée à l'écart high yield, crans sans le VIX. Vérifier que plus aucune mention du VIX, de Buffett, de Tobin ou de S&P 500 / M2 ne décrit l'onglet.

## 3. Intégration

- [x] 3.1 Ajouter la ligne `simplify-macro-dashboard` à `PLAN.md`, puis exécuter `openspec validate simplify-macro-dashboard --strict`, `pytest` (backend inchangé), `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.
- [x] 3.2 Essai réel avec `.\start.ps1` sur `/macro`. Vérifier : les trois cartes dans l'ordre, sans défilement à 1 440 × 900 px (CAPE en pleine largeur, puis courbe des taux et écart high yield côte à côte) ; sans défilement horizontal à 1 000 px ; une colonne à 600 px ; la courbe du CAPE lisible sur toute la largeur ; `GET /api/macro` sert toujours le VIX, Buffett (avec son `estimate`), Tobin et S&P 500 / M2.

## Workflow follow-up

- Archiver le change après l'essai réel et la revue.
