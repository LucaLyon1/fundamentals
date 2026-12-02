# Proposal

## Why

Le screener (tableau, filtres, résumé, calendrier) a besoin d'une source de données fiable et rapide à interroger. Yahoo Finance est lent et rate-limité quand on l'appelle valeur par valeur. Il faut donc une couche backend qui récupère les données une fois par jour, calcule les indicateurs dérivés et sert le tout depuis un cache. C'est le socle de tous les changes suivants, donc il passe en premier.

## What Changes

- Création du backend Python (FastAPI) dans `backend/`.
- Trois marchés, chacun proposant un ou plusieurs indices, consultés séparément (pas de vue fusionnée) :
  - US : S&P 100, Nasdaq 100
  - Europe : Euro Stoxx 50, FTSE 100
  - Asie : Nikkei 225
- Une liste de constituants embarquée par indice.
- Récupération via Yahoo Finance, pour chaque valeur, des données suivantes : nom, secteur, devise, P/E, EPS, PEG, capitalisation, rendement du dividende, date ex-dividende, recommandation des analystes (score moyen, étiquette normalisée, répartition des votes), objectif de cours moyen, dernière clôture, prochaine date de publication des résultats.
- Calcul de l'upside (absolu et en %) et de la volatilité historique annualisée sur 10, 20, 30 et 50 séances.
- Cache local persistant :
  - rafraîchissement au plus une fois toutes les 24 h par marché ;
  - les données en cache restent servies pendant un rafraîchissement ;
  - une valeur en échec ne bloque pas le reste du marché.
- API HTTP en lecture seule :
  - `GET /api/markets` : liste des marchés et de leurs indices ;
  - `GET /api/markets/{market}/indices/{index}/stocks` : valeurs d'un indice, avec les métadonnées de fraîcheur.
- Commande en ligne pour forcer le rafraîchissement d'un marché (préchauffage du cache, tests).

## Capabilities

### New Capabilities

- `market-universe` : définition des marchés, de leurs indices et des constituants de chaque indice, et exposition de cette hiérarchie.
- `stock-snapshot` : la fiche de données d'une valeur (champs Yahoo et indicateurs calculés : upside, volatilités, consensus) et son exposition par indice.
- `market-data-refresh` : la politique de fraîcheur du cache, le déclenchement des rafraîchissements et la tolérance aux erreurs ou au rate-limit.

### Modified Capabilities

Aucune (projet vierge).

## Hors périmètre

- Tout le frontend : tableau, barre de consensus colorée, sélecteur marché puis indice.
- Recherche et filtres avancés. L'API renvoie l'indice entier ; le filtrage se fera dans un change ultérieur.
- Résumé agrégé (P/E moyen, upside moyen, etc.) et conversion de devises pour agréger des capitalisations.
- Calendrier corporate. Les dates ex-dividende et les dates de résultats sont exposées ici, mais la vue calendrier fera l'objet d'un change séparé.
- Données temps réel ou intraday.
- Comptes, portefeuilles, baskets, pages individuelles, news.
- Endpoint HTTP pour déclencher un rafraîchissement manuel. Seule la commande en ligne est fournie.

## Impact

- Nouveau code : `backend/` (application FastAPI, fetch Yahoo, calculs, cache, CLI, tests).
- Nouvelles dépendances Python : `fastapi`, `uvicorn`, `yfinance` (avec `pandas`/`numpy`), `pydantic` ; `pytest` et `httpx` pour les tests.
- Nouveau fichier de données : base SQLite locale, ignorée par le contrôle de version.
- Contrat d'API consommé par tous les changes frontend suivants. Les noms des champs JSON deviennent un contrat stable.
