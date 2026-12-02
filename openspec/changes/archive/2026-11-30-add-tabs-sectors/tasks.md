# Tasks

## 1. Backend : agrégats sectoriels

- [x] 1.1 Rendre `_mean` public dans `summary.py` et créer `app/sectors.py`, qui contient `sector_stats(all_stocks, retained, index_currency)`. Il fournit `name`, `count`, `weight`, `dayChangePct` et `summary` par secteur. Vérifier par des tests unitaires (`tests/test_sectors.py`) :
  - « Moyennes d'un secteur » ;
  - « Variation du jour moyenne » ;
  - « Sans filtre » (somme des poids ≈ 100) ;
  - « Avec filtre » (dénominateur sur tout l'indice) ;
  - « Valeur cotée dans une autre devise » (GBp ramené à GBP) ;
  - fiches sans secteur ou `unavailable` exclues ;
  - secteur sans valeur retenue absent ;
  - poids `null` si le dénominateur est nul.

  Vérifier aussi que `tests/test_summary.py` passe toujours.
- [x] 1.2 Extraire de `list_stocks` le préambule commun en dépendances FastAPI :
  - validation du marché et de l'indice, et 404 ;
  - `ensure_fresh` et liste complète ;
  - paramètres de filtre.

  Ajouter `SectorStatsOut` et `IndexSectorsOut` à `models.py`, puis l'endpoint `GET /api/markets/{market}/indices/{index}/sectors`. Vérifier par des tests `TestClient` :
  - « Indice complet » ;
  - « Indice inconnu » (404) ;
  - « Filtre de consensus » ;
  - 422 pour `consensus=achat` ;
  - `refreshing` présent.

  Vérifier aussi que toute la suite `pytest` passe, tests de `list_stocks` compris, sans changement.
- [x] 1.3 Documenter l'endpoint dans `backend/README.md`. Vérifier, serveur lancé, qu'un exemple `curl` documenté renvoie les secteurs du S&P 100.

## 2. Frontend : onglets

- [x] 2.1 Ajouter à `router.ts` la route `sectors` (`/secteurs`) et le helper `isIndexTab`. Vérifier par des tests de `parseRoute` :
  - `/secteurs` et `/secteurs/` ;
  - un chemin inconnu, qui donne toujours `table` ;
  - les tests existants du routeur passent toujours.
- [x] 2.2 Créer `TabNav` (`<nav>`, liens, `aria-current="page"`) et ses styles. Dans `App` :
  - afficher les zones dans l'ordre synthèse, onglets, filtres, contenu ;
  - garder `useIndexStocks` actif sur tous les onglets d'indice ;
  - mémoriser `lastTabPath` ;
  - faire suivre `lastTabPath` aux changements de marché et d'indice.

  Vérifier par des tests :
  - « Ouverture de l'application » et « Changement d'onglet » ;
  - « Rechargement » (rendu initial sur `/secteurs`) ;
  - « Bouton retour du navigateur » (`popstate`) ;
  - « Passage d'un onglet à l'autre » (synthèse inchangée) ;
  - « Aller-retour entre onglets » (tri, pages et filtres conservés) ;
  - « Indice changé depuis Secteurs ».
- [x] 2.3 Passer `backTo={lastTabPath}` à `StockPage` à la place du `/` codé en dur. Vérifier par des tests :
  - « Retour après consultation » et « Retour après ouverture directe » (non-régression) ;
  - « Retour vers un autre onglet » (page ouverte après `/secteurs`) ;
  - « Changement d'indice depuis la page ».

## 3. Frontend : onglet Secteurs

- [x] 3.1 Ajouter à `api.ts` les types `SectorStats` et `IndexSectors`, ainsi que `fetchIndexSectors`, qui envoie les filtres comme `fetchIndexStocks`. Créer `useIndexSectors(market, index, filters)`. Vérifier par des tests avec faux timers :
  - interrogation tant que `refreshing` vaut `true`, puis arrêt ;
  - arrêt au démontage, quand on quitte l'onglet ;
  - réponse obsolète ignorée après un changement de filtre ;
  - les filtres sont portés par chaque requête.
- [x] 3.2 Réduire la prop de `HeaderCell` à l'identifiant et à l'aide de la colonne, puis l'adapter dans `StocksTable`. Vérifier que les tests de `HeaderCell` et de `StocksTable` passent sans changement de comportement.
- [x] 3.3 Créer `SectorsTable` :
  - les 9 colonnes, avec leurs formats, leurs crans et la pastille de consensus ;
  - le tri local, par défaut sur le poids décroissant, les valeurs absentes en fin de tableau ;
  - les infobulles de méthode ;
  - les états vides.

  Ajouter les aides des colonnes dans `help.ts`. Vérifier par des tests de composant :
  - « Ligne d'un secteur » et « Moyenne inconnue » ;
  - « Tri par défaut » et « Tri par PER » ;
  - « Infobulle du poids » ;
  - « Filtres trop restrictifs » ;
  - l'état « Secteurs en cours de chargement ».
- [x] 3.4 Faire de chaque nom de secteur un lien vers le Dashboard, qui remplace la sélection de secteur. Vérifier par le test du scénario « Clic sur un secteur » (secteur Energy coché, consensus Buy conservé). Vérifier aussi le scénario « Filtre dans l'onglet Secteurs » : la requête porte `consensus=buy`.

## 4. Vérification et documentation

- [x] 4.1 Vérifier que `npm test`, `npm run lint`, `npm run build` et `pytest` passent.
- [x] 4.2 Vérifier dans le navigateur, à 1 440 px, sur le S&P 100 et le FTSE 100, avec des captures :
  - le rendu des onglets, au survol, au focus et pour l'onglet courant ;
  - le tableau des secteurs sans défilement horizontal ;
  - l'aller-retour entre une valeur et un onglet ;
  - le bouton retour du navigateur.
- [x] 4.3 Mettre à jour la documentation :
  - DESIGN.md : écran de référence (zones synthèse, onglets, filtres, contenu), rendu des onglets, tableau des secteurs ;
  - PLAN.md : endpoint des secteurs et feuille de route.

  Vérifier que les colonnes et les règles citées correspondent à la spec `sector-overview`.

## Workflow follow-up

- Archiver `add-search-filters` avant ce change : son delta `index-filters` modifie une exigence que `add-search-filters` crée.
