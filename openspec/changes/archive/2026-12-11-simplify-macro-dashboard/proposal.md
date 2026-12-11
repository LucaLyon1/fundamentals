# Proposal

## Why

Les sept cartes de l'onglet Macro se répètent : CAPE, Buffett, Tobin et S&P 500 / M2 mesurent tous le prix des actions face à leurs fondamentaux et sont tous au-delà du 97e centile, et le VIX double l'écart high yield en plus bruité. On ne garde qu'une carte par horizon, pour que la lecture du régime se fasse d'un coup d'œil :
- la valorisation, sur environ 10 ans : le CAPE de Shiller ;
- le cycle, de 6 à 18 mois : la courbe des taux américains ;
- le stress, en temps réel : l'écart high yield US.

## What Changes

- **BREAKING (interface)** : l'onglet Macro passe de sept à trois cartes, dans cet ordre : CAPE de Shiller, courbe des taux américains, écart high yield US. Les cartes de l'indicateur de Buffett, du Q de Tobin, de S&P 500 / M2 et du VIX sont retirées de l'onglet.
- Nouvelle grille plein écran : le CAPE sur toute la largeur de la première rangée, puisque son historique remonte à 1881 ; la courbe des taux et l'écart high yield se partagent la seconde.
- Le ton du VIX (crans 12, 15, 20 et 30 points) disparaît avec sa carte ; seuls restent le ton de valorisation (CAPE) et le ton de stress de l'écart high yield.
- Les infobulles de l'onglet ne couvrent plus que les trois cartes affichées.
- La carte de valorisation perd la ligne de l'estimation à date : le CAPE n'en a pas, et la ligne n'était réservée que pour aligner les jauges des quatre cartes.
- Les autres éléments des cartes, la courbe des taux, les états (`unavailable`, `stale`, chargement), « Interpréter le régime macro » et la mention des sources ne changent pas.
- L'API ne change pas : `GET /api/macro` sert toujours les 49 séries, dont Buffett, Tobin, S&P 500 / M2 et le VIX, avec l'estimation à date de Buffett et de Tobin, pour le Terminal.

**Hors périmètre :**
- tout changement du backend, du rafraîchissement, du cache ou de `GET /api/macro` ;
- le Terminal : le Market Strategist et la carte Macro continuent de lire toutes les séries, VIX compris ;
- remplacer le CAPE par l'Excess CAPE Yield, ou ajouter un indicateur de cycle économique (règle de Sahm, pente 10 ans – 3 mois en carte) ;
- une bascule entre la vue réduite et l'ancienne vue, ou le choix des cartes par l'utilisateur.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `macro-dashboard` :
  - « Tableau de bord de l'onglet Macro » : trois cartes au lieu de sept, et leur grille ;
  - « Ton des cartes macro » : sans le VIX ;
  - « Crans du ton des cartes macro », « Carte d'une série de marché », « Variations sans couleur des cartes macro » et « Carte d'un indicateur de valorisation » sont retirées. Leurs scénarios portaient sur les cartes supprimées. Elles sont remplacées par « Crans du ton du CAPE et de l'écart high yield », « Carte de l'écart high yield », « Variations sans couleur de l'écart high yield » et « Carte du CAPE » ;
  - « Estimation à date de Buffett et de Tobin » : l'estimation n'est plus affichée dans l'onglet, seulement servie par l'API ;
  - « Séries sans données » : scénarios sur les cartes restantes.

## Impact

- **Frontend** :
  - `MacroPage.tsx` : listes des cartes affichées ;
  - `MacroTiles.tsx` : ligne de l'estimation retirée de la carte de valorisation ;
  - `app.css` : grille de l'onglet Macro ;
  - `colorScale.ts` : crans du VIX retirés de `STRESS_BANDS` ;
  - `help.ts` : entrées `vix`, `buffett`, `tobin-q` et `sp500-m2` retirées de `MACRO_HELP` ;
  - tests : `MacroPage.test.tsx`, `MacroTiles.test.tsx` (exemples du VIX remplacés par l'écart high yield, Tobin et Buffett par le CAPE), `colorScale.test.ts` s'il couvre le VIX.
- **Backend** : aucun changement.
- **Documentation** : section Macro de `DESIGN.md`, nouvelle ligne dans `PLAN.md`.
