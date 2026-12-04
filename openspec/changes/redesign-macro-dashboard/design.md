# Design

> La spec (`specs/macro-dashboard`) a la priorité sur ce document, sur `DESIGN.md`, sur `PLAN.md` et sur les README.

## Context

Voir proposal.md pour la motivation. Ce qui existe :

- **Page** : `MacroPage.tsx` rend deux `MacroTable`, chacun à partir d'une liste de colonnes (`MARKET_COLUMNS`, `ECONOMY_COLUMNS`). `SeriesLabel` porte l'infobulle de chaque série (`MACRO_HELP`, via `useTooltip`). Les valeurs sont formatées par `macroFormat.ts`, et la variation d'un cours passe par `DayChange`. Pendant un rafraîchissement, une série `unavailable` affiche un `skeleton`.
- **Graphiques** :
  - `Sparkline.tsx` trace une courbe de 96 × 24 px sans axe ;
  - `PriceChart.tsx` (page d'une valeur) a déjà le réticule au survol et aux flèches, les graduations (`chart.ts` : `niceTicks`, `paddedDomain`, `monthTicks`) et la vue en tableau repliable ;
  - les visuels du Terminal (`terminal/visuals.tsx`) sont liés au format `ResolvedVisual` et aux formats par champ du Screener, donc mal adaptés aux unités macro.
- **Données** (`GET /api/macro`, aujourd'hui) :
  - une série de marché porte `last` et ses variations `change1d` à `change1y`, en % pour un cours et en pb pour un taux ou un écart, ainsi qu'un `history` d'environ 250 points sur 1 an ;
  - un indicateur porte `last`, `period`, `previous`, `change`, `yearAgo` et un `history` de 24 mois, 8 trimestres ou 24 fins de mois.
  - Les historiques mensuels n'ont pas tous la même longueur : dans la fixture, le CPI en a 23 et le HICP 24.
- **Tests** : `MacroPage.test.tsx` repère les cellules par `tr[data-series]` et les en-têtes de colonnes. Il sera réécrit.
- **Backend** :
  - `macro.py` décrit le catalogue (`MarketDef`, `EconomyDef`) et les calculs purs : niveau et variations d'une série de marché, transformations et comparaisons d'un indicateur, taux directeurs en marches ;
  - `MacroRefresher` (`refresh.py`) récupère les séries Yahoo par appels groupés, puis les séries FRED une à une, espacées d'une seconde, avec `_retry` ; chaque série est écrite dans `macro_series` (une ligne JSON par série, `kind` market ou economy) dès qu'elle est calculée ;
  - un `EconomyDef` n'a qu'un identifiant FRED ; aucun indicateur ne combine aujourd'hui plusieurs séries.
- **Sources vérifiées** (décembre 2026) : FRED sert toutes les nouvelles séries (`DFII10`, `T10YIE`, `T10Y3M`, `BAMLC0A0CM`, `SAHMREALTIME`, `WALCL`, `WTREGEN`, `RRPONTSYD`, `M2SL`, `NFCI`, `NCBEILQ027S`, `TNWMVBSNNCB`, `GDP`) ; les séries ICE (high yield, investment grade) n'y ont que 3 ans d'historique. Le fichier `ie_data.xls` de shillerdata.com va de janvier 1871 au mois dernier (CAPE de novembre 2026 : 39,4) ; son adresse change à chaque publication ; l'ancienne adresse de Yale s'arrête en septembre 2023.

## Goals / Non-Goals

**Goals :**
- Une seule tuile par type de série (marché, économie), sans cas particulier par groupe, sauf la présence d'un graphique dans trois panneaux.
- Un seul composant de graphique pour les trois graphiques, sur le modèle de `PriceChart` : même réticule, mêmes graduations, même vue en tableau.
- Tous les nombres affichés sont calculés côté backend, sauf le niveau passé d'un taux, une soustraction faite dans `macroFormat.ts`, testée à part.
- Les nouvelles séries quotidiennes et les nouveaux indicateurs réutilisent les tuiles et les calculs existants ; seule la valorisation a sa propre tuile et son propre calcul.
- Une série FRED est demandée une fois par rafraîchissement, même si plusieurs indicateurs l'utilisent.

**Non-Goals :**
- Réutiliser les renderers du Terminal : leurs formats par champ et leur `ResolvedVisual` imposeraient un adaptateur plus lourd que le composant lui-même.
- Changer `Sparkline` au-delà d'une taille paramétrable.

## Decisions

### 1. Grille des panneaux

Chaque section est une grille de 12 colonnes, avec 16 px d'écart. Les panneaux suivent l'ordre des groupes, de gauche à droite puis de haut en bas, et les panneaux d'une même rangée partagent sa hauteur.

| Rangée | Valorisation | Marchés | Économie |
| --- | --- | --- | --- |
| 1 | Valorisation des actions (12) : 5 tuiles sur une ligne | Indices actions (12) : 7 tuiles sur une ligne | Croissance et emploi (12) : 5 tuiles sur une ligne |
| 2 | — | Taux américains (12) : courbe des taux à gauche (5 colonnes), 9 tuiles en 3 colonnes à droite | Inflation (6) : graphique, puis 4 tuiles ; Politique monétaire (6) : graphique, puis 2 tuiles |
| 3 | — | Devises et crypto (4) : 5 tuiles en 2 colonnes ; Matières premières (5) : 6 tuiles en 2 colonnes ; Risque (3) : 3 tuiles empilées | Liquidité (12) : 3 tuiles sur une ligne |

À l'intérieur d'un panneau, les tuiles sont dans une grille `repeat(auto-fill, minmax(160px, 1fr))`. Sous 1 100 px, chaque panneau prend les 12 colonnes ; sous 640 px, le graphique des taux passe au-dessus de ses tuiles.

- *Alternative écartée* : placer Risque à côté des indices, en « rangée risk-on / risk-off ». Cela casse l'ordre des groupes que fixe la spec (« Séries de marché ») et que l'API respecte.
- *Alternative écartée* : une grille entièrement automatique. Les panneaux de 2 et de 7 tuiles y deviennent soit trop larges, soit trop hauts.

### 2. Anatomie des tuiles

**Tuile de valorisation**, de haut en bas :
1. le libellé, focalisable, qui porte l'infobulle ;
2. la valeur en chiffre de tuile, et la période en micro à droite (« nov 26 », « T2 26 ») ;
3. l'estimation à date en micro Texte 2, s'il y en a une : « ≈ 268,7 % au 30 nov 26 (estimation) » ;
4. la jauge de centile : une piste de 4 px en Filet sur toute la largeur, un repère de 2 px Texte 1 au centile, un trait fin Texte 3 à 50 ; dessous, en micro, « 97e centile depuis 1881 » à gauche et « Médiane 16,0 » à droite ;
5. la courbe de tout l'historique, sur 40 px de haut, avec la médiane en tirets Texte 3.

La jauge reste neutre : un centile élevé dit « cher face à l'histoire », pas « mauvais ». L'infobulle explique comment lire l'indicateur.

**Tuile de marché**, de haut en bas :
1. le libellé (14 px, graisse 550, Texte 1), focalisable, qui porte l'infobulle actuelle ;
2. le niveau, en chiffre de tuile (22 px, graisse 600, tnum), et la variation sur 1 jour à droite (`DayChange` mis en avant pour un cours, sinon `formatMarketChange`) ;
3. la courbe sur 1 an, sur toute la largeur de la tuile et 32 px de haut ;
4. une rangée de quatre paires empilées (période en micro Texte 3, variation en 12 px), pour 1 sem., 1 mois, YTD et 1 an, colorées selon la règle actuelle ; le fond de mouvement fort reste réservé à la variation sur 1 jour ;
5. la date du niveau, en micro Texte 3.

**Tuile économique** :
1. le libellé et, dessous en micro, la zone ;
2. la valeur en chiffre de tuile, et la période en micro à droite ;
3. la courbe sur 2 ans ;
4. deux paires : « Écart » (l'écart, puis « préc. 4,2 % » en micro) et « Il y a 1 an ».

Une tuile est un `<article>` nommé par le libellé de sa série (`aria-labelledby`) et repéré par `data-series`, pour les tests. Un panneau est une `<section>` nommée par son titre (libellé de groupe).

`Sparkline` accepte `width` et `height`, avec les valeurs actuelles par défaut. Dans une tuile, elle prend la largeur de son conteneur : l'élément `svg` utilise `viewBox`, `preserveAspectRatio="none"` et `vector-effect: non-scaling-stroke`.

### 3. Un composant `MacroChart`

Ses props :
- `x: 'time' | 'category'`, et des séries `{ label, points: { x, value }[], style }` ;
- `references`, pour la cible de 2 % ;
- `step` (taux directeurs) ;
- un `format(value)` pour l'axe, l'infobulle et le tableau ;
- un `label` résumé pour les lecteurs d'écran.

Son fonctionnement :
- **Axe des abscisses** : en mode `time`, c'est l'union triée des dates des séries. Une série sans valeur à une date y a un trou, ce qui aligne le CPI (23 points) et le HICP (24) sur le même mois. En mode `category`, ce sont les maturités dans l'ordre donné.
- **Réticule** : il reprend la logique de `PriceChart`. Au survol, il se cale sur l'abscisse la plus proche ; au focus, les flèches gauche et droite, Début et Fin le déplacent. L'infobulle nomme l'abscisse (« oct 26 » ou « 10 ans »), puis donne chaque courbe et sa valeur.
- **Mode `step`** : chaque segment est un `H` suivi d'un `V`.
- **Vue en tableau** : « Voir les données », une ligne par abscisse et une colonne par courbe, au rendu des tableaux de l'onglet.
- **Notes** : « Non représenté : HICP » quand une série n'a pas au moins 2 points.

Les aides `niceTicks` et `paddedDomain` de `chart.ts` sont réutilisées, ainsi que `monthTicks`, qui est déjà générique sur une liste de dates ISO.

- *Alternative écartée* : trois composants dédiés. Ils dupliqueraient le réticule et la vue en tableau trois fois.

### 4. Styles des courbes

- **Courbe des taux** : trois états d'une même série, sans couleur d'identité :
  - aujourd'hui, en trait de 2 px Texte 1, avec des points de 3 px à chaque maturité ;
  - il y a 1 mois, en 1,5 px Texte 2 ;
  - il y a 1 an, en 1,5 px Texte 3 et en tirets.

  La hiérarchie de gris dit l'ancienneté sans suggérer de jugement.
- **Inflation et taux directeurs** : des courbes de 2 px aux couleurs d'identité, dans l'ordre (`--series-1` à `--series-4`), avec une légende. C'est l'exception que `DESIGN.md` admet déjà pour les graphiques à plusieurs séries.
- **Repère « Cible 2 % »** : en tirets Texte 3, libellé à droite, comme les repères des visuels du Terminal.
- **Grille et graduations** : comme `PriceChart` (grille horizontale 1 px Filet, graduations en 11 px Texte 3 tnum). La hauteur est de 200 px.

### 5. Courbe des taux à une date passée

`pastCurve(series, key)` est ajoutée dans `macroFormat.ts`, avec `key` = `change1m` ou `change1y`. Pour chaque maturité (`us3m`, `us2y`, `us5y`, `us10y`, `us30y`), elle renvoie `last − change / 100`, ou `null` si l'un des deux manque. Le résultat est arrondi à 2 décimales pour l'affichage seulement. La pente `us2s10s` n'est pas une maturité : elle reste une tuile.

### 6. États

- Une tuile `unavailable` pendant un rafraîchissement affiche des `skeleton` à la place de son niveau, de sa courbe et de ses paires. Hors rafraîchissement, elle affiche « — » sans courbe.
- Une tuile `stale` affiche normalement ses valeurs ; sa date dit leur âge.
- Un graphique dont aucune série n'est tracée affiche un squelette de 200 px pendant un rafraîchissement, et sinon la seule note « Données indisponibles ».

### 7. Source Shiller

`source_shiller.py`, seul module qui appelle shillerdata.com, à l'image de `source_fred.py` :
- `find_data_url(html)` : premier `href` qui contient `ie_data.xls`, complété en `https:` s'il commence par `//` ; aucun lien → `ShillerFormatError` ;
- `download_page()` et `download_file(url)` : même user-agent générique que FRED, `ShillerTransientError` sur 429, 5xx et erreur réseau ;
- `parse_xls(content)` (pure, `xlrd`) : feuille `Data` ; les colonnes sont repérées par leurs en-têtes (lignes 5 à 8 concaténées) : `Date`, `P`, `CAPE` (et non `TR CAPE`), `Excess CAPE Yield` ; une colonne absente → `ShillerFormatError`. La date `1871.01` se lit avec deux décimales (`2026.1` est octobre 2026, pas janvier) ; `NA` et vides sont ignorés. Résultat : trois listes d'observations mensuelles datées du 1er du mois. L'Excess CAPE Yield est converti en % (0,0113 → 1,13).

Le fichier fait environ 1,6 Mo : une seule récupération par rafraîchissement, faite après FRED.

- *Alternative écartée* : multpl.com ou une autre page tierce qui recopie le CAPE. Shiller est la source primaire, son fichier donne aussi le cours mensuel et l'Excess CAPE Yield.
- *Alternative écartée* : `pandas.read_excel`, qui exige lui aussi `xlrd` pour un `.xls`, et ajoute une couche inutile.

### 8. Catalogue de valorisation et calculs

Un `ValuationDef` par indicateur : identifiant, libellé, unité (`ratio` ou `percent`), fréquence (`monthly` ou `quarterly`), décimales, termes (`shiller:cape`, `shiller:ecy`, `shiller:price`, `fred:NCBEILQ027S`…) et une fonction de combinaison (identité, ou rapport avec facteur d'échelle : ×100 / 1 000 pour Buffett). Le rapport se fait sur les périodes communes (dates FRED et Shiller au 1er du mois ou du trimestre).

`valuation_series(defn, obs, now, sp500)` (pure) :
- dernière valeur et période, historique complet ;
- médiane sur tout l'historique (`statistics.median`) ;
- centile : `round(100 × #{v < dernière, hors dernière} / (n − 1))` ;
- `since` : première période ;
- estimation (Buffett et Tobin) : fin du trimestre = dernier jour du trimestre qui commence à la période ; `on_or_before` sur l'historique 1 an du S&P 500 en cache, à cette date et à la dernière clôture ; sans l'une des deux, `null`.

Le S&P 500 utilisé est la série de marché déjà rafraîchie dans le même passage (Yahoo passe avant FRED et Shiller) ; s'il est `stale`, son historique en cache sert quand même, et l'estimation est datée de sa dernière clôture.

Nouveau modèle `ValuationSeriesOut` et groupe `ValuationGroupOut` ; `MacroOut` gagne `valuation`. Les lignes de `macro_series` prennent `kind` = `valuation`.

### 9. Indicateurs composés et hebdomadaires

- `EconomyDef` remplace `fred_id` par `fred_ids` (tuple) et une transformation : `level`, `yoy`, `diff`, et `net_liquidity` (décision ci-dessous). Les indicateurs existants gardent un seul identifiant.
- `net_liquidity` aligne `WTREGEN` sur les dates de `WALCL` (même jour, mercredi) et prend `RRPONTSYD` par `on_or_before` ; une date sans compte du Trésor est omise. Résultat en milliards (`unit` = `billions`).
- Fréquence `weekly` : période = date de l'observation, précédente = observation précédente, il y a un an = `on_or_before(date − 364 jours)` (52 semaines : même jour de la semaine, le 28/11/2025 pour le 27/11/2026), historique = observations des 731 derniers jours.
- `unit` gagne `billions` (liquidité) et `index` (NFCI) ; la règle de Sahm est en `points`.

### 10. Rafraîchissement

`_refresh_fred` construit la liste des identifiants FRED distincts (marchés, indicateurs, termes de valorisation) dans l'ordre du catalogue, les télécharge une fois chacun, garde les observations en mémoire pendant le passage, puis calcule chaque série qui en dépend. Une série dont un terme a échoué passe `stale` (ou reste `unavailable`). Shiller est récupéré ensuite ; la valorisation est calculée en dernier. Le compte de la CLI porte sur les 49 séries.

### 11. Formats côté frontend

`macroFormat.ts` gagne : `billions` (« 5 774 Md$ », écart « +24 Md$ »), `index` (deux décimales, écart signé), le centile (« 97e centile »), et les décimales de valorisation par indicateur, envoyées par l'API pour ne pas dupliquer le catalogue.

### 12. Révision du 2026-12-04 : sept cartes plein écran

Après essai, la page en 49 tuiles était trop chargée. L'onglet ne garde que ce qui avait été demandé : CAPE de Shiller, indicateur de Buffett, Q de Tobin, S&P 500 / M2, courbe des taux, VIX et écart high yield. Cette décision remplace les décisions 1, 2 et 4 pour l'affichage, et réduit la décision 3 :
- **Grille** : 4 colonnes × 2 rangées sur la hauteur de l'écran (`100dvh` moins l'en-tête) ; valorisation sur la première rangée, courbe des taux (2 colonnes), VIX et écart high yield sur la seconde. Sous 1 100 px, 2 colonnes à hauteur libre ; sous 640 px, une seule.
- **Cartes** : chiffre à 34 px ; la courbe prend toute la hauteur libre, avec une aire en dégradé. Marché : variation du jour, puis « 1 an » en pied ; la date seulement si la série est `stale`. Valorisation : estimation sur une ligne réservée, jauge en dégradé vert → rouge, centile ; la médiane n'est plus écrite, elle reste en tirets sur la courbe.
- **Ton** : chaque carte prend un cran de connotation (centile pour la valorisation, niveau de stress pour le VIX et l'écart high yield), qui colore chiffre, courbe et liseré ; le neutre est le bleu d'identité.
- **`MacroChart`** ne garde que le mode catégories (courbe des taux) et remplit sa carte : les modes date et marches, les repères et les graphiques d'inflation et de taux directeurs sont retirés, avec la tuile économique.
- **Données** : le backend ne change pas. Les 49 séries restent servies par `GET /api/macro`, pour le Terminal.

## Risks / Trade-offs

- [Le site de Shiller change de structure ou d'hébergeur] → La source est isolée dans un module ; un format inattendu ne fait échouer que les trois indicateurs Shiller, en `stale`, et le journal donne le motif.
- [Buffett et Tobin trimestriels, publiés environ 10 semaines après la fin du trimestre] → L'estimation à date, marquée comme telle, comble l'écart ; la valeur officielle et sa période restent la donnée principale.
- [L'estimation suppose que les actions des sociétés non financières suivent le S&P 500] → Approximation d'usage ; l'infobulle le dit.
- [26 requêtes FRED espacées d'une seconde : le rafraîchissement macro dure une quarantaine de secondes] → Les séries s'affichent au fil de l'eau, comme aujourd'hui.
- [Centiles sur des historiques de longueurs différentes (1881, 1945, 1947, 1959)] → La tuile affiche toujours l'année de départ.

- [Page plus haute qu'avec les tableaux : 36 tuiles et 3 graphiques] → Les tuiles restent compactes, environ 150 px de haut. À 1 440 px, la section Marchés tient en trois rangées de panneaux, et l'économie en deux.
- [Les variations sur 1 sem. à 1 an, réduites en micro, se comparent moins bien d'une série à l'autre que dans une colonne] → Assumé : le tableau de bord sert le repérage. La comparaison fine d'une variation entre séries n'est pas un usage cité ; une vue tableau est hors périmètre.
- [Courbe d'il y a 1 mois ou 1 an approchée : la variation est calculée contre la dernière observation au plus tard à la date de référence, pas à date exacte] → C'est la règle des variations existante. Une note en micro sous la courbe des taux le rappelle : « Niveaux passés déduits des variations sur 1 mois et 1 an ».
- [Sparkline étirée : `preserveAspectRatio="none"` déforme le point final en ellipse] → Le point final est un `circle` rendu hors du groupe étiré, à partir des coordonnées en pixels.
- [Tests réécrits] → Les scénarios de la spec deviennent les cas de test, et la fixture actuelle couvre toutes les séries.

## Migration Plan

Le backend ajoute une liste `valuation` à `GET /api/macro` et des séries aux listes existantes, sans retirer de champ : un ancien frontend continue de lire `markets` et `economy`. `xlrd` est ajouté aux dépendances du backend (`pip install -e .`). Les nouvelles séries sont `unavailable` jusqu'au premier rafraîchissement, que la requête suivante sur données périmées lance d'elle-même (ou `python -m app.cli refresh macro`). Retour arrière : `git revert`, puis vider `macro_series` (l'ancien code ignore les lignes `valuation`, mais ne sait pas relire les unités `billions` et `index`) ; le rafraîchissement suivant la reconstruit. Le bouton « Interpréter le régime macro » et la barre supérieure ne changent pas.
