# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation.

État actuel :
- **Accès à Yahoo** : tout passe par `source_yahoo.py`. Il fait un appel par valeur (`yf.Ticker(...).info`, `history`, `recommendations`, `calendar`), puis `normalize()` produit un `RawQuote`.
- **`Refresher`** :
  - il rafraîchit un marché avec 4 workers en parallèle et des nouvelles tentatives (`with_retry`) ;
  - il tient un verrou par marché et enregistre la fraîcheur dans la table `market_refresh`.
- **Séances terminées** : `completed_sessions(closes, tz, now)` écarte la séance en cours. Les volatilités sont calculées dans `metrics.py`.
- **Mesures du 30/11/2026**, faites avec la session de `yfinance.data.YfData`, qui gère cookies et crumb :
  - `GET /v7/finance/quote?symbols=<542 tickers>` : 542 résultats en 0,48 s ;
  - `GET /v7/finance/spark?symbols=<20 tickers>&range=3mo&interval=1d` : 20 résultats en 0,04 s, soit 64 séances.

## Goals / Non-Goals

**Goals :**
- Environ 30 requêtes, séquentielles, pour rafraîchir les 542 valeurs.
- Calculs purs et testés sur des fixtures enregistrées, sans réseau.
- Réutiliser les règles existantes : séances terminées, volatilités, étiquette de consensus, dividende à 0.

**Non-Goals :**
- Pas de fusion avec les fiches `snapshots` du Dashboard : les deux couches restent séparées. Le Screener les combinera (`add-stock-screener`).
- Pas de planificateur : le rafraîchissement se lance quand une requête trouve l'univers périmé, ou par la commande en ligne.

## Decisions

### Appels groupés, isolés dans `source_yahoo.py`

`source_yahoo.py` gagne deux fonctions :
- `fetch_quotes(symbols)` interroge `/v7/finance/quote`, avec `formatted=false` ;
- `fetch_sparks(symbols, range="6mo")` interroge `/v7/finance/spark`, par paquets de 20.

Elles passent par `YfData().get_raw_json`, la session de yfinance, qui gère déjà cookies, crumb et user-agent.

On demande 6 mois d'historique, et non 3. Il faut 64 clôtures pour `perf3m` (63 séances d'écart) et 51 pour `vol50`. Avec 3 mois, on n'obtient que 62 à 64 clôtures, ce qui laisse `perf3m` souvent à `null`. La taille de la réponse reste négligeable.

**Taux de change** : les symboles `EURUSD=X`, `EURGBP=X` et `EURJPY=X` sont ajoutés à la même requête de cotation. Leur `regularMarketPrice` donne le nombre d'unités de la devise pour 1 €.

**Alternative écartée** : `yf.download`, qui reste un appel par valeur sur l'endpoint chart, donc sans gain.

### Fonctions pures dans `universe.py`

- `parse_rating("2.0 - Buy")` renvoie `2.0`. L'étiquette est recalculée avec `consensus_label` (`metrics.py`), pour garder nos seuils, et non le libellé de Yahoo.
- `light_quote(constituent, quote, closes, fx, now)` produit un `UniverseQuote` :
  - séances terminées via `completed_sessions` ;
  - volatilités via `metrics` ;
  - performances 21 et 63 séances, écarts au plus haut et au plus bas sur 52 semaines et à la moyenne mobile 200 jours ;
  - capitalisation en euros, avec GBp ramené à GBP.
- `fx_from_quotes(quotes)` produit `{ date, rates: {USD, GBP, JPY} }`.

**Dividende** : on reprend la règle de `stock-snapshot`. `dividendYield` (déjà en %) s'il est présent ; sinon 0 si ni `dividendRate` ni `trailingAnnualDividendRate` ne sont rapportés ; sinon `null`.

**Résultats** : `earningsTimestampStart` est converti en date dans le fuseau de la place de cotation (`exchangeTimezoneName`). Il est gardé s'il est postérieur ou égal à la date du jour.

### Cache

Deux tables, dans la même base SQLite :
- `universe_quotes(ticker PRIMARY KEY, payload JSON, as_of)`, au même format que `snapshots` ;
- `fx_rates(currency PRIMARY KEY, rate, as_of)`.

La fraîcheur de l'univers réutilise `market_refresh`, avec la clé `universe`. Le cache reste simple : une seule notion de fraîcheur.

### `UniverseRefresher`

Un objet à part de `Refresher`, avec son propre verrou. Rafraîchir l'univers ne bloque pas le rafraîchissement d'un marché, et inversement : les deux touchent des tables différentes.

Déroulé :
1. **Cotation** : `fetch_quotes(univers + FX)`. En cas d'échec, on lève l'erreur : rien n'est écrit et la date de fraîcheur ne change pas.
2. **Historiques** : `fetch_sparks` par paquets de 20, en séquence. Un paquet en échec laisse ses 20 valeurs à leurs champs précédents, avec le statut `stale`.
3. **Écriture** : chaque valeur, et les taux de change.
4. **Fraîcheur** : enregistrement de la date de rafraîchissement.

Toutes les requêtes passent par `with_retry`, avec 3 tentatives et un délai croissant. `start_background()` et `refresh_now()` suivent les signatures de `Refresher`, pour la commande en ligne.

### Endpoint

`GET /api/universe` répond par `UniverseOut`. Il appelle d'abord `ensure_universe_fresh()`, sur le modèle de `ensure_fresh(market)`.

Une valeur jamais rafraîchie est servie avec son identité seule et le statut `unavailable`. La réponse n'est pas paginée : 542 valeurs d'une vingtaine de champs, soit environ 150 Ko, ce qui reste acceptable. Le Screener filtrera côté serveur.

## Risks / Trade-offs

- [`/v7/finance/quote` et `/v7/finance/spark` sont des endpoints non documentés.] → Ils sont isolés dans `source_yahoo.py`, comme le reste. Les tests reposent sur des fixtures enregistrées. En cas de rupture, la couche légère passe à `stale`, et le Dashboard n'est pas touché.
- [Une URL de 542 symboles approche les limites de longueur d'URL (environ 4 500 caractères mesurés).] → Le test du 30/11 passe. Si Yahoo refuse un jour, `fetch_quotes` découpe en paquets de 200, ce qui fait 3 appels.
- [Une note de consensus de Yahoo peut manquer : 46 valeurs sur 542 au 30/11.] → Le champ vaut `null`, et le Screener écarte ces valeurs des critères de consensus en le signalant.
- [Les taux de change du jour varient pendant la séance.] → On prend le taux du rafraîchissement, et l'interface affiche toujours le taux et sa date.

## Migration Plan

Les tables sont créées par `CREATE TABLE IF NOT EXISTS` au démarrage, sans migration. Au premier appel de `/api/universe`, l'univers est vide puis se remplit en quelques secondes.
