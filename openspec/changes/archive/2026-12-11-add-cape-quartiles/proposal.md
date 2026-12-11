# Proposal

## Why

Au premier entretien (11 décembre 2026), le structureur a validé l'onglet Macro et demandé une seule chose : situer le CAPE de Shiller dans les quartiles de son historique, et peut-être dans les déciles extrêmes. Le centile seul (« 97e centile ») dit où est le marché, mais pas où commencent les zones « cher » et « très cher ». Les seuils sur la courbe rendent cette lecture immédiate et donnent un argument chiffré au client.

## What Changes

- Chaque indicateur de valorisation porte, en plus de sa médiane, ses premier et troisième quartiles (Q1, Q3) et ses premier et neuvième déciles (D1, D9), calculés sur tout son historique.
- `GET /api/macro` sert ces quatre seuils pour chaque indicateur de `valuation`.
- La carte du CAPE :
  - trace sur sa courbe D1, Q1, la médiane, Q3 et D9 en repères horizontaux, avec leur valeur lisible ;
  - ombre les zones entre ces repères, pour que le quartile de chaque période se lise sur la courbe ;
  - affiche sous le centile la position de la dernière valeur, par exemple « 4e quartile · décile supérieur ».
- L'infobulle du CAPE explique les quartiles et les déciles.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `macro-dashboard` :
  - « Centile et médiane historiques » : quartiles et déciles extrêmes en plus ;
  - « Indicateur de valorisation dans l'API » : champs des seuils ;
  - « Carte du CAPE » : repères, zones et position de la dernière valeur ;
  - « Infobulles des cartes macro » : l'infobulle du CAPE explique les seuils.

## Impact

- **Backend** : `macro.py` (calcul des seuils), `models.py` (champs de l'indicateur), tests `test_macro*`.
- **Frontend** : `MacroTiles.tsx` (repères, zones, ligne de position), `macroFormat.ts` (libellé de position), `help.ts` (`MACRO_HELP.cape`), `app.css`, tests `MacroTiles.test.tsx`, `macroFormat.test.ts`.
- **Documentation** : carte du CAPE dans `DESIGN.md`, nouvelle ligne dans `PLAN.md`.

## Hors périmètre

- Les seuils sur la carte de l'écart high yield ou de la courbe des taux.
- Changer la jauge du centile ou les crans du ton du CAPE.
- Les seuils calculés sur une fenêtre glissante (30 ans, après-guerre) au lieu de tout l'historique.
- Réafficher les autres indicateurs de valorisation (Buffett, Tobin, S&P 500 / M2) : l'API sert leurs seuils, l'onglet ne les montre pas.
