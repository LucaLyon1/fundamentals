# Proposal

## Why

Demandes du structureur relayées le 2026-12-23 : la courbe du CAPE de Shiller n'a pas d'échelle de temps (on ne sait pas quand le CAPE a culminé), et le Q de Tobin, retiré de l'onglet lors du passage à trois cartes, doit revenir. Le backend le calcule toujours.

## What Changes

- Le Q de Tobin redevient une carte de valorisation, à côté du CAPE : même rendu (centile, quartiles, seuils sur la courbe, ton).
- La grille passe à deux rangées de deux cartes à parts égales : CAPE et Q de Tobin, puis courbe des taux et écart high yield.
- Sous la courbe de chaque carte de valorisation, une échelle de temps : les années, au pas qui en garde sept au plus.
- Infobulle du Q de Tobin (pourquoi, calcul et source).

## Hors périmètre

- Une vue macro composée par le structureur, en langage naturel : change à part (`add-macro-composer`).
- L'indicateur de Buffett, S&P 500 / M2 et le VIX restent hors de l'onglet.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `macro-dashboard` : « Tableau de bord de l'onglet Macro » (quatre cartes) ; nouvelle exigence « Échelle de temps des cartes de valorisation ».

## Impact

- Frontend : `MacroPage.tsx` (liste des cartes), `MacroTiles.tsx` (échelle de temps), `help.ts`, `app.css`, tests de `MacroPage.test.tsx`.
- Aucun changement du backend ni de l'API.
- Docs : `DESIGN.md` (Macro).
