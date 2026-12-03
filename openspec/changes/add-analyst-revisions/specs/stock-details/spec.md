# Spec Delta

## MODIFIED Requirements

### Requirement: Endpoint d'une valeur
Le système SHALL exposer `GET /api/stocks/{ticker}`, où `ticker` est le ticker Yahoo d'un constituant de l'univers. La réponse contient `market`, `indices`, `lastRefreshedAt`, `refreshing`, `stock` (la fiche, identique à celle de la liste de l'indice), `history`, `details`, `consensusTrend`, `targetRange`, `news` (spec `stock-news`) et `revisions` (spec `analyst-revisions`). Un ticker absent de l'univers donne une erreur 404.

#### Scenario: Valeur connue
- **WHEN** un client appelle `GET /api/stocks/AAPL`
- **THEN** la réponse contient `market` = `us`, `indices` = `["sp100", "nasdaq100"]` et la fiche de `AAPL`

#### Scenario: Ticker inconnu
- **WHEN** un client appelle `GET /api/stocks/ZZZZ`
- **THEN** l'API répond 404
