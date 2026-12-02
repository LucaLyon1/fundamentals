# Tasks

## 1. Mise en place du backend

- [x] 1.1 Créer `backend/pyproject.toml` (Python >=3.12 ; dépendances fastapi, uvicorn, yfinance en version fixée, pydantic ; extras dev pytest, httpx) et la structure `backend/app/`, `backend/data/universes/`, `backend/tests/`. Vérifier que `py -3.12 -m venv .venv`, puis `pip install -e .[dev]` dans le venv activé, réussissent, et que `python --version` dans le venv affiche 3.12.
- [x] 1.2 Ajouter un `.gitignore` à la racine (`.venv/`, `__pycache__/`, `backend/data/cache.sqlite3`). Vérifier que `pytest` s'exécute, avec 0 test collecté et sans erreur.

## 2. Univers de marchés (spec `market-universe`)

- [x] 2.1 Rédiger les CSV `sp100.csv`, `nasdaq100.csv`, `eurostoxx50.csv`, `ftse100.csv` et `nikkei225.csv` (colonnes `ticker,name`, tickers Yahoo avec leurs suffixes `.PA`, `.DE`, `.AS`, `.MI`, `.MC`, `.L`, `.T`, etc., et la date de composition en commentaire d'en-tête). Vérifier les décomptes de lignes : environ 100, 101 (deux classes d'actions Alphabet), 50, 100 et 225.
- [x] 2.2 Vérifier que chaque ticker des CSV est reconnu par Yahoo, avec un script ponctuel (une passe de `yf.Ticker(t).history(period="5d")`). Vérifier que le script ne remonte aucun ticker sans historique, ou corriger les tickers concernés.
- [x] 2.3 Implémenter `app/markets.py` : la constante des marchés (libellé FR et indices ordonnés, avec identifiant, libellé et CSV) ; les listes de constituants par indice ; l'ensemble dédoublonné du marché, avec la liste `indices` de chaque valeur. Vérifier par des tests unitaires :
  - trois marchés et cinq indices ;
  - scénario « Constituants du Nasdaq 100 » (`AAPL` et `ASML` présents, `JPM` absent) ;
  - `AAPL` a `indices` = `["sp100", "nasdaq100"]` ;
  - l'ensemble `us` compte entre 100 et 200 valeurs, sans doublon.
- [x] 2.4 Implémenter `GET /api/markets` (marchés, indices et nombre de valeurs par indice), et les erreurs 404 sur la route des valeurs : marché inconnu, indice hors du marché, `GET /api/markets/{market}/stocks`. Vérifier avec des tests `TestClient` couvrant les scénarios « Liste des marchés », « Marché sans indice », « Marché inexistant » et « Indice hors du marché ».

## 3. Calculs purs (spec `stock-snapshot`)

- [x] 3.1 Implémenter `consensus_label(score)` dans `app/metrics.py`. Vérifier par des tests aux frontières 1.5, 2.5, 3.5 et 4.5, ainsi que sur 1.3 et `None`.
- [x] 3.2 Implémenter `upside(target, close)`. Vérifier par des tests : 120/100 donne (20, 20.0), et un prix absent donne (None, None).
- [x] 3.3 Implémenter `realized_vol(closes, n)` (rendements log, ddof=1, √252, en %). Vérifier par des tests : une série à rendement constant donne 0 ; une série connue est comparée à une valeur calculée à la main ; 25 clôtures donnent `vol10` et `vol20` renseignées, `vol30` et `vol50` nulles.

## 4. Source Yahoo et construction des fiches (spec `stock-snapshot`)

- [x] 4.1 Définir les modèles Pydantic de `app/models.py` (fiche, breakdown, réponse d'indice avec `market` et `index` ; alias camelCase ; tous les champs de données optionnels). Vérifier par un test que la sérialisation produit exactement les noms de champs des specs.
- [x] 4.2 Implémenter `app/source_yahoo.py` : `fetch_raw(ticker)`, qui fait les appels `info`, `history(6mo)`, `recommendations` et `calendar`, puis les normalise selon la table du design. Cela couvre l'exclusion de la séance en cours, la normalisation du rendement en %, les dates en ISO, la première date d'earnings postérieure ou égale à aujourd'hui et le breakdown `0m`. Vérifier par des tests sur des fixtures enregistrées (une valeur US, une `.L` en GBp, une `.T`, une valeur sans dividende), sans accès réseau.
- [x] 4.3 Implémenter l'assemblage d'une fiche : données brutes, calculs de `metrics.py`, `dataStatus` et `asOf`. Vérifier par des tests couvrant les scénarios « Valeur sans dividende » (`dividendYield` = 0), « Valeur jamais récupérée » (`dividendYield` = `null`), « PEG absent » et « Fourchette de dates ».

## 5. Cache et rafraîchissement (spec `market-data-refresh`)

- [x] 5.1 Implémenter `app/cache.py` : création du schéma, upsert par valeur, lecture d'un marché, lecture et écriture de `last_refreshed_at` ; chemin de la base via `FUNDAMENTALS_DB`. Vérifier par des tests sur une base temporaire, dont la persistance après réouverture de la connexion.
- [x] 5.2 Implémenter `app/refresh.py` : un pool de 4 threads, 3 tentatives avec backoff sur rate-limit et erreurs réseau, isolation des échecs par valeur (statut `stale` si une fiche précédente existe, `unavailable` sinon) et écriture de `last_refreshed_at` en fin de rafraîchissement. Vérifier par des tests avec un `fetch_raw` simulé : scénarios « Ticker en erreur » et « Limitation temporaire ».
- [x] 5.3 Brancher `GET /api/markets/{market}/indices/{index}/stocks` :
  - lecture du cache du marché, filtrée sur les constituants de l'indice ;
  - détection de péremption à 24 h, au niveau du marché ;
  - lancement en arrière-plan protégé par le verrou par marché ;
  - métadonnées `market`, `index`, `lastRefreshedAt` et `refreshing` ;
  - fiches d'identité seule au démarrage à froid.

  Vérifier par des tests `TestClient` couvrant les scénarios « Indice en cache », « Données fraîches », « Données périmées servies », « Démarrage à froid », « Requêtes simultanées », « Deux indices d'un même marché » et « Démarrage à froid en cours ». Pour ce dernier, le `fetch_raw` simulé se bloque après N valeurs, et une lecture concurrente doit voir N fiches `ok`. Le `fetch_raw` simulé compte ses appels : `AAPL` n'est récupéré qu'une fois.
- [x] 5.4 Implémenter `python -m app.cli refresh <market|all>` : rafraîchissement forcé et synchrone, puis affichage des succès et des échecs. Vérifier par un test de la commande avec un `fetch_raw` simulé.

## 6. Documentation et vérification de bout en bout

- [x] 6.1 Rédiger `backend/README.md` : installation, lancement (`uvicorn app.main:app --reload`), commande de rafraîchissement, variable `FUNDAMENTALS_DB` et description du contrat (renvoi vers `/docs`). Vérifier que les commandes documentées fonctionnent telles qu'elles sont écrites.
- [x] 6.2 Lancer en réel `python -m app.cli refresh us`, puis `GET /api/markets/us/indices/sp100/stocks` et `GET /api/markets/us/indices/nasdaq100/stocks`. Vérifier qu'au moins 95 % des valeurs sont en statut `ok`, et contrôler à la main 3 valeurs (P/E, objectif de cours, dernière clôture) contre la page Yahoo Finance. Contrôler aussi que les valeurs à `dividendYield` = 0 ne versent effectivement pas de dividende.
- [x] 6.3 Répéter la même vérification sur `europe` et `asia`. Contrôler en particulier une valeur `.L` (GBp) et une valeur `.T` (JPY), et noter dans le README les éventuelles valeurs systématiquement en échec.

## Workflow follow-up

- Archiver le change après revue (`openspec archive add-market-data-layer`).
- Change suivant de la feuille de route : le tableau screener (frontend React).
