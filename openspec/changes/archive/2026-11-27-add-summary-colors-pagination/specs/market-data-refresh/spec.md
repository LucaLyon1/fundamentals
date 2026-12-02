# Spec Delta

## ADDED Requirements

### Requirement: Progression et clôture sur tout l'indice
La réponse de `GET /api/markets/{market}/indices/{index}/stocks` SHALL aussi contenir, calculés sur tout l'indice quelle que soit la page demandée :
- `okCount` : le nombre de valeurs dont `dataStatus` vaut `ok` ;
- `lastCloseDate` : la plus récente `lastCloseDate` des valeurs, ou `null` si aucune n'est connue.

#### Scenario: Progression sur tout l'indice
- **WHEN** un client demande les 20 premières valeurs du Nasdaq 100, alors que 40 de ses 101 valeurs ont été récupérées
- **THEN** `okCount` vaut 40 et `total` vaut 101

#### Scenario: Date de clôture sur tout l'indice
- **WHEN** les valeurs de la page demandée ont clôturé le 25/11/2026, et une valeur d'une autre page le 26/11/2026
- **THEN** `lastCloseDate` vaut `2026-11-26`
