## ADDED Requirements

### Requirement: Volatilité 1 an
Chaque valeur d'un indice SHALL porter `vol252`, repris de la couche légère de l'univers (`universe-quotes`) pour le même ticker. Sans ligne de l'univers pour ce ticker, ou avec moins de 253 clôtures, `vol252` vaut `null`.

#### Scenario: Valeur du S&P 100
- **WHEN** la couche légère donne à AAPL une `vol252` de 24,8
- **THEN** la ligne d'AAPL dans `GET /api/markets/us/indices/sp100/stocks` porte `vol252` = 24,8

#### Scenario: Couche légère pas encore chargée
- **WHEN** l'univers n'a jamais été rafraîchi
- **THEN** `vol252` vaut `null` pour toutes les valeurs de l'indice
