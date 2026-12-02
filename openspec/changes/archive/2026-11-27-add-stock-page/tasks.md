# Tasks

## 1. Backend : données de la valeur depuis Yahoo

- [x] 1.1 Étendre `source_yahoo` : nouvelles `INFO_KEYS`, sessions datées dans `RawQuote` (`closes` dérivé), `consensus_trend` (`0m` à `-3m`, de la plus ancienne à la plus récente), `details` (fractions converties en %, `debtToEquity` ÷ 100) et `target_range`. Réenregistrer les fixtures AAPL, AMZN, HSBA.L et 7203.T. Vérifier par des tests les scénarios « Pourcentages », « Dette sur fonds propres », « Quatre mois de votes » et « Fourchette complète ». Vérifier aussi que les tests existants (volatilité, variation du jour) passent toujours.
- [x] 1.2 Ajouter `normalize_news` (fonction pure) et `fetch_news`, avec la fixture `AAPL_news.json`. Vérifier par des tests les scénarios « Article Yahoo » et « Article incomplet », le tri par date décroissante et la limite à 10.

## 2. Backend : cache et rafraîchissement

- [x] 2.1 Ajouter les tables `stock_details` et `news`, ainsi que `Cache.upsert(market, snapshot, details)`, `read_details`, `read_news` et `write_news`. Vérifier par des tests l'écriture et la lecture, et la persistance après réouverture de la base (scénario « Redémarrage »).
- [x] 2.2 Enregistrer les détails dans `Refresher._refresh_one`, et extraire la politique de tentatives dans un utilitaire partagé. Vérifier par des tests les scénarios « Rafraîchissement d'un marché » (même nombre d'appels par valeur) et « Échec d'une valeur » (détails de la veille conservés).
- [x] 2.3 Créer `app/news.py` (`NewsFetcher` : verrou par ticker, thread démon, tentatives, TTL de 6 h). Vérifier par des tests les scénarios « Requêtes simultanées », « Yahoo indisponible » et « Cache récent ».

## 3. Backend : endpoint

- [x] 3.1 Ajouter les modèles de réponse et `GET /api/stocks/{ticker}`, et extraire `ensure_fresh(market)`. Vérifier par des tests `TestClient` :
  - « Valeur connue », « Ticker inconnu », « Marché périmé » ;
  - « Cache antérieur » (`history` vide, détails `null`) ;
  - « Première ouverture » (`news.refreshing` = `true`, puis articles).

  Vérifier aussi que toute la suite `pytest` passe.
- [x] 3.2 Documenter l'endpoint dans `backend/README.md`. Vérifier par un `curl` sur `/api/stocks/AAPL` que la réponse correspond, le serveur lancé, après `refresh us`.

## 4. Frontend : routage et lien

- [x] 4.1 Créer `router.ts` (`useRoute`, `navigate`, `Link`). Vérifier par des tests la lecture de `/valeur/HSBA.L`, `popstate`, et le clic simple (navigation interne) opposé au clic avec Ctrl (comportement natif, pas de `preventDefault`).
- [x] 4.2 Faire du nom et du ticker de la colonne Société un `Link`. Vérifier par des tests les scénarios « Clic sur le ticker » et « Nouvel onglet ».
- [x] 4.3 Faire évoluer `App` et `useIndexStocks` : rendu selon la route, interrogation du tableau suspendue sur la page d'une valeur, `pages` et données conservés au retour, sélecteurs qui ramènent au tableau. Vérifier par des tests les scénarios « Retour après consultation » (40 lignes, tri PER), « Changement d'indice depuis la page », et l'absence de requête de liste pendant la consultation.

## 5. Frontend : page de la valeur

- [x] 5.1 Ajouter les types de l'endpoint dans `api.ts`, `fetchStock` et le hook `useStock` (interrogation tant que `refreshing` ou `news.refreshing`, 404 distinct). Vérifier par des tests les scénarios « Actualités qui arrivent », « Départ de la page » et « Ticker inconnu ».
- [x] 5.2 Créer `StockPage` : en-tête, lien de retour (y compris après une ouverture directe), titre de l'onglet, indicateurs groupés par famille (réutilisation de `COLUMNS` avec la devise de la valeur). Vérifier par des tests les scénarios « En-tête d'Apple », « Titre de l'onglet », « Indicateurs colorés », « Retour après ouverture directe » et « Ouverture directe » (HSBA.L : retour vers le FTSE 100).
- [x] 5.3 Créer `niceTicks` et `PriceChart` (SVG, couleur selon la période, lavis, point final, grille, mois, réticule au survol et au clavier, infobulle, `aria-label`, vue en tableau). Vérifier :
  - par des tests `niceTicks` (scénario « Graduations ») et les scénarios « Valeur en hausse sur 6 mois », « Historique indisponible », « Survol » et « Clavier » ;
  - dans le navigateur, l'absence de chevauchement des étiquettes à 1 440 px.
- [x] 5.4 Extraire `ConsensusBar` de `ConsensusCell`, puis créer `ConsensusDetail` (barres par mois, fourchette des objectifs). Vérifier par des tests les scénarios « Quatre mois » et « Clôture dans la fourchette », la fourchette incomplète, et que les tests de la cellule de consensus du tableau passent toujours.
- [x] 5.5 Ajouter les seuils de la croissance, des marges, du ROE, de la dette, du FCF et du bêta à `colorScale.ts`, et leurs textes d'aide. Créer `Fundamentals`. Vérifier par des tests chaque frontière, et les scénarios « Données affichées », « Données indisponibles », « Marge opérationnelle élevée », « Chiffre d'affaires en recul », « Endettement modéré » et « Fonds propres négatifs ».
- [x] 5.6 Créer `NewsList`. Vérifier par des tests les scénarios « Article » (lien en nouvel onglet avec `rel`, heure locale) et « Liste vide », et l'état de chargement.

## 6. Documents

- [x] 6.1 Mettre à jour DESIGN.md (écran de la page individuelle : zones, graphique, fourchette des objectifs, échelle des données approfondies) et PLAN.md (endpoint, données, actualités, feuille de route). Vérifier que DESIGN.md et PLAN.md ne contredisent pas les specs du change.

## 7. Vérification d'ensemble

- [x] 7.1 Lancer `python -m app.cli refresh us`, puis, dans le navigateur :
  - ouvrir une valeur depuis le tableau après avoir chargé 40 lignes et trié ;
  - vérifier chaque section, l'arrivée des actualités et le retour avec l'état conservé ;
  - ouvrir `/valeur/BRK-B` directement ;
  - ouvrir une valeur en Ctrl+clic.

  Vérifier enfin que `pytest`, `npm test`, `npm run lint` et `npm run build` passent sans erreur.

## Workflow follow-up

- Archiver d'abord `add-screener-table`, puis `add-summary-colors-pagination`, puis ce change.
- Vérifier que `openspec validate --specs --strict` passe après les archivages.
