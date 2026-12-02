# Tasks

## 1. Backend : catalogue, évaluation et endpoint

- [x] 1.1 Ajouter à `cache.py` les lectures groupées `read_all_snapshots()` et `read_all_details()`. Vérifier par des tests de cache qu'elles renvoient toutes les fiches de tous les marchés en une requête chacune.
- [x] 1.2 Créer `app/screener.py` (fonctions pures) : `CATALOG`, champs de liste, `screener_rows` (fusion des deux couches), `evaluate` à trois états, filtrage `all` / `any`, `missingData` et tri. Vérifier par des tests unitaires :
  - « Indicateur de la couche légère » et « Indicateur de la couche approfondie » ;
  - « Deux marchés » et « Valeur de deux indices » ;
  - « Plage de PER » (bornes incluses) ;
  - « Toutes les conditions » et « Au moins une condition » ;
  - « ROE inconnu » (`missingData`) ;
  - « Valeur sans fiche approfondie » ;
  - PER, rendement et score tirés de la couche légère ;
  - tri avec valeurs absentes en fin de liste.
- [x] 1.3 Ajouter les modèles `ScreenerQuery` (union discriminée, validateurs) et `ScreenerOut`, ainsi que `POST /api/screener`, qui appelle `ensure_universe_fresh`. Vérifier par des tests `TestClient` :
  - « Requête vide » ;
  - « Bornes inversées » et « Indicateur inconnu » (422) ;
  - 422 pour un marché inconnu, 21 critères et `limit=0` ;
  - « Plus fortes capitalisations » (tri par `marketCapEur` sur les trois marchés).

  Enregistrer une fixture de réponse pour le front. Vérifier aussi que toute la suite `pytest` passe.
- [x] 1.4 Documenter l'endpoint dans `backend/README.md`. Vérifier, serveur lancé, qu'un exemple `curl` documenté (PER ≤ 15 et ROE ≥ 15 % sur l'Europe et l'Asie) renvoie des valeurs cohérentes.

## 2. Frontend : onglet, barre supérieure et retour

- [x] 2.1 Ajouter la route `screener` (`/screener`), réordonner `TABS` (Dashboard, Screener, Secteurs, Calendrier corporate), et séparer `isTab` de `isIndexTab`. Dans `App` :
  - masquer la synthèse et la barre de filtres sur le Screener ;
  - suspendre `useIndexStocks` sur le Screener ;
  - passer `universe` à `TopBar`, qui masque les sélecteurs et affiche la fraîcheur de l'univers.

  Vérifier par des tests :
  - « Ouverture de l'application » (quatre onglets) et « Ouverture directe du Screener » ;
  - « Onglet Screener » (zones, et sélecteurs masqués puis FTSE 100 retrouvé) ;
  - « Fraîcheur de l'univers » ;
  - les tests d'onglets existants passent toujours.
- [x] 2.2 Faire afficher à `StockPage` « ← Screener » quand on vient du Screener. Vérifier par les tests des scénarios « Retour au Screener » et « Aller-retour avec une valeur » (critères et tri conservés).

## 3. Frontend : Screener

- [x] 3.1 Ajouter `postJson`, les types du Screener et `fetchScreener` à `api.ts`, puis créer `useScreener`. Vérifier par des tests avec faux timers :
  - retour à 20 lignes quand les critères changent ;
  - interrogation pendant un rafraîchissement de l'univers (« Premier chargement de l'univers »), puis arrêt ;
  - réponse obsolète ignorée ;
  - arrêt quand on quitte l'onglet.
- [x] 3.2 Créer `screenerCatalog.ts` (libellés, familles, unités, décimales, crans) et les aides dans `help.ts`. Vérifier par des tests :
  - que les identifiants correspondent exactement à ceux de la fixture serveur ;
  - que chaque indicateur a une aide.
- [x] 3.3 Créer `parseCap` et `parseBound` dans `format.ts`, puis `toCriteria(drafts)` (unités, virgule, erreurs par ligne), `CriteriaBuilder` et `CriterionRow`, avec la valeur comprise affichée sous le champ de capitalisation. Vérifier par des tests unitaires :
  - « Milliers de milliards », « Milliards avec unité », « Millions », « Séparateur de milliers » et « Saisie illisible » ;
  - « Pourcentage avec signe » ;
  - nombre sans unité lu en milliards ;
  - casse et « € » indifférents ;
  - « billion » écrit en toutes lettres refusé.

  Vérifier par des tests de composant :
  - « Ajout d'un critère » ;
  - « Bascule en Au moins une » ;
  - « Capitalisation en milliards d'euros » ;
  - « Bornes inversées à la saisie » ;
  - débounce de 300 ms ;
  - retrait d'un critère et « Réinitialiser » ;
  - critère de liste au menu à cases.
- [x] 3.4 Créer `ScreenerTable` et `ScreenerPage` : en-tête, couverture, note des euros, décompte, tableau, « Afficher 20 de plus ». Ajouter les styles à `app.css`. Vérifier par des tests :
  - « Ouverture de l'onglet » ;
  - « Colonne d'un critère » et « Tri par une colonne » ;
  - « Note de conversion » ;
  - « Critère sur une donnée approfondie » (décomptes) ;
  - formats et crans repris du Dashboard ;
  - lien vers la page de la valeur.

## 4. Vérification et documentation

- [x] 4.1 Vérifier que `npm test`, `npm run lint`, `npm run build` et `pytest` passent.
- [x] 4.2 Vérifier dans le navigateur, à 1 440 px, avec des captures :
  - le constructeur avec 0, 1 et 5 critères ;
  - un critère de liste ;
  - une erreur de saisie ;
  - le tableau avec colonnes de critères et défilement horizontal ;
  - la note des euros ;
  - la couverture ;
  - la barre supérieure du Screener ;
  - l'aller-retour avec une valeur ;
  - le focus clavier dans le constructeur.
- [x] 4.3 Mettre à jour la documentation :
  - DESIGN.md : onglet Screener, constructeur, tableau, note des euros, ordre des onglets ;
  - PLAN.md : endpoint et feuille de route.

  Vérifier la cohérence avec la spec `stock-screener`.

## Workflow follow-up

- Archiver, dans cet ordre, `add-corporate-calendar`, `compact-market-cap`, `add-universe-refresh` et `add-deep-data-trickle` avant ce change (`compact-market-cap` fournit `formatCap`) : ses deltas modifient des exigences mises à jour par le calendrier, et il dépend des deux couches de données.
