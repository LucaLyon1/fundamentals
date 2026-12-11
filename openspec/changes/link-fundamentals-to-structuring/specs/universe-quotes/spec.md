## MODIFIED Requirements

### Requirement: Champs calculés sur l'historique
Chaque valeur SHALL contenir, calculés sur ses clôtures des séances terminées :
- `lastClose` et `lastCloseDate` ;
- `dayChangePct` ;
- `vol10`, `vol30`, `vol50` et `vol252`, selon la formule de `stock-snapshot` ;
- `perf1m` et `perf3m`, en %, la dernière clôture rapportée à celle d'il y a 21 et 63 séances.

Un champ dont l'historique est trop court vaut `null`.

#### Scenario: Performance sur un mois
- **WHEN** la dernière clôture vaut 110 et celle d'il y a 21 séances 100
- **THEN** `perf1m` vaut 10,0

#### Scenario: Introduction récente
- **WHEN** une valeur ne compte que 40 séances closes
- **THEN** `perf1m` et `vol30` sont renseignés, `perf3m` et `vol50` valent `null`

#### Scenario: Volatilité 1 an
- **WHEN** une valeur compte 300 séances closes
- **THEN** `vol252` est l'écart-type des 252 derniers rendements log journaliers, multiplié par √252, en %

#### Scenario: Moins d'un an d'historique
- **WHEN** une valeur ne compte que 200 séances closes
- **THEN** `vol252` vaut `null`
