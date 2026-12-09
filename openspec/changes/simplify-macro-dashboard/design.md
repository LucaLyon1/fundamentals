# Design

> La spec (`specs/macro-dashboard`) a la priorité sur ce document, sur `DESIGN.md`, sur `PLAN.md` et sur les README.

## Context

Voir proposal.md (Why). Ce qui existe :

- `MacroPage.tsx` choisit les cartes par deux listes d'identifiants, `VALUATION` (quatre indicateurs) et `MARKETS` (`vix`, `hy-spread`), entre lesquelles il place `YieldCurve`.
- `.macro-board` (`app.css`) est une grille de 4 colonnes × 2 rangées sur `100dvh − 230px`, `.macro-curve` prend 2 colonnes ; sous 1 100 px, 2 colonnes à hauteur libre ; sous 640 px, une seule.
- `ValuationTile` et `MarketTile` (`MacroTiles.tsx`) sont génériques ; `ValuationTile` réserve une ligne `.tile-estimate`, vide pour le CAPE, pour aligner les jauges des quatre cartes.
- `STRESS_BANDS` (`colorScale.ts`) porte les crans du VIX et de l'écart high yield ; `stressTone` renvoie `null` pour une série sans crans.
- `MACRO_HELP` (`help.ts`) ne contient que les séries des cartes ; un test de `MacroPage.test.tsx` vérifie qu'il couvre exactement les cartes affichées.

## Goals / Non-Goals

**Goals :**
- Changer l'onglet en ne touchant que la sélection des cartes, la grille et ce qui ne sert plus.
- Ne laisser aucun code mort : crans, infobulles et ligne d'estimation qui ne servaient qu'aux cartes retirées.

**Non-Goals :**
- Modifier `MacroChart`, `Sparkline`, `MarketTile` ou le calcul des tons.

## Decisions

### 1. Grille : le CAPE en pleine largeur, puis la courbe et l'écart high yield

`.macro-board` passe à 2 colonnes × 2 rangées, sur la même hauteur qu'aujourd'hui. La carte du CAPE prend les 2 colonnes de la première rangée ; la courbe des taux et l'écart high yield prennent une colonne chacun sur la seconde. Les cartes suivent l'ordre du DOM, donc l'ordre de la spec, de gauche à droite et de haut en bas.

À 1 440 × 900 px, cela donne une carte d'environ 1 400 × 330 px pour le CAPE, et deux cartes d'environ 690 × 330 px.

- *Alternative écartée* : trois colonnes sur une seule rangée. Chaque carte ferait environ 450 × 680 px : l'historique du CAPE depuis 1881 serait tassé, et la courbe des taux étirée en hauteur pour cinq maturités.
- *Alternative écartée* : la courbe des taux en pleine largeur. Elle n'a que cinq points ; la largeur sert mieux 145 ans d'historique.

Sous 1 100 px, la grille garde 2 colonnes à hauteur libre, le CAPE toujours en pleine largeur. Sous 640 px, une seule colonne, et le CAPE revient à une colonne. La règle `.macro-curve { grid-column: span 2 }` est retirée : la courbe ne prend plus qu'une colonne. Le CAPE est visé par `.macro-board > :first-child`, puisque la spec fixe l'ordre des cartes.

- *Alternative écartée* : une classe `macro-tile-wide` posée par `MacroPage`. Il faudrait une prop de plus dans `ValuationTile` et `Tile`, pour une seule carte.

### 2. Sélection des cartes

`VALUATION` devient `['cape']`, `MARKETS` devient `['hy-spread']`. L'ordre reste : valorisation, courbe des taux, marché.

### 3. Ce qui est retiré

- **Ligne d'estimation** de `ValuationTile` et sa règle `.tile-estimate` : aucune carte affichée n'a d'estimation. Le champ `estimate` reste dans le type `ValuationSeries` d'`api.ts`, puisque l'API le sert toujours.
- **Crans du VIX** dans `STRESS_BANDS` : `stressTone('vix', …)` renverra `null`, ce qui ne se produit plus dans l'onglet.
- **Infobulles** `vix`, `buffett`, `tobin-q` et `sp500-m2` de `MACRO_HELP`.

Les tests qui utilisaient le VIX, le Q de Tobin ou Buffett comme exemple de `MarketTile` ou `ValuationTile` passent à l'écart high yield et au CAPE ; le test de l'estimation de Buffett est retiré avec la ligne.

## Risks / Trade-offs

- [Une carte du CAPE très large et peu haute écrase la jauge et le chiffre contre une longue courbe] → La courbe prend déjà la hauteur libre de la carte ; contrôle à l'œil à 1 440 × 900, 1 000 et 600 px.
- [Le Terminal perd l'onglet comme vitrine du VIX et de Buffett] → Assumé : ils restent servis par `GET /api/macro`, et le Market Strategist les lit toujours.
- [Retour en arrière] → Changement purement frontend : `git revert` suffit, sans migration de données.
