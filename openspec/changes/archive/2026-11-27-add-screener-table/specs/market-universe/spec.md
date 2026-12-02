# Spec Delta

## MODIFIED Requirements

### Requirement: Marchés disponibles
Le système SHALL proposer exactement trois marchés :
- `us` (« États-Unis ») ;
- `europe` (« Europe ») ;
- `asia` (« Asie »).

Chaque marché a un identifiant stable, un libellé en français et la liste ordonnée de ses indices. Chaque indice a une devise de référence (`currency`) : la devise de cotation de la majorité de ses constituants.

#### Scenario: Liste des marchés
- **WHEN** un client appelle `GET /api/markets`
- **THEN** la réponse contient les marchés `us`, `europe` et `asia`, chacun avec son identifiant, son libellé et ses indices ; chaque indice a un identifiant, un libellé, un nombre de valeurs et une devise de référence

#### Scenario: Devises de référence
- **WHEN** un client appelle `GET /api/markets`
- **THEN** `sp100` et `nasdaq100` ont `currency` = `USD`, `eurostoxx50` a `EUR`, `ftse100` a `GBp` et `nikkei225` a `JPY`
