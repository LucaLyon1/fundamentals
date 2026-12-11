# Tasks

## 1. Seuils côté backend

- [ ] 1.1 `macro.py` : calculer D1, Q1, Q3 et D9 de chaque indicateur de valorisation sur tout l'historique, par interpolation linéaire (même règle que la médiane). Vérifier par un test sur l'historique 10 à 20 : 11 ; 12,5 ; 17,5 ; 19
- [ ] 1.2 `models.py` : champs `decile1`, `quartile1`, `quartile3`, `decile9` de l'indicateur, `null` sans historique. Vérifier par un test de `GET /api/macro` sur le CAPE

## 2. Carte du CAPE

- [ ] 2.1 `macroFormat.ts` : libellé de position (quartile, puis décile extrême). Vérifier par `macroFormat.test.ts` sur les bornes : valeur égale à Q1, à la médiane, à Q3, à D9 et à D1
- [ ] 2.2 `MacroTiles.tsx` et `app.css` : ligne de position sous le centile ; repères D1, Q1, médiane, Q3, D9 avec leur libellé et leur valeur ; zones ombrées entre les repères, conformes à `DESIGN.md`. Vérifier par `MacroTiles.test.tsx` (cinq repères, libellés, position) et une capture de `/macro` à 1 440 × 900 px sans défilement
- [ ] 2.3 `help.ts` : infobulle du CAPE complétée par les quartiles et les déciles. Vérifier par le test des infobulles de `MacroPage.test.tsx`

## 3. Documentation

- [ ] 3.1 `DESIGN.md` : carte du CAPE (repères, zones, ligne de position) ; `PLAN.md` : ligne du change. Vérifier à la relecture que la section Macro décrit la carte telle qu'affichée
