# Tasks

## 1. Source Yahoo groupée

- [x] 1.1 Ajouter `fetch_quotes(symbols)` et `fetch_sparks(symbols, range)` à `source_yahoo.py` (session `YfData`, paquets de 20 pour les historiques). Enregistrer des fixtures réelles dans `tests/fixtures/` : une cotation groupée de 10 valeurs des 3 marchés plus les 3 taux de change, et un paquet d'historiques de 6 mois. Vérifier par des tests, sans réseau grâce à une session factice :
  - le découpage en paquets de 20 : 542 symboles donnent 28 appels ;
  - les taux de change ajoutés à la requête de cotation.

## 2. Calculs de la couche légère

- [x] 2.1 Créer `app/universe.py` (fonctions pures) : `parse_rating`, `fx_from_quotes` et `light_quote`, ainsi que le modèle `UniverseQuote`. Vérifier par des tests sur les fixtures :
  - « Consensus » (« 2.0 - Buy ») et « Pas de dividende » ;
  - « Performance sur un mois » et « Introduction récente » ;
  - « Sous la moyenne mobile » et les écarts aux plus haut et plus bas sur 52 semaines ;
  - « Valeur américaine » et « Valeur londonienne » (conversion en euros) ;
  - séance en cours écartée ;
  - date de résultats passée écartée.

## 3. Cache et rafraîchissement

- [x] 3.1 Ajouter les tables `universe_quotes` et `fx_rates` à `cache.py`, avec la fraîcheur sous la clé `universe` de `market_refresh`. Vérifier par des tests de cache : écriture, relecture, persistance après réouverture.
- [x] 3.2 Créer `UniverseRefresher` : verrou propre, `start_background`, `refresh_now`, requêtes en séquence, `with_retry`. Vérifier par des tests avec une source factice :
  - « Nombre de requêtes » (1 + 28) ;
  - « Paquet d'historiques en échec » (`stale` pour ces 20 valeurs seulement) ;
  - échec de la cotation : cache et date inchangés ;
  - un seul rafraîchissement à la fois.

## 4. API et commande en ligne

- [x] 4.1 Ajouter `UniverseOut` et l'endpoint `GET /api/universe`, qui lance `ensure_universe_fresh`. Vérifier par des tests `TestClient` :
  - « Premier appel » (542 identités, `refreshing`) ;
  - « Univers frais » (pas de rafraîchissement) ;
  - « Réponse complète » ;
  - « Valeur commune à deux indices » ;
  - « Taux du jour ».
- [x] 4.2 Ajouter `universe` aux choix de `python -m app.cli refresh`. Vérifier par un test de la commande le scénario « Rafraîchissement de l'univers ».
- [x] 4.3 Vérifier sur le réseau réel, une seule fois, que `python -m app.cli refresh universe` récupère les 542 valeurs. Relever :
  - la durée et le nombre de requêtes ;
  - le nombre de valeurs sans PER, sans note de consensus et sans `marketCapEur` ;
  - les trois taux de change.

  Vérifier aussi que toute la suite `pytest` passe.

## 5. Documentation

- [x] 5.1 Mettre à jour la documentation :
  - `backend/README.md` : endpoint `/api/universe` et commande `refresh universe` ;
  - PLAN.md : architecture en deux couches, API et feuille de route.

  Vérifier que les champs cités correspondent à la spec `universe-quotes`.
