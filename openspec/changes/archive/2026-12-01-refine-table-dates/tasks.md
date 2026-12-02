# Tasks

## 1. DIV% non coloré

- [x] 1.1 Retirer le cran du DIV% dans le tableau, la synthèse et l'onglet Secteurs. Supprimer `yieldTone` et `YIELD_BANDS`, et passer les infobulles à « Non coloré ». Adapter les tests.

## 2. Dates

- [x] 2.1 Passer `formatDate` et `formatDateTime` au format « JJ mmm AA ». Adapter les tests qui citent des dates.

## 3. Tableaux

- [x] 3.1 Ajouter `--fs-table` (13 px) et `--fs-table-header` (11 px), et passer `--cell-pad` à 12 px. Appliquer ces tailles aux cellules, aux en-têtes, aux surtitres et au micro des tableaux.

## 4. Vérification et documentation

- [x] 4.1 Vérifier que `npm test`, `npm run lint` et `tsc` passent, et contrôler le tableau du S&P 100 sur une capture à 1 440 px.
- [x] 4.2 Mettre à jour DESIGN.md et PLAN.md, et aligner les changes en cours sur le nouveau format de date.
