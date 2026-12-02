# Tasks

## 1. Backend : sources et calculs

- [x] 1.1 Ajouter à `with_retry` (`retry.py`) un paramètre `errors`, qui vaut `RETRYABLE_ERRORS` par défaut. Vérifier par un test qu'une erreur passée dans `errors` est retentée, et que toute la suite `pytest` passe sans autre changement.
- [x] 1.2 Créer `app/source_fred.py` : `download` (urllib, délai de 30 s, user-agent générique, `FredTransientError` sur 429, 5xx, erreur réseau ou délai) et `parse_csv`, pure. Enregistrer en fixtures les CSV réels de `UNRATE`, `CPIAUCSL`, `PAYEMS`, `A191RL1Q225SBEA`, `DFEDTARU` et `DGS2`. Vérifier par des tests :
  - lecture d'une fixture, dans l'ordre chronologique ;
  - valeurs vides et `.` ignorées (« Observation FRED manquante ») ;
  - en-tête seul : liste vide ;
  - code 429 et 503 : `FredTransientError` (serveur HTTP local ou `urlopen` simulé) ; code 404 : une autre erreur, non retentée.
- [x] 1.3 Créer `app/macro.py` avec le catalogue (26 séries de marché, 10 indicateurs, groupes et libellés du design) et les calculs purs des séries de marché : référence au plus tard d'une date, variations 1 j, 1 sem., 1 mois, YTD et 1 an, unités `price` / `index` en % et `rate` / `spread` en pb, historique sur 1 an, et règle des cotations continues. Vérifier par des tests unitaires :
  - catalogue : 23 symboles Yahoo, 13 séries FRED, identifiants uniques, ordre des groupes et des séries conforme aux scénarios de la spec ;
  - « Variation sur un mois », « Variation depuis le 1er janvier », « Taux à 10 ans » (−3 pb) et le niveau de l'écart high yield ;
  - fin de mois (31 mars → février) et 29 février ;
  - référence manquante → `null` ;
  - « Séance en cours » (S&P 500) et barre du jour écartée pour EUR/USD et le Bitcoin.
- [x] 1.4 Ajouter à `macro.py` les calculs des indicateurs économiques : `level`, `yoy` et `diff`, précédent, écart, il y a un an, historique sur 24 mois ou 8 trimestres, et taux directeurs (date du dernier changement, valeur précédente, écart en pb, fin de mois). Vérifier par des tests unitaires :
  - « Glissement annuel du CPI » et « Créations d'emplois » ;
  - « Taux de chômage » et « PIB trimestriel » ;
  - « Baisse des Fed funds » et un taux qui n'a jamais changé ;
  - « Courbe du chômage » (24 valeurs) ;
  - un mois manquant donne `null` sans décaler les autres ;
  - calcul sur les fixtures réelles de la tâche 1.2, avec un résultat plausible (CPI entre −5 % et 15 %).

## 2. Backend : cache, rafraîchissement, API et CLI

- [x] 2.1 Ajouter les modèles `MarketSeriesOut`, `EconomySeriesOut`, les groupes et `MacroOut`, ainsi que la table `macro_series`, `MACRO_KEY`, `write_macro_series` et `read_macro` dans `cache.py`. Vérifier par des tests :
  - aller-retour d'écriture et de lecture d'une série de chaque sorte ;
  - noms JSON `change1d`, `change1w`, `change1m`, `changeYtd`, `change1y`, `yearAgo` et `previousPeriod` ;
  - table créée sur une base existante sans la table.
- [x] 2.2 Créer `MacroRefresher` dans `refresh.py` : Yahoo groupé, puis FRED une série à la fois avec 1 s de pause, nouvelles tentatives, écriture série par série, `stale` en cas d'échec, fraîcheur mise à jour seulement si une série est `ok`. Tous les appels réseau sont injectés. Vérifier par des tests :
  - « Nombre de requêtes Yahoo » (au plus 3) ;
  - « Requêtes FRED espacées » (13 appels séquentiels, `sleep(1)` entre deux) ;
  - « Série FRED en échec » et « Réseau coupé » ;
  - échec de la cotation Yahoo : les séries FRED sont quand même écrites ;
  - un seul rafraîchissement à la fois ;
  - séries visibles dans le cache avant la fin du rafraîchissement.
- [x] 2.3 Ajouter `ensure_macro_fresh()` et `GET /api/macro` à `main.py`, et `refresh macro` à `cli.py`. Vérifier par des tests `TestClient` :
  - « Premier appel » (36 séries `unavailable`, `refreshing` = `true`, réponse immédiate) ;
  - « Données fraîches » ;
  - « Réponse complète » (5 + 3 groupes, 26 + 10 séries) ;
  - « Commande manuelle » (CLI).

  Enregistrer une fixture de réponse `macro.json` pour le front. Vérifier aussi que toute la suite `pytest` passe.
- [x] 2.4 Documenter l'endpoint, la commande et les deux sources dans `backend/README.md`. Vérifier en conditions réelles, avec `python -m app.cli refresh macro` :
  - 36 séries réussies ;
  - durée inférieure à 60 s ;
  - taux Yahoo entre 0 et 20 % et cohérents avec le taux à 2 ans de FRED ;
  - aucune coupure de FRED.

  Si FRED coupe, ajuster la pause et le user-agent, et reporter le réglage retenu dans le design.

## 3. Frontend : onglet, navigation et barre supérieure

- [x] 3.1 Ajouter la route `macro` (`/macro`), l'onglet « Macro » en dernier dans `TABS`, l'exclure de `isIndexTab`, et dans `App` :
  - suspendre `useIndexStocks` sur Macro ;
  - ramener au Dashboard depuis `/macro` lors d'un changement d'indice ;
  - libellé « Macro » pour le lien de retour.

  Vérifier par des tests :
  - « Ouverture de l'application » (cinq onglets) et « Ouverture directe de Macro » ;
  - « Onglet Macro » (zones) et « Aller-retour par Macro » ;
  - « Onglet Macro » de la navigation (sélecteurs masqués, Nikkei 225 retrouvé sur Secteurs) ;
  - les tests d'onglets et de routes existants passent toujours.
- [x] 3.2 Ajouter les types et `fetchMacro` à `api.ts`, créer `useMacro`, et la prop `macro` de `TopBar`. Vérifier par des tests avec faux timers :
  - interrogation toutes les 2,5 s pendant un rafraîchissement, puis arrêt (« Fin du rafraîchissement ») ;
  - arrêt quand on quitte l'onglet ;
  - réponse obsolète ignorée ;
  - « Fraîcheur des données macro » et « Rafraîchissement macro en cours » dans la barre ;
  - message d'erreur et « Réessayer » si l'API ne répond pas.

## 4. Frontend : tableaux de l'onglet Macro

- [x] 4.1 Créer `macroFormat.ts` (niveaux, variations, écarts, périodes) selon le design. Vérifier par des tests unitaires :
  - EUR/USD « 1,0921 », S&P 500 « 7 344,73 », taux « 4,92 % » et écart « 368 pb » ;
  - « −3 pb » et « +7,0 % » ;
  - « +165 k » et « −0,1 pt » ;
  - « oct 26 », « T3 26 » et « depuis le 29 oct 26 » ;
  - `null` → « — ».
- [x] 4.2 Créer `Sparkline` (SVG neutre, point final, `aria-label`). Vérifier par des tests : tracé de N points, historique de moins de 2 points sans tracé, libellé « Tendance sur 1 an : de X à Y ».
- [x] 4.3 Créer `MarketsTable`, `EconomyTable` et `MacroPage` : un tableau par section, une ligne d'en-tête par groupe, infobulles des colonnes et des séries, skeleton et « — », mention des sources. Ajouter `MACRO_HELP` à `help.ts`. Vérifier par des tests de composant, sur la fixture `macro.json` :
  - « Ouverture de l'onglet » (groupes et colonnes dans l'ordre) ;
  - « Hausse du pétrole » (vert, ▲) et « Hausse du VIX » (sans couleur) ;
  - « Infobulle de la pente » au clavier ;
  - « Premier chargement » (Yahoo rempli, FRED en chargement) ;
  - « Pied de l'onglet » ;
  - chaque identifiant de la fixture a son aide dans `MACRO_HELP`.
- [x] 4.4 Ajouter les styles dans `app.css` (jetons de `tokens.css`), puis la sous-section « Macro » et la liste des onglets dans DESIGN.md. Vérifier visuellement, en capture à 1 440 px, l'écran contre DESIGN.md : alignement des colonnes entre groupes, contrastes, courbes lisibles, aucune couleur vive hors variations de cours. Vérifier aussi que `npm run build`, `npm test` et le linter passent.

## 5. Intégration

- [x] 5.1 Mettre à jour PLAN.md : architecture (deuxième source FRED), endpoint `GET /api/macro`, commande `refresh macro`, et ligne de feuille de route `add-macro-dashboard`. Vérifier, API et front lancés, le parcours complet :
  - ouverture de `/macro` sur un cache vide : remplissage progressif, puis arrêt de l'interrogation ;
  - rechargement de la page ;
  - retour au Dashboard avec l'indice conservé.
- [x] 5.2 Lancer `openspec validate add-macro-dashboard --strict`, la suite `pytest` complète et la suite front complète. Vérifier que tout passe.

## Workflow follow-up

- Archiver le change (`openspec archive add-macro-dashboard`) après relecture, puis vérifier que `openspec/specs/macro-dashboard/spec.md` a sa section Purpose et que `index-tabs` et `index-navigation` sont à jour.
