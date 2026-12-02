# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation. Ce change s'appuie sur ce qui existe :
- **Accès à Yahoo** (`source_yahoo.py`) :
  - `fetch_quotes` fait la cotation groupée ;
  - `fetch_sparks` récupère les historiques par paquets de 20, et `parse_spark` les lit ;
  - `completed_sessions` écarte la barre d'une séance en cours ;
  - `with_retry` (`retry.py`) gère les nouvelles tentatives, mais seulement sur les erreurs de Yahoo.
- **`UniverseRefresher`** (`refresh.py`) : rafraîchissement en arrière-plan avec son propre verrou, fraîcheur rangée dans `market_refresh` sous une clé dédiée, lecture via `ensure_universe_fresh()`.
- **Front** :
  - le Screener a établi le modèle d'un onglet sans indice : `isTab` / `isIndexTab`, `useIndexStocks` suspendu hors des onglets d'un indice, `TopBar` qui masque les sélecteurs (prop `universe`), et `indexTabPath` qui ramène au Dashboard ;
  - les hooks `useScreener` et `useIndexSectors` donnent le modèle d'interrogation pendant un rafraîchissement ;
  - `DayChange` rend une variation de cours : flèche, couleur, 1 décimale, fond pour un mouvement fort.

Constats faits le 01/12/2026, pendant la préparation :
- **Yahoo** : les 23 symboles retenus répondent à la cotation groupée et aux historiques groupés (environ 250 séances sur 1 an). Le taux à 10 ans `^TNX` est coté en % (4,923), et non plus ×10 comme autrefois.
- **FRED** : `https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SÉRIE>` répond sans clé. Le fichier a pour en-tête `observation_date,<SÉRIE>`, et une valeur vide les jours fériés.
  - Une rafale de 14 requêtes, avec un user-agent imitant un navigateur, a été coupée (connexion réinitialisée).
  - Des requêtes une à une, avec le client par défaut, sont toutes passées.
  - Le paramètre `cosd` (date de début) a renvoyé un fichier vide pour certaines séries mensuelles : on ne l'utilise pas.
- **Séries FRED écartées** : le chômage de la zone euro (`LRHUTTTTEZM156S`) n'est plus mis à jour depuis janvier 2023.

## Goals / Non-Goals

**Goals :**
- Un catalogue unique côté serveur : identifiants, libellés, groupes, sources, unités et transformations. Le front affiche ce que l'API lui donne, et ne garde que les aides des infobulles et les règles de format.
- Des calculs purs et testés : variations, transformations économiques, taux directeurs.
- Ménager les deux sources : appels groupés pour Yahoo, requêtes espacées pour FRED.
- L'affichage progressif : chaque série est visible dès qu'elle est récupérée.

**Non-Goals :**
- Pas de stockage des observations brutes : on stocke les séries calculées, prêtes à servir.
- Pas de compression HTTP ni de sous-échantillonnage des courbes : la réponse pèse environ 200 Ko, en local.
- Pas de factorisation des deux rafraîchisseurs de fond (univers et macro) : le verrou est recopié, il pourra être mis en commun plus tard.

## Decisions

### Catalogue (`app/macro.py`)

Deux listes ordonnées de définitions figées (`dataclass(frozen=True)`).

**Séries de marché** : `id`, `label`, `group`, `source`, `symbol`, `unit` et `continuous`. L'unité vaut :
- `price` : cours ; variations en % ; colorées ;
- `index` : le VIX ; variations en % ; non colorées ;
- `rate` : taux ; niveau en %, variations en pb ;
- `spread` : écart de taux ; niveau et variations en pb.

| Groupe | id | Libellé | Source | Symbole | Unité |
|---|---|---|---|---|---|
| `equities` Indices actions | `sp500` | S&P 500 | Yahoo | `^GSPC` | price |
| | `nasdaq100` | Nasdaq 100 | Yahoo | `^NDX` | price |
| | `eurostoxx50` | Euro Stoxx 50 | Yahoo | `^STOXX50E` | price |
| | `cac40` | CAC 40 | Yahoo | `^FCHI` | price |
| | `dax` | DAX | Yahoo | `^GDAXI` | price |
| | `ftse100` | FTSE 100 | Yahoo | `^FTSE` | price |
| | `nikkei225` | Nikkei 225 | Yahoo | `^N225` | price |
| `rates` Taux américains | `us3m` | 3 mois | Yahoo | `^IRX` | rate |
| | `us2y` | 2 ans | FRED | `DGS2` | rate |
| | `us5y` | 5 ans | Yahoo | `^FVX` | rate |
| | `us10y` | 10 ans | Yahoo | `^TNX` | rate |
| | `us30y` | 30 ans | Yahoo | `^TYX` | rate |
| | `us2s10s` | Pente 10 ans – 2 ans | FRED | `T10Y2Y` | spread |
| `fx` Devises et crypto | `dxy` | Dollar Index | Yahoo | `DX-Y.NYB` | price |
| | `eurusd` | EUR/USD | Yahoo | `EURUSD=X` | price, continu |
| | `gbpusd` | GBP/USD | Yahoo | `GBPUSD=X` | price, continu |
| | `usdjpy` | USD/JPY | Yahoo | `USDJPY=X` | price, continu |
| | `bitcoin` | Bitcoin | Yahoo | `BTC-USD` | price, continu |
| `commodities` Matières premières | `wti` | Pétrole WTI | Yahoo | `CL=F` | price |
| | `brent` | Pétrole Brent | Yahoo | `BZ=F` | price |
| | `natgas` | Gaz naturel | Yahoo | `NG=F` | price |
| | `gold` | Or | Yahoo | `GC=F` | price |
| | `silver` | Argent | Yahoo | `SI=F` | price |
| | `copper` | Cuivre | Yahoo | `HG=F` | price |
| `risk` Risque | `vix` | VIX | Yahoo | `^VIX` | index |
| | `hy-spread` | Écart high yield US | FRED | `BAMLH0A0HYM2` | spread |

**Indicateurs économiques** : `id`, `label`, `group`, `zone`, `fred_id`, `frequency`, `transform` et `unit`.

| Groupe | id | Libellé | Zone | FRED | Fréquence | Transformation | Unité |
|---|---|---|---|---|---|---|---|
| `growth` Croissance et emploi | `us-gdp` | PIB réel (T/T annualisé) | `us` | `A191RL1Q225SBEA` | quarterly | level | percent |
| | `us-payrolls` | Créations d'emplois | `us` | `PAYEMS` | monthly | diff | thousands |
| | `us-unemployment` | Taux de chômage | `us` | `UNRATE` | monthly | level | percent |
| | `us-sentiment` | Confiance des consommateurs (Michigan) | `us` | `UMCSENT` | monthly | level | points |
| `inflation` Inflation | `us-cpi` | CPI | `us` | `CPIAUCSL` | monthly | yoy | percent |
| | `us-core-cpi` | CPI sous-jacent | `us` | `CPILFESL` | monthly | yoy | percent |
| | `us-core-pce` | PCE sous-jacent | `us` | `PCEPILFE` | monthly | yoy | percent |
| | `ea-hicp` | HICP | `ea` | `CP0000EZ19M086NEST` | monthly | yoy | percent |
| `policy` Politique monétaire | `fed-funds` | Fed funds (borne haute) | `us` | `DFEDTARU` | policy | level | percent |
| | `ecb-deposit` | Taux de dépôt BCE | `ea` | `ECBDFR` | policy | level | percent |

Au total : 23 séries Yahoo et 13 séries FRED.

**Pourquoi un catalogue serveur et des aides côté front** : les libellés et l'ordre font partie du contrat de l'API (spec « Endpoint macro »). Les aides restent dans `help.ts`, comme toutes les infobulles du projet. Un test vérifie que chaque identifiant de la fixture serveur a son aide.

### Accès à FRED (`app/source_fred.py`)

C'est le seul module qui parle à FRED, comme `source_yahoo.py` pour Yahoo.
- **`download(series_id) -> str`** : `urllib.request`, délai de 30 s, user-agent générique (`fundamentals-macro/1.0`). On n'imite pas un navigateur : c'est ce qui a été coupé pendant les essais. Une erreur HTTP 429 ou 5xx, une erreur réseau ou un délai dépassé lèvent `FredTransientError`.
- **`parse_csv(text) -> list[tuple[date, float]]`** : fonction pure. Elle saute l'en-tête et ignore les valeurs vides ou `.` (ancien marqueur FRED de valeur manquante). Les observations sont rendues dans l'ordre chronologique.
- **Pas de `cosd`** : on télécharge la série complète. La plus longue, `DGS2` (quotidienne depuis 1976), pèse environ 250 Ko.

**Nouvelles tentatives** : `with_retry` gagne un paramètre `errors`, qui vaut `RETRYABLE_ERRORS` par défaut. Les appels Yahoo existants ne changent pas. Le rafraîchissement macro passe `(FredTransientError,)` pour FRED.

**Alternative écartée** : l'API officielle `api.stlouisfed.org`. Elle exige une clé, donc une inscription et un secret à gérer, pour un volume d'une quinzaine de requêtes par jour.

### Récupération Yahoo

- **Requêtes** : `fetch_quotes(symboles)` (1 requête), puis `fetch_sparks(symboles, range="2y")` (2 requêtes de 20 et 3 symboles), via `with_retry`.
- **Pourquoi la cotation** : elle donne `exchangeTimezoneName`, dont `completed_sessions` a besoin. `parse_spark` ne garde pas le fuseau, et on ne modifie pas cette fonction partagée avec l'univers.
- **Pourquoi `2y`** : la variation sur 1 an exige une observation datée au plus tard un an avant la dernière. Un historique `1y` commence pile à cette borne et peut la manquer d'un jour.
- **Cotation continue** (devises, Bitcoin) : `completed_sessions` suppose une heure de clôture. Pour ces séries, on retient les barres datées d'avant la date du jour dans leur fuseau (Londres pour les devises chez Yahoo, UTC pour le Bitcoin) : la journée en cours est toujours écartée. Les autres séries suivent `completed_sessions`, comme les actions.
- **Échec de la cotation** : toutes les séries Yahoo passent en `stale` (ou restent `unavailable`), et la partie FRED continue. L'échec d'un paquet d'historiques ne touche que ses séries.

### Calculs (`app/macro.py`, fonctions pures)

**Séries de marché** — `market_series(defn, observations) -> MarketSeriesOut` :
- **Référence** : `ref_on_or_before(obs, cible)` donne la dernière observation datée au plus tard de la cible.
  - 1 j : l'avant-dernière observation ;
  - 1 sem. : cible = dernière date − 7 jours ;
  - 1 mois : cible = dernière date − 1 mois calendaire, avec jour borné (31 mars → 28 ou 29 février) ;
  - 1 an : cible = dernière date − 1 an (29 février → 28 février) ;
  - YTD : cible = 31 décembre de l'année précédente.

  Sans référence, la variation vaut `null`.
- **Calendaire plutôt qu'en séances** : les séries n'ont pas le même rythme (Bitcoin 7 j sur 7, FRED en jours ouvrés américains, Tokyo avec ses propres fériés). Une semaine de 5 séances n'aurait pas le même sens pour toutes. L'univers, lui, garde `perf1m` en 21 séances : il ne compare que des actions.
- **Variation** :
  - `price` et `index` : `(dernier / référence − 1) × 100` ;
  - `rate` et `spread` : `(dernier − référence) × 100`, en pb.
- **Historique** : les observations datées après la date dernière − 1 an, jusqu'au dernier niveau.

**Indicateurs économiques** — `economy_series(defn, observations) -> EconomySeriesOut`. Les observations mensuelles ou trimestrielles sont indexées par date (FRED les date au 1er du mois ou du trimestre). Le décalage d'un mois se fait sur ces clés.
- `level` : la valeur telle quelle ;
- `yoy` : `(v[m] / v[m − 12 mois] − 1) × 100` ;
- `diff` : `v[m] − v[m − 1 mois]`.

Ensuite :
- **dernier** et **période** : la dernière valeur calculée et sa date ;
- **précédent** : la période d'avant (m − 1 mois, ou m − 3 mois pour le trimestriel) ;
- **il y a un an** : m − 12 mois ;
- **écart** : `dernier − précédent`, dans l'unité de l'indicateur (pt, milliers ou points) ;
- **historique** : les valeurs calculées des 24 derniers mois (8 trimestres).

**Taux directeurs** (`frequency = policy`) : séries quotidiennes en marches d'escalier.
- **dernier** : la dernière observation.
- **période** : la date du début de la dernière plage de valeurs égales, c'est-à-dire le dernier changement. Si la série n'a jamais changé, c'est sa première date.
- **précédent** : la valeur juste avant cette plage.
- **écart** : `(dernier − précédent) × 100`, en pb.
- **il y a un an** : la valeur au plus tard un an avant la dernière observation.
- **historique** : la valeur de fin de mois des 24 derniers mois.

**Arrondis** : aucun côté serveur. Le front formate.

### Modèles et endpoint

Les modèles pydantic suivent la convention de `models.py` : `to_camel`, `populate_by_name`.
- **`MarketSeriesOut`** : `id`, `label`, `source` (`yahoo` | `fred`), `unit`, `last`, `lastDate`, `change1d`, `change1w`, `change1m`, `changeYtd`, `change1y`, `history: [{date, value}]`, `dataStatus`, `asOf`.
  - `to_camel("change_1d")` donnerait `change1D` : les variations ont des alias explicites (`change1d`, `change1w`, `change1m`, `change1y`), comme `perf1m`. Un test vérifie les noms JSON.
- **`EconomySeriesOut`** : `id`, `label`, `zone` (`us` | `ea`), `source`, `frequency`, `unit`, `last`, `period`, `previous`, `previousPeriod`, `change`, `yearAgo`, `history`, `dataStatus`, `asOf`.
- **`MacroOut`** : `lastRefreshedAt`, `refreshing`, `markets: [{id, label, series}]` et `economy: [{id, label, series}]`.

`GET /api/macro` appelle `ensure_macro_fresh()` (même règle de 24 h que l'univers). Il assemble les groupes depuis le catalogue et lit le cache. Une série absente du cache est rendue avec son identité seule, au statut `unavailable`.

### Cache

- Nouvelle table `macro_series (id TEXT PRIMARY KEY, kind TEXT, payload TEXT, as_of TEXT)`, où `kind` vaut `market` ou `economy`.
- Fraîcheur dans `market_refresh`, sous la clé `MACRO_KEY = "macro"`.
- **Méthodes** :
  - `write_macro_series(kind, series)` : une transaction par série, pour l'affichage progressif ;
  - `read_macro() -> (dict des séries de marché, dict des indicateurs)`.
- **Migration** : le `CREATE TABLE IF NOT EXISTS` du schéma crée la table au démarrage.

### Rafraîchissement (`MacroRefresher`, `refresh.py`)

Il a la même forme que `UniverseRefresher` : verrou propre, `start_background()`, `refresh_now()`, horloge et `sleep` injectables, et `fetch_quotes`, `fetch_sparks` et `fetch_fred` injectables pour les tests.
1. **Partie Yahoo** : cotation, puis historiques ; calcul et écriture des 23 séries.
2. **Partie FRED** : pour chaque série, dans l'ordre du catalogue, `sleep(pause)` (sauf avant la première), téléchargement avec nouvelles tentatives, calcul, puis écriture. Pause de 1 s.
3. **Échec d'une série** : sa version précédente est réécrite en `stale` si elle a un `asOf`. Sinon, rien n'est écrit, et l'endpoint la rend `unavailable`.
4. **Fraîcheur** : `set_last_refreshed_at(MACRO_KEY, now)` seulement si au moins une série est `ok`.
5. **Résultat** : `RefreshResult(ok, failed)` sur 36 séries.

Le compte-gouttes ne s'interrompt pas pendant un rafraîchissement macro : 3 requêtes Yahoo ne justifient pas de pause. FRED est une autre source.

**Durée attendue** : environ 2 s pour Yahoo, puis 13 × (1 s de pause + 1 à 2 s de téléchargement), soit 30 à 40 s en tout.

**CLI** : `refresh` accepte `macro` et affiche « macro : N séries réussies, M en échec ». `all` ne couvre toujours que les marchés.

### Front

- **Routes** (`router.ts`) :
  - `Route` gagne `{ name: 'macro' }`, sur `/macro` ;
  - `TABS` ajoute `{ route: 'macro', path: '/macro', label: 'Macro' }` en dernier ;
  - `isIndexTab` exclut `macro`.
- **`App`** :
  - `onMacro` suspend `useIndexStocks`, comme le Screener ;
  - `indexTabPath` ramène au Dashboard depuis `/screener` et `/macro` ;
  - le libellé du lien de retour de la page d'une valeur vaut « Macro » si `lastTabPath` est `/macro`. Ce cas n'arrive qu'en tapant l'URL d'une valeur, car l'onglet Macro n'a pas de lien vers une valeur.
- **`TopBar`** : nouvelle prop `macro?: { status: MacroStatus | null }`, symétrique de `universe`. Elle masque les sélecteurs et affiche « Macro mise à jour le … » ou « Chargement des données macro… ». On ajoute une prop plutôt que de généraliser `universe`, pour ne pas toucher au Screener.
- **`useMacro(active)`** : `GET /api/macro`. Il réinterroge toutes les 2,5 s tant que `refreshing` vaut `true`, ignore les réponses obsolètes, s'arrête quand `active` passe à `false` et expose `retry`. C'est le modèle de `useIndexSectors`.
- **`MacroPage`** :
  - titre de section « Marchés », puis `MarketsTable` ; titre « Économie », puis `EconomyTable` ;
  - la mention des sources, en micro.
- **Un tableau par section, une ligne d'en-tête par groupe** : c'est le principe du calendrier corporate (un seul tableau, une ligne d'en-tête par jour). Les colonnes s'alignent donc d'un groupe à l'autre. Les en-têtes de colonne portent une infobulle (`HeaderCell`) : 1 j, 1 sem., YTD, unités en pb.
- **`Sparkline`** : SVG de 96 × 24 px, trait de 1,5 px en Texte 2 et point final de 3 px, sans axe. Le trait est neutre : une courbe n'est ni bonne ni mauvaise, et la couleur ne sert qu'à signifier (DESIGN.md). Pour les lecteurs d'écran, `role="img"` et `aria-label` « Tendance sur 1 an : de X à Y ».
- **Formats** (`macroFormat.ts`, fonctions pures et testées) :
  - **niveau `price` / `index`** : 4 décimales sous 10 (EUR/USD 1,0921), 2 au-delà (S&P 500 7 344,73) ;
  - **`rate`** : 2 décimales et « % » ;
  - **`spread`** : en pb, entier (« 368 pb ») ;
  - **variations `price`** : `DayChange`. Le fond de mouvement fort ne s'applique qu'à la colonne 1 j, comme la Var. j du Dashboard ;
  - **variations `index`** : % à 1 décimale, signé, sans couleur ni flèche ;
  - **variations `rate` / `spread`** : pb entiers signés, sans couleur ni flèche ;
  - **économie `percent`** : 1 décimale (taux directeurs : 2) ; écart en « pt » à 1 décimale, ou en pb pour les taux directeurs ;
  - **`thousands`** : « +165 k » signé ;
  - **`points`** : 1 décimale ;
  - **périodes** : « oct 26 » pour un indicateur mensuel, « T3 26 » pour un trimestriel, « depuis le 29 oct 26 » pour un taux directeur. On reprend les mois abrégés de `format.ts`.
- **Cellules** :
  - une série `unavailable` affiche « — » ;
  - pendant un rafraîchissement, elle affiche à la place la cellule en chargement existante (skeleton) ;
  - une série `stale` affiche ses valeurs avec leur date, sans autre marque. La colonne Date (ou Période) suffit à juger de l'âge.
- **Infobulles des séries** : le libellé de chaque ligne est focalisable et ouvre une infobulle (`useTooltip`), dont le texte vient de `MACRO_HELP[id]` dans `help.ts` : pourquoi on la suit, calcul, source.
- **DESIGN.md** : nouvelle sous-section « Macro » (zones, colonnes, formats, couleurs, courbe), et mise à jour de la liste des onglets.

## Risks / Trade-offs

- **[FRED bloque les clients automatisés]** → Requêtes une à une, 1 s de pause, user-agent générique, nouvelles tentatives avec délai croissant. Une tâche vérifie le comportement réel, serveur lancé. Si FRED coupe malgré tout, chaque série garde sa valeur précédente et un nouvel essai a lieu au prochain passage.
- **[Yahoo change l'échelle d'un taux]** (`^TNX` était autrefois ×10) → La vérification en conditions réelles contrôle que les taux à 3 mois, 5, 10 et 30 ans sont entre 0 et 20 %, et cohérents avec le taux à 2 ans de FRED.
- **[Changement d'échéance des contrats à terme]** : le pétrole, l'or et les autres matières premières sont des contrats de première échéance. Au changement d'échéance, l'écart entre deux contrats fausse un peu les variations longues. → On l'accepte et l'infobulle le dit.
- **[Révisions des statistiques]** : FRED publie les données révisées, et la « précédente » affichée est la valeur révisée, pas celle publiée à l'époque. → Choix assumé et dit dans l'infobulle de la colonne Précédent.
- **[Retard de publication]** : le CPI d'octobre paraît mi-novembre. La colonne Période dit de quoi date le chiffre, et le rafraîchissement quotidien prend la nouvelle publication au plus tard 24 h après.
- **[Écart high yield limité]** : FRED ne publie que 3 ans d'historique pour les indices ICE. → Il suffit pour la courbe et la variation sur 1 an.
- **[Taille de la réponse]** : environ 200 Ko, réinterrogés toutes les 2,5 s pendant un rafraîchissement de 30 à 40 s. → Acceptable en local. Un sous-échantillonnage hebdomadaire des courbes reste possible plus tard sans changer la spec.
- **[Fuseaux des cotations continues]** : Yahoo date les devises à Londres. Une barre de la veille peut donc dater de la journée de Londres, et non de New York. → Écart de quelques heures sur une variation d'un jour, accepté.

## Migration Plan

- **Déploiement** : aucune étape. La table est créée au démarrage, et le premier appel à `GET /api/macro` lance le premier rafraîchissement.
- **Retour arrière** : retirer l'onglet et l'endpoint. La table `macro_series` peut rester, rien d'autre ne la lit.
