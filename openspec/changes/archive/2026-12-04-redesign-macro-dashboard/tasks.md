# Tasks

## 1. Données : nouvelles séries et valorisation (backend)

- [x] 1.1 Ajouter `xlrd` aux dépendances du backend (`pyproject.toml`) et vérifier que `pip install -e .` l'installe dans le venv.
- [x] 1.2 Créer `source_shiller.py` (design, décision 7) : `find_data_url`, `download_page`, `download_file`, `parse_xls`. Ajouter une fixture : un extrait réduit de `ie_data.xls` (en-têtes réels, quelques lignes de 1881, de 2023 et de 2026 dont `2026.1` et des `NA`) et une page d'accueil HTML minimale. Vérifier par `test_source_shiller.py` : lien trouvé et complété en `https:` ; `2026.1` lu comme octobre 2026 ; CAPE, cours et Excess CAPE Yield (en %) extraits ; colonne CAPE absente ou page sans lien → `ShillerFormatError`.
- [x] 1.3 Étendre le catalogue de `macro.py` (spec « Séries de marché », « Indicateurs économiques ») : `us10y3m`, `us10y-real`, `us10y-breakeven` dans les taux, `ig-spread` dans le risque ; `us-sahm` dans la croissance ; groupe « Liquidité » avec `fed-net-liquidity`, `us-m2`, `us-nfci`. `EconomyDef` passe à `fred_ids` et gagne les transformations `net_liquidity`, la fréquence `weekly` et les unités `billions` et `index` (design, décision 9). Vérifier par `test_macro.py` les scénarios « Calcul hebdomadaire » (5 774,1 Md$), « NFCI », « Glissement annuel de M2 » et « Pente 10 ans – 3 mois inversée », et que les indicateurs existants donnent les mêmes valeurs qu'avant.
- [x] 1.4 Ajouter le catalogue de valorisation et `valuation_series` (design, décision 8), avec `ValuationSeriesOut` et `ValuationGroupOut` dans `models.py`. Vérifier par `test_macro.py` les scénarios « Indicateur de Buffett » (252,4 %), « PIB plus récent que les actions », « CAPE très élevé », « Plus haut historique » (centile 100), « Marché en hausse depuis la fin du trimestre » (≈ 268,7 %) et « S&P 500 indisponible » (pas d'estimation).
- [x] 1.5 Adapter `MacroRefresher` et le cache (design, décision 10) : identifiants FRED distincts téléchargés une fois, Shiller après FRED, valorisation en dernier, lignes `kind` = `valuation` dans `macro_series`, `read_macro` qui les relit. Vérifier par `test_refresh.py` : 26 requêtes FRED espacées pour 49 séries, M2 demandé une seule fois ; Shiller au format inattendu → CAPE, Excess CAPE Yield et S&P 500 / M2 `stale`, les autres `ok` ; `refresh macro` affiche « macro : 49 séries réussies, 0 en échec ».
- [x] 1.6 Étendre `GET /api/macro` avec `valuation` (spec « Endpoint macro », « Fraîcheur des données macro »). Vérifier par `test_api_macro.py` : premier appel avec 49 séries `unavailable` ; réponse complète avec 1 groupe de valorisation de 5 indicateurs, 5 groupes de marché (30 séries) et 4 groupes économiques (14 indicateurs).
- [x] 1.7 Documenter les sources, les nouvelles séries et la valorisation dans `backend/README.md` (section Macro). Vérifier que `python -m app.cli refresh macro`, lancé tel qu'écrit, récupère réellement les 49 séries.

## 2. Briques de calcul et de tracé (frontend)

- [x] 2.1 Ajouter `pastCurve(series, 'change1m' | 'change1y')` dans `macroFormat.ts` : niveau passé de chaque maturité (`last − change / 100`), `null` si l'un des deux manque ; et les formats `billions`, `index`, centile et valorisation (design, décision 11). Mettre à jour les types de `api.ts` (`valuation`, nouvelles unités et fréquences). Vérifier par `macroFormat.test.ts` : 10 ans à 4,92 % et +91 pb sur 1 an donnent 4,01 % ; une variation `null` ne donne pas de point ; « 5 774 Md$ », « +24 Md$ », « 97e centile ».
- [x] 2.2 Rendre la taille de `Sparkline` paramétrable (`width`, `height`, valeurs actuelles par défaut), avec un mode qui prend la largeur du conteneur sans déformer le point final, et un repère horizontal optionnel (médiane). Vérifier par `Sparkline.test.tsx` : le rendu par défaut est inchangé, le mode fluide garde un point final circulaire, le repère est tracé en tirets.
- [x] 2.3 Créer `MacroChart` (design, décisions 3 et 4) :
  - abscisses `time` (union des dates, trous alignés) ou `category` ;
  - mode `step` et repères ;
  - réticule au survol et aux flèches, Début et Fin ;
  - infobulle de l'abscisse avec chaque courbe ;
  - « Voir les données » / « Masquer les données » ;
  - note « Non représenté : … » et styles des courbes.

  Vérifier par `MacroChart.test.tsx` : la flèche gauche passe au mois précédent, l'infobulle donne « oct 26 » puis « CPI 3,7 % », le tableau a une ligne par abscisse, une série de moins de 2 points est signalée, et le chemin `step` alterne segments horizontaux et verticaux.

## 3. Tuiles et panneaux (frontend)

- [x] 3.1 Créer la tuile de marché (design, décision 2) : libellé avec l'infobulle actuelle, niveau, variation sur 1 jour, courbe sur 1 an, quatre variations avec leurs périodes, date. Vérifier par test : la tuile du S&P 500 affiche « 7 344,73 », « 30 nov 26 » et sa courbe. La hausse du WTI s'affiche en vert avec « ▲ ». Les variations d'un taux, en pb, et celles du VIX restent sans couleur. Le fond de mouvement fort ne porte que sur la variation sur 1 jour.
- [x] 3.2 Créer la tuile économique : libellé et zone, valeur et période, écart et valeur précédente, valeur d'il y a un an, courbe sur 2 ans. Vérifier par test les scénarios « Tuile du chômage », « Tuile d'un taux directeur » (« depuis le 29 oct 26 », « −25 pb ») et « Tuile de la liquidité nette », le PIB en « T3 26 » et les créations d'emplois en « +165 k ».
- [x] 3.3 Créer la tuile de valorisation (design, décision 2) : valeur et période, estimation à date, jauge de centile, médiane, courbe de tout l'historique avec la médiane. Vérifier par test les scénarios « Tuile du Q de Tobin », « CAPE très élevé » et « Marché en hausse depuis la fin du trimestre », et l'absence de couleur de hausse ou de baisse.
- [x] 3.4 Gérer les états des tuiles : `unavailable` pendant un rafraîchissement (squelettes, jauge comprise), `unavailable` hors rafraîchissement (« — », sans courbe ni jauge), `stale` (valeurs et date). Vérifier par test les deux scénarios de « Séries sans données ».
- [x] 3.5 Ajouter les infobulles des 13 nouvelles séries dans `MACRO_HELP` : pourquoi on les suit, comment les lire (seuil de 0,5 de la règle de Sahm, NFCI négatif = conditions souples, estimation de Buffett et Tobin), calcul et source. Vérifier par test que chaque série de la fixture a une infobulle.
- [x] 3.6 Réécrire `MacroPage.tsx` en sections et en panneaux, selon la grille de la décision 1 :
  - section Valorisation en tête ;
  - courbe des taux dans « Taux américains » (aujourd'hui, 1 mois, 1 an, avec la note en micro) ;
  - graphique de l'inflation avec « Cible 2 % » ;
  - graphique des taux directeurs en marches ;
  - « Interpréter le régime macro » et la mention des sources (qui cite Robert Shiller) conservés.

  Retirer `MacroTable` et les listes de colonnes devenues inutiles. Réécrire la fixture `__fixtures__/macro.json` avec les 49 séries. Vérifier par `MacroPage.test.tsx`, réécrit :
  - les 1, 5 puis 4 panneaux dans l'ordre, avec 5, 30 et 14 tuiles, et l'ordre des tuiles de « Devises et crypto » ;
  - aucun tableau hors « Voir les données » ;
  - le HICP indisponible donne « Non représenté : HICP » ;
  - la mention des sources est sous le dernier panneau ;
  - les infobulles des séries s'ouvrent au focus.
- [x] 3.7 Adapter `app.css` :
  - grille de 12 colonnes et largeurs des panneaux ;
  - grille des tuiles en `minmax(160px, 1fr)` ;
  - chiffre de tuile à 22 px ;
  - jauge de centile ;
  - styles des courbes ;
  - points de rupture à 1 100 et 640 px.

  Retirer les règles `macro-table` devenues inutiles. Vérifier `npm run lint` et `npm run build`, puis contrôler à l'œil, avec `.\start.ps1`, la page à 1 440, 1 000 et 600 px.
- [x] 3.8 Mettre à jour la section Macro de `DESIGN.md` : grille des panneaux, anatomie des trois tuiles, jauge de centile, chiffre de tuile (22 px), styles des trois graphiques, états. Vérifier que les jetons cités existent dans `tokens.css`.
- [x] 3.9 Réduire l'onglet aux sept cartes demandées, sur toute la hauteur de l'écran, avec un ton par carte (design, décision 12). Mettre à jour la spec, `DESIGN.md`, les tests (`MacroPage`, `MacroTiles`, `MacroChart`) et `MACRO_HELP` (aide des seules cartes affichées). Vérifier `npm test`, `npm run lint`, `npm run build` et le rendu à 1 440 × 900, 1 000 et 600 px.

## 4. Intégration

- [x] 4.1 Mettre à jour la ligne Macro de `PLAN.md`, puis exécuter `openspec validate redesign-macro-dashboard --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.
- [x] 4.2 Essai réel avec `.\start.ps1` sur `/macro`. Vérifier :
  - que les valeurs des cartes correspondent à celles de `GET /api/macro`, et que leur ton suit les seuils de la spec ;
  - que le CAPE et l'indicateur de Buffett sont cohérents avec les valeurs publiées (fichier de Shiller, FRED) ;
  - que la courbe des taux d'il y a 1 an est cohérente avec les variations sur 1 an ;
  - que le réticule répond au clavier ;
  - que les sept cartes tiennent sans défilement à 1 440 × 900 px, et sans défilement horizontal à 1 000 px.

## Workflow follow-up

- Archiver le change après l'essai réel et la revue.
