# Tasks

## 1. Backend : filtrage

- [x] 1.1 Rendre public `text_key` dans `sorting.py`, puis créer `app/filtering.py` (fonctions pures) :
  - `filter_stocks(stocks, q, sectors, labels, positive_upside)` ;
  - `index_sectors(stocks)`.

  Vérifier par des tests unitaires (`tests/test_filtering.py`) :
  - recherche sur le nom, sur le ticker, sans casse, sans accents, et avec des espaces autour ;
  - `q` vide équivaut à aucun filtre ;
  - deux secteurs (OU), et un secteur inconnu, qui donne une liste vide ;
  - deux étiquettes de consensus (OU) ;
  - potentiel positif, avec un `upsidePct` à 0 et à `null` exclus ;
  - combinaison secteur et consensus (ET) ;
  - `index_sectors` : secteurs triés par nom, décomptes, et fiches sans secteur exclues.

  Vérifier aussi que `tests/test_sorting.py` passe toujours.
- [x] 1.2 Ajouter `SectorOut`, `matchCount` et `sectors` à `IndexStocksOut`. Ajouter à `list_stocks` les paramètres `q` (au plus 100 caractères), `sector` et `consensus` (répétables) et `positiveUpside`. Les métadonnées se calculent avant le filtre, le tri et la découpe après. Vérifier par des tests `TestClient` :
  - « Filtre sur tout l'indice » ;
  - « Avec filtre » (`matchCount`, `total` et nombre de fiches) ;
  - « Sans filtre » (`matchCount` = `total`) ;
  - « Pagination d'une liste filtrée » ;
  - « Synthèse avec un filtre » (`summary`, `okCount` et `lastCloseDate` inchangés) ;
  - « Secteur inconnu » (200) ;
  - 422 pour `consensus=achat` et pour un `q` de 101 caractères ;
  - `sectors` vide au démarrage à froid.

  Vérifier aussi que toute la suite `pytest` passe.
- [x] 1.3 Mettre à jour `backend/README.md` : paramètres de filtre, `matchCount` et `sectors`. Vérifier, serveur lancé, qu'un exemple `curl` documenté avec `sector=` et `consensus=` renvoie des fiches conformes.

## 2. Frontend : contrat et chargement filtré

- [x] 2.1 Ajouter à `api.ts` le type `Filters`, `matchCount` et `sectors`. `fetchIndexStocks` envoie `q`, `sector`, `consensus` et `positiveUpside` (paramètres omis quand ils sont vides ou faux). Régénérer les fixtures `src/__fixtures__/` depuis l'API. Vérifier :
  - par le test « clés du contrat » sur les nouvelles fixtures ;
  - par un test d'URL, qui contrôle les paramètres répétés et l'omission des filtres vides.
- [x] 2.2 Faire évoluer `useIndexStocks` pour qu'il prenne `filters` :
  - la clé de page inclut une sérialisation stable des filtres ;
  - l'effet dépend de cette clé ;
  - les données sont gardées au changement de filtre et vidées au changement d'indice.

  Vérifier par des tests avec faux timers :
  - « Modification d'un filtre » (retour à `limit=20`) ;
  - « Chargement en cours » (les requêtes périodiques portent `sector=Energy`) ;
  - une réponse obsolète après un changement de filtre est ignorée ;
  - deux rendus avec des filtres égaux mais des objets différents n'envoient qu'une requête ;
  - les tests existants du hook passent toujours.

## 3. Frontend : barre de filtres

- [x] 3.1 Créer `FilterBar` :
  - champ de recherche avec debounce de 300 ms et touche Échap ;
  - pastilles de consensus (`aria-pressed`, style `.cons-pill` une fois sélectionnées) ;
  - bascule « Potentiel positif » ;
  - pastilles de secteur avec décompte, un secteur sélectionné absent gardant un décompte de 0 ;
  - décompte « N valeurs sur total » et bouton « Effacer les filtres ».

  Ajouter les styles dans `app.css`, avec les jetons de `tokens.css`. Vérifier par des tests de composant les scénarios :
  - « Saisie » (faux timers) et « Échap » ;
  - « Sélection de deux pastilles » et « Accessibilité » ;
  - « Activation » ;
  - « Sélection d'un secteur » et « Secteur absent du nouvel indice » ;
  - « Filtre actif » et « Effacement ».
- [x] 3.2 Tenir l'état des filtres dans `App`, puis brancher `FilterBar` entre `SummaryBand` et `StocksTable` et passer `matchCount` à `LoadMore`. Vérifier par des tests :
  - « Changement d'indice » (filtres conservés) ;
  - « Retour depuis une valeur » ;
  - « Liste filtrée » (« 12 sur 12 », pas de bouton).
- [x] 3.3 Afficher l'état vide dans `StocksTable` : une ligne qui couvre toutes les colonnes, avec le message « Aucune valeur ne correspond à ces filtres » et le bouton « Effacer les filtres ». Les en-têtes restent visibles. Vérifier par le test du scénario « Recherche sans résultat ».

## 4. Vérification et documentation

- [x] 4.1 Vérifier que `npm test`, `npm run lint`, `npm run build` et `pytest` passent.
- [x] 4.2 Vérifier dans le navigateur, à 1 440 px, sur le S&P 100 puis le Nikkei 225, avec des captures avant et après :
  - la barre sur deux rangées ;
  - le passage à la ligne des secteurs ;
  - le rendu des pastilles sélectionnées ;
  - le focus clavier ;
  - l'état vide.
- [x] 4.3 Mettre à jour la documentation :
  - DESIGN.md : zone 3 « Filtres » de l'écran de référence et rendu des pastilles de filtre ;
  - PLAN.md : paramètres de l'API et feuille de route, avec l'étape 3 en cours.

  Vérifier que les deux documents citent les mêmes paramètres que la spec `index-filters`.

## 5. Révision : menus déroulants (demande du 30/11/2026)

- [x] 5.1 Créer `FilterMenu` (motif « disclosure » : bouton `aria-expanded`, panneau de cases natives, fermeture à Échap avec retour du focus, au second clic et au clic en dehors) et la fonction pure `menuSummary`. Refaire `FilterBar` sur une seule rangée, avec les menus Secteur, Consensus (libellés en pastille colorée) et Potentiel (« Tous » / « Positif »), un seul menu ouvert à la fois. Remplacer les styles des pastilles de filtre. Vérifier par des tests de composant les scénarios :
  - « Ouverture », « Plusieurs choix sans refermer », « Échap », « Clic en dehors » et « Un seul menu ouvert » ;
  - « Aucun choix », « Un choix » et « Plusieurs choix » ;
  - « Deux consensus cochés » et « Accessibilité » (case cochée) ;
  - « Activation » (Potentiel) ;
  - « Sélection d'un secteur » et « Secteur absent du nouvel indice » ;
  - les tests de recherche et d'effacement passent toujours.

  Adapter `filters.test.tsx` aux menus et vérifier que toute la suite passe.
- [x] 5.2 Vérifier dans le navigateur, à 1 440 px, sur le S&P 100 et le Nikkei 225, avec des captures :
  - la barre sur une rangée ;
  - chaque panneau ouvert, par-dessus le tableau ;
  - le défilement de la liste des secteurs ;
  - les boutons avec une sélection ;
  - le focus clavier dans un panneau.

  Vérifier aussi que `npm run lint` et `npm run build` passent.
- [x] 5.3 Mettre à jour DESIGN.md : zone 3 de l'écran de référence et rendu des menus de filtre, à la place des pastilles. Vérifier que le texte correspond aux exigences « Menus déroulants » et « Résumé de la sélection sur le bouton ».
