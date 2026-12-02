# Tasks

## 1. Backend

- [x] 1.1 Ajouter `CountOut` et `IndexSummaryOut.buy_count`, calculé dans `index_summary` sur les valeurs qui ont des données. Tester le décompte et le démarrage à froid, et ajouter `buyCount` au test des noms de champs.

## 2. Frontend

- [x] 2.1 Ajouter `buyCount` au type `IndexSummary`, aux données de test et à la fixture `ftse100.json`.
- [x] 2.2 Remplacer la tuile Consensus par la tuile « Au moins Buy » dans `SummaryBand`, avec son infobulle. Retirer le style de la pastille propre à la synthèse.

## 3. Vérification et documentation

- [x] 3.1 Vérifier que `pytest`, `npm test`, `npm run lint` et `tsc` passent, et contrôler le bandeau sur une capture du S&P 100.
- [x] 3.2 Mettre à jour DESIGN.md et PLAN.md.
