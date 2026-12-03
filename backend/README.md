# Backend : couche données du screener

API FastAPI. Elle sert les données fondamentales des valeurs de chaque indice depuis un cache SQLite, alimenté par Yahoo Finance (yfinance) au plus une fois par 24 h et par marché. Seul le Terminal IA (flux d'analyse et vues sauvegardées) écrit à la demande, voir [Terminal IA](#terminal-ia).

## Installation (Windows, PowerShell)

Le projet utilise **Python 3.12**. Sur ce poste, `python` lance la 3.15 par défaut : il faut donc créer le venv avec `py -3.12`.

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python --version   # Python 3.12.x
```

## Lancement

```powershell
uvicorn app.main:app --reload
```

- API : http://127.0.0.1:8000/api/markets
- Documentation interactive (contrat OpenAPI) : http://127.0.0.1:8000/docs

## Rafraîchir le cache à la main

```powershell
python -m app.cli refresh us        # ou europe, asia, all
python -m app.cli refresh universe  # couche légère des 542 valeurs, par appels groupés
python -m app.cli refresh macro     # 36 séries macro (Yahoo et FRED)
```

Cette commande ignore la fraîcheur du cache et attend la fin du rafraîchissement. Elle affiche ensuite le nombre de valeurs réussies et le nombre de valeurs en échec, par marché (ou pour l'univers, ou les séries macro). Son code de sortie vaut 1 s'il y a au moins un échec.

Sans cette commande, la première requête sur un marché périmé (plus de 24 h) ou jamais chargé lance le rafraîchissement en arrière-plan. La requête répond immédiatement avec `refreshing: true`.

## Base de cache

| Variable | Défaut |
|---|---|
| `FUNDAMENTALS_DB` | `backend/data/cache.sqlite3` |

Le dossier du projet est synchronisé par OneDrive, et SQLite supporte mal la synchronisation de fichiers en cours d'écriture. Il est préférable de placer la base hors de OneDrive :

```powershell
$env:FUNDAMENTALS_DB = "$env:LOCALAPPDATA\Fundamentals\cache.sqlite3"
```

## API

| Endpoint | Réponse |
|---|---|
| `GET /api/markets` | Les marchés, leurs indices et le nombre de valeurs par indice. |
| `GET /api/markets/{market}/indices/{index}/stocks` | `{ market, index, lastRefreshedAt, refreshing, total, okCount, lastCloseDate, summary, sectors, matchCount, stocks: [...] }` |

Paramètres de la liste des valeurs, tous facultatifs :

| Paramètre | Valeurs | Défaut |
|---|---|---|
| `q` | texte, 100 caractères au plus, cherché dans le nom et le ticker (sans casse ni accents) | aucun filtre |
| `sector` | un nom de secteur Yahoo, répétable (`sector=Energy&sector=Utilities`) | aucun filtre |
| `consensus` | `strong_buy`, `buy`, `hold`, `sell` ou `strong_sell`, répétable | aucun filtre |
| `positiveUpside` | `true` : seulement les valeurs dont `upsidePct` est strictement positif | `false` |
| `sort` | une clé de fiche : `marketCap`, `pe`, `dayChangePct`, `upsidePct`, `recommendationScore`… (liste complète dans `/docs`) | ordre de l'indice |
| `order` | `asc` ou `desc` | `asc` |
| `offset` | entier ≥ 0 | 0 |
| `limit` | entier de 1 à 500 | toutes les valeurs |

**Filtres** :
- les valeurs d'un même paramètre répété s'additionnent (OU), et les paramètres différents se cumulent (ET) ;
- le filtre porte sur tout l'indice, avant le tri et la pagination ;
- `matchCount` est le nombre de valeurs retenues.

**Tri** : il porte sur la liste filtrée, avant la pagination, et les valeurs absentes sont toujours en fin de liste.

**Champs calculés sur tout l'indice**, quels que soient la page et les filtres :
- `total` ;
- `okCount` ;
- `lastCloseDate` ;
- `summary`, les moyennes de PER, rendement, consensus, Vol. 30 j et potentiel, chacune avec son décompte ;
- `sectors`, les secteurs de l'indice triés par nom, chacun avec son nombre de valeurs (`{ name, count }`).

```powershell
curl "http://127.0.0.1:8000/api/markets/us/indices/sp100/stocks?sort=marketCap&order=desc&limit=20"
curl "http://127.0.0.1:8000/api/markets/us/indices/sp100/stocks?sector=Technology&consensus=strong_buy&consensus=buy&sort=marketCap&order=desc"
```

| Endpoint | Réponse |
|---|---|
| `GET /api/markets/{market}/indices/{index}/sectors` | `{ market, index, refreshing, sectors: [{ name, count, weight, dayChangePct, summary }] }` |

L'endpoint renvoie une entrée par secteur, triée par nom. Il accepte les mêmes paramètres de filtre que la liste des valeurs (`q`, `sector`, `consensus`, `positiveUpside`), avec les mêmes erreurs 422 et 404.

- **Valeurs prises en compte** : celles du secteur retenues par les filtres et qui ont des données. Un secteur sans valeur retenue n'apparaît pas.
- **`count`** : le nombre de ces valeurs.
- **`summary`** : les moyennes de la synthèse, calculées comme pour l'indice, sur ces seules valeurs.
- **`dayChangePct`** : la moyenne équipondérée des variations du jour, avec son décompte.
- **`weight`** : la part du secteur, en %, dans la capitalisation de **tout l'indice**, filtres ignorés.
  - Seules comptent les capitalisations dans la devise des comptes de l'indice, GBp étant ramené à GBP. Au FTSE 100, CPG.L, IHG.L et MTLN.L en sont donc exclues.
  - `weight` vaut `null` si la capitalisation de l'indice est inconnue.

```powershell
curl "http://127.0.0.1:8000/api/markets/us/indices/sp100/sectors"
```

| Endpoint | Réponse |
|---|---|
| `GET /api/markets/{market}/indices/{index}/calendar` | `{ market, index, refreshing, from, to, events: [{ date, type, stock }] }` |

L'endpoint renvoie les événements corporate à venir des valeurs de l'indice : publications de résultats (`type` = `earnings`, depuis `nextEarningsDate`) et détachements de dividende (`exDividend`, depuis `exDividendDate`). Chaque événement embarque la fiche complète de la valeur.

- **Horizon** : paramètre `days`, qui vaut 7, 30 ou 90 (30 par défaut). Une autre valeur donne 422. `from` est la date du jour à Paris et `to` vaut `from` + `days` − 1, bornes incluses. Une date ex-dividende passée ne produit aucun événement.
- **Filtres** : les mêmes que la liste des valeurs (`q`, `sector`, `consensus`, `positiveUpside`).
- **Tri** : par date, puis par capitalisation décroissante (inconnue en dernier). Pour une même valeur, les résultats précèdent le détachement.

```powershell
curl "http://127.0.0.1:8000/api/markets/us/indices/sp100/calendar?days=7"
```

Chaque fiche contient aussi la variation du jour : `dayChange` et `dayChangePct`, la dernière clôture rapportée à la séance précédente.

### Page d'une valeur

`GET /api/stocks/{ticker}` (404 si le ticker n'est pas dans les listes d'indices) renvoie :

| Champ | Contenu |
|---|---|
| `market`, `indices`, `lastRefreshedAt`, `refreshing` | Marché de la valeur, ses indices et la fraîcheur de son marché. Un marché périmé est rafraîchi en arrière-plan, comme pour la liste. |
| `stock` | La fiche, identique à celle de la liste. |
| `history` | Clôtures des 6 derniers mois, `[{ date, close }]`, de la plus ancienne à la plus récente. |
| `details` | CA, croissance du CA et des bénéfices, marges, ROE (en %), dette, trésorerie, free cash flow (devise des comptes), dette / fonds propres (ratio), bêta, plus haut et plus bas sur 52 semaines. |
| `consensusTrend` | Votes des analystes de `-3m` à `0m`. |
| `targetRange` | Objectifs de cours bas, moyen, médian et haut. |
| `news` | `{ items, fetchedAt, refreshing }` : au plus 10 articles `{ title, publisher, publishedAt, url, summary }`. |
| `revisions` | `{ votes, actions, eps, fetchedAt, refreshing }` : révisions des analystes (spec `analyst-revisions`), détaillées ci-dessous. |

Les champs `history`, `details`, `consensusTrend` et `targetRange` sont enregistrés au rafraîchissement du marché, sans appel Yahoo de plus. Ils sont vides ou `null` pour une valeur dont le marché n'a pas été rafraîchi depuis leur ajout.

Les actualités et les révisions sont les seuls appels supplémentaires. Les actualités sont récupérées en arrière-plan à l'ouverture de la page, si elles manquent ou ont plus de 6 h. Après un échec, on attend 15 min avant de réessayer.

Le bloc `revisions` mesure comment le jugement des analystes évolue :

- `votes` : votes de `0m` comparés à `-1m`, puis à `-3m`, `[{ since, buy, hold, sell, scoreFrom, scoreTo, scoreChange }]`. Buy regroupe strong buy et buy, Sell regroupe sell et strong sell ; le score va de 1 (strong buy) à 5 (strong sell). Calculé sur `consensusTrend` en cache, sans appel Yahoo.
- `actions` : `{ windows, recent }`. `windows` décompte sur 30 puis 90 jours `{ days, upgrades, downgrades, initiations, maintained, targetRaised, targetLowered }` ; `recent` liste les 10 actions les plus récentes `{ date, firm, action, fromGrade, toGrade, priorTarget, target }`, `action` valant `upgrade`, `downgrade`, `init`, `maintain` ou `reiterate`.
- `eps` : BPA moyen attendu par période (`0q`, `+1q`, `0y`, `+1y`) `{ period, current, change7d, change30d, change90d, upLast30d, downLast30d, currency }`. Les variations sont en %, rapportées à la valeur absolue du BPA d'avant ; `null` si celui-ci est inconnu ou nul.

`actions` et `eps` valent `null` tant que les révisions n'ont jamais été récupérées. `RevisionsFetcher` (`revisions.py`) les récupère en arrière-plan à l'ouverture de la page (`download_revisions` : `upgrades_downgrades` et le module `earningsTrend` de Yahoo), si elles manquent ou ont plus de 24 h, une valeur à la fois, avec `with_retry`. Après un échec, le cache reste servi et on attend 15 min avant de réessayer. Le cache est la table `analyst_revisions` ; le rafraîchissement des marchés n'y touche pas.

```powershell
curl "http://127.0.0.1:8000/api/stocks/AAPL"
```

### Univers complet (couche légère)

`GET /api/universe` renvoie `{ lastRefreshedAt, refreshing, total, okCount, fx, stocks }` : les 542 valeurs distinctes des trois marchés, triées par ticker, sans pagination (environ 150 Ko). Il alimentera l'onglet Screener.

| Champ d'une valeur | Contenu |
|---|---|
| `ticker`, `name`, `market`, `indices`, `currency` | Identité. Une valeur commune à deux indices n'apparaît qu'une fois. |
| `marketCap`, `marketCapEur` | Capitalisation dans la devise de cotation, et convertie en euros au taux du rafraîchissement. Les capitalisations des valeurs en pence (`GBp`) sont publiées en livres : on leur applique le taux GBP. |
| `pe`, `forwardPe`, `priceToBook`, `dividendYield` | Valorisation. Le rendement suit la règle des fiches : 0 si la société ne verse rien. |
| `recommendationScore`, `recommendationLabel` | Note moyenne des analystes (« 2.0 - Buy » donne 2.0) et étiquette dérivée selon nos seuils. |
| `nextEarningsDate` | Prochaine date de résultats, aujourd'hui ou plus tard. |
| `lastClose`, `lastCloseDate`, `dayChangePct` | Dernière séance terminée et variation du jour. |
| `vol10`, `vol30`, `vol50` | Volatilités, même formule que les fiches. |
| `perf1m`, `perf3m` | Performance en % sur 21 et 63 séances. |
| `fiftyTwoWeekHigh`, `fiftyTwoWeekLow`, `fromHigh52w`, `fromLow52w`, `fromMa200` | Bornes sur 52 semaines, et écarts en % de la dernière clôture à ces bornes et à la moyenne mobile 200 jours. |
| `dataStatus`, `asOf` | `ok`, `stale` ou `unavailable` (jamais récupérée : identité seule). |

`fx` vaut `{ date, rates: { USD, GBP, JPY } }` : le nombre d'unités de chaque devise pour 1 €, à la date du rafraîchissement.

**Récupération** : 1 requête de cotation groupée (les 542 valeurs et les 3 taux de change), puis 28 requêtes d'historiques groupés de 6 mois, par paquets de 20. Les requêtes partent l'une après l'autre, avec 3 tentatives chacune.

**Fraîcheur** : comme les marchés, l'univers est périmé au bout de 24 h. La requête suivante lance le rafraîchissement en arrière-plan et répond aussitôt avec le cache. Son verrou est indépendant de celui des marchés.

**Échecs** :
- si la cotation échoue, rien n'est écrit et la date de fraîcheur ne change pas ;
- si un paquet d'historiques échoue, seules ses 20 valeurs gardent leurs données précédentes, en `stale`.

`deep` vaut `{ fresh, total, running }` : le nombre de valeurs de l'univers dont la fiche complète a moins de 24 h, le nombre total de valeurs, et l'état du compte-gouttes (voir ci-dessous).

```powershell
curl "http://127.0.0.1:8000/api/universe"
```

### Compte-gouttes des fiches complètes

Au démarrage du serveur, un processus d'arrière-plan rafraîchit les fiches complètes (fiche du Dashboard et données approfondies) de tout l'univers, **une valeur à la fois**, exactement comme le rafraîchissement d'un marché. Il s'arrête avec le serveur.

- **Ordre** : les valeurs jamais récupérées d'abord, puis les fiches les plus anciennes. Une fiche de moins de 24 h n'est pas reprise ; quand tout est frais, il attend, sans appeler Yahoo. Une valeur en échec passe en fin de file et n'est retentée qu'après 24 h.
- **Rythme** : une pause entre deux valeurs, 3 s par défaut. Un passage complet sur les 542 valeurs prend environ 30 min.
- **Priorité au marché ouvert** : il se suspend tant qu'un rafraîchissement de marché est en cours.
- **Limitation de débit** : si Yahoo limite encore après les 3 tentatives, il se met en pause 10 min, puis reprend la même valeur.

| Variable | Effet | Défaut |
|---|---|---|
| `FUNDAMENTALS_TRICKLE` | `off` : le compte-gouttes ne démarre pas (positionné par les tests) | actif |
| `FUNDAMENTALS_TRICKLE_INTERVAL` | pause entre deux valeurs, en secondes, 3 au minimum | 3 |

```powershell
$env:FUNDAMENTALS_TRICKLE = "off"   # serveur sans compte-gouttes
```

La commande en ligne ne démarre jamais le compte-gouttes.

**Mesuré le 2026-12-01 sur le réseau réel** (serveur lancé à 09:17 UTC, fiches toutes fraîches au départ) :
- il attend sans appeler Yahoo, puis démarre à 10:06:48, quand les fiches asiatiques atteignent 24 h ;
- rythme : 17,9 valeurs par minute (environ 1,2 requête par seconde), écart médian de 3,38 s entre deux valeurs, jamais moins de 3 s ; aucune limitation de débit ;
- ouverture du Nikkei 225 à 10:13:45 : le rafraîchissement du marché Asie récupère ses 225 valeurs en 24 s, sans échec ; le compte-gouttes ne reprend ensuite aucune de ces fiches et attend l'expiration des fiches européennes ;
- reprise à 10:27:38 sur l'Europe, au même rythme (17,8 valeurs par minute).

### Screener

`POST /api/screener` cherche dans les 542 valeurs de l'univers. Il reçoit un corps JSON, dont tous les champs sont facultatifs :

| Champ | Valeurs | Défaut |
|---|---|---|
| `match` | `all` : tous les critères ; `any` : au moins un | `all` |
| `criteria` | 20 critères au plus (voir ci-dessous) | aucun : tout l'univers |
| `sort` | `name` ou un indicateur du catalogue | `marketCapEur` |
| `order` | `asc` ou `desc` | `desc` |
| `offset`, `limit` | entier ≥ 0 ; entier de 1 à 500 | 0 ; 20 |

**Critères** :
- numérique : `{ "kind": "range", "metric": "pe", "min": 0, "max": 15 }`, une borne au moins, bornes incluses. Unités de l'API : % pour les pourcentages, euros pour `marketCapEur`, nombre brut pour les ratios ;
- de liste : `{ "kind": "list", "field": "market", "values": ["europe", "asia"] }`, avec `field` parmi `market`, `index`, `sector` et `consensus`. Pour `index`, il suffit que l'un des indices de la valeur soit choisi.

**Catalogue des indicateurs** :
- couche légère : `marketCapEur`, `dayChangePct`, `pe`, `forwardPe`, `priceToBook`, `dividendYield`, `recommendationScore`, `vol10`, `vol30`, `vol50`, `perf1m`, `perf3m`, `fromHigh52w`, `fromLow52w`, `fromMa200` ;
- couche approfondie (dernière fiche de la valeur, quel que soit son âge) : `peg`, `upsidePct`, `analystCount`, `revenueGrowth`, `earningsGrowth`, `grossMargin`, `operatingMargin`, `profitMargin`, `returnOnEquity`, `debtToEquity`, `beta`.

PER, rendement et score de consensus viennent de la couche légère, la plus fraîche ; le secteur vient de la fiche.

**Réponse** : `{ total, matchCount, missingData, universe, stocks }`.
- `missingData` : le nombre de valeurs écartées dont au moins un critère n'a pu être évalué faute de donnée. Une donnée inconnue ne remplit jamais un critère.
- `universe` : `{ lastRefreshedAt, refreshing, fx, deep }`, comme `GET /api/universe`.
- `stocks` : la page demandée, triée (valeurs absentes en fin de liste). Chaque valeur porte son identité (`ticker`, `name`, `market`, `indices`, `sector`, `currency`), `recommendationLabel`, chaque indicateur du catalogue (ou `null`) et `deepAsOf`, la date de sa fiche approfondie.

**Erreurs 422** : indicateur, champ de liste, marché, indice ou consensus inconnu ; critère numérique sans borne ou avec `min` > `max` ; critère de liste sans choix ; `match` autre que `all` ou `any` ; plus de 20 critères ; `limit` hors de 1 à 500.

PER ≤ 15 et ROE ≥ 15 %, sur l'Europe et l'Asie (46 valeurs le 2026-12-01, dont Shell, TotalEnergies et Deutsche Telekom ; 53 écartées faute de données) :

```powershell
$body = @{ match = "all"; limit = 10; criteria = @(
  @{ kind = "range"; metric = "pe"; max = 15 },
  @{ kind = "range"; metric = "returnOnEquity"; min = 15 },
  @{ kind = "list"; field = "market"; values = @("europe", "asia") }
) } | ConvertTo-Json -Depth 4
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/screener" -ContentType "application/json" -Body $body
```

Sous Windows PowerShell 5.1, `curl` désigne `Invoke-WebRequest` : pour un `POST`, `Invoke-RestMethod` est plus simple que `curl.exe`, dont le passage des guillemets JSON est fragile.

Les marchés et leurs indices :
- `us` : `sp100`, `nasdaq100` ;
- `europe` : `eurostoxx50`, `ftse100` ;
- `asia` : `nikkei225`.

Le détail des champs d'une fiche est dans `/docs`, et le comportement attendu dans `openspec/` (specs `market-universe`, `stock-snapshot`, `market-data-refresh`, `universe-quotes` et `deep-data-trickle`).

## Terminal IA

L'onglet Terminal (spec `ai-terminal`) combine deux moteurs :

- **System One** prend les décisions rapides, en un appel parallèle à chaque étape : intention et spécialistes à lancer, besoin de données, besoin de pairs (`wants_peers`), maintien de chaque carte non épinglée (élaguée sous 0,45), puis inclusion, priorité et densité de chaque carte candidate. Le moteur est **Laya** (modèle local, par défaut) ou **TypeSafe Jev** (API hébergée), au choix par `SYSTEM_ONE`. Les deux reçoivent les mêmes questions (`noul`, `choice`, `score`) ; le scoring des news utilise le même moteur.
- **Claude** (Anthropic) rédige : le niveau rapide extrait les tickers et écrit la réponse en flux ; le niveau de raisonnement fait tourner les spécialistes (voir ci-dessous) en sortie structurée, en parallèle sauf en screening. Sur les modèles qui le permettent, un refus déclenche le repli côté serveur (`server-side-fallback`).

### Spécialistes

`terminal_agents.py` décrit chaque spécialiste en un seul endroit (spec `terminal-specialists`) : son identité, son profil (la question `needs_<nom>` posée à System One, activé à partir de 0,55), sa routine (étapes numérotées dans son prompt), les faits qu'il reçoit et sa sortie structurée.

| Spécialiste | Appelé pour | Faits reçus | Rubriques de sa carte |
|---|---|---|---|
| `market_strategist` | Vue descendante : régime macro, taux, banques centrales, appétit pour le risque, rotation entre régions et secteurs, allocation | `macro`, `breadth` (largeur de marché), `stocks`, `news`, `basket` | Régime, Inclinaisons |
| `financial_analyst` | Valorisation face aux pairs, croissance, marges, bilan, free cash flow, consensus, états financiers, sélection sur les fondamentaux | `stocks`, `peers`, `financials`, `news`, `screen`, `dcfInputs` (1 à 3 valeurs) | Valorisation, Catalyseurs, DCF (hypothèses refusées) |
| `technical_analyst` (expérimental) | Tendance, moyennes mobiles, momentum, supports et résistances, timing | `technicals` (indicateurs sur 2 ans de clôtures, récupérés à la demande), `stocks`, `basket` | Tendance, Niveaux clés, Invalidation |

Si System One n'active aucun spécialiste, l'intention choisit (`FALLBACK_AGENT`) : `macro` et `news` donnent le Market Strategist, `technical_analysis` le Technical Analyst, les autres le Financial Analyst. Les indicateurs techniques (`technicals.py` : moyennes mobiles 20/50/200, RSI 14 de Wilder, MACD 12/26/9, tendance, pivots) et la largeur de marché (`market_breadth`, médianes par marché et par secteur sur l'univers en cache) sont calculés en Python pur. Le Technical Analyst ne lit que les clôtures : ni volume, ni plus haut ou plus bas intraday.

Les spécialistes travaillent en équipe. Chacun reçoit un bloc `ÉQUIPE` (les autres spécialistes du tour et leur `role`), et une règle commune lui fait traiter sa part seulement, sans jamais dire qu'il ne peut pas faire ce qu'un autre traite. En screening, le Financial Analyst tourne d'abord. Le tour récupère alors 1 an de clôtures de chaque valeur de son panier (`BASKET_HISTORY`, cache à la demande de 24 h) ; les autres reçoivent ensuite ce panier (`basket`, ou les premières candidates s'il échoue) pour le commenter, et le Technical Analyst ses indicateurs techniques.

Les tableaux de valeurs (`DropScreenCard`, puis `FundamentalsTableCard`) passent toujours en tête des cartes du tour, quelle que soit leur priorité (`STOCK_TABLE_ORDER`). Ils ne montrent que les valeurs que vise la demande : un tableau de fondamentaux n'ajoute au plus 3 pairs que si `wants_peers` passe 0,5. Les pairs restent dans les faits du Financial Analyst.

Aucun LLM ne calcule de chiffre : les outils de `terminal_tools.py` lisent le cache SQLite (`universe_quotes`, fiches, données approfondies, macro, news) et ne lancent un fetch Yahoo borné (`with_retry`, verrou par clé, table `on_demand_cache`, fraîcheur 24 h) que pour les états financiers pluriannuels, l'historique 1, 2 ou 5 ans, ou une fiche absente ou périmée. Les cartes (`terminal_ui.py`) sont validées strictement avant envoi et portent leur provenance.

Une demande qui ne cite aucune valeur et cherche des actions en baisse sans justification économique déclenche le screening de tout l'univers en cache (`screen_drops`, sans appel réseau). Le modèle rapide le détecte pendant le routage et en lit la période, la baisse minimale, les marchés, les secteurs et le nombre de valeurs voulu (`count`, de 1 à 10, 5 par défaut). L'outil garde les valeurs dont la croissance, la marge et le consensus tiennent, les compare à la médiane de leur secteur et transmet les 25 plus fortes baisses au Financial Analyst, qui en retient exactement `count`. La `DropScreenCard` n'affiche que ces valeurs (« N retenues sur M candidates ») ; si l'agent échoue, elle montre les `count` premières candidates.

Quand le canvas porte des cartes, le client envoie leur contenu complet (`cards[].content`). Le modèle rapide lit alors la demande face à ce canvas pendant le routage, en parallèle de System One, et en tire des modifications : lignes à retirer, garder ou ajouter, colonnes à ajouter ou retirer, tri, carte à supprimer. `terminal_edit.py` les applique sans LLM. Les lignes ajoutées et les nouvelles colonnes viennent des outils. La carte modifiée est revalidée, puis renvoyée en `card_ready` avec le même `id` ; une carte supprimée est renvoyée en `card_pruned`. Si la demande ne veut rien d'autre, le tour s'arrête là (intention `canvas_edit`, aucun agent) et la réponse décrit les changements.

### Visuels des spécialistes

Après son analyse, chaque spécialiste peut montrer ses propres visuels (spec `agent-visuals`). Le LLM ne fournit jamais de données : il choisit un modèle, ou en écrit un dans une grammaire déclarative, et Python résout chaque nombre depuis les faits du tour.

- **Grammaire** (`visual_grammar.py`) : un `VisualSpec` strict (`kind` parmi `line`, `bar`, `scatter`, `waterfall`, `heatmap`, `table`) se lie à un jeu de données du tour (`stocks`, `peers`, `basket`, `history`, `rsi`, `technicals`, `breadth`, `macro`, `financials`, `dcf`) par noms de champs. Champ inconnu, HTML, données littérales et combinaisons non permises sont refusés avec leur motif (`describe_errors`). Limites : 5 séries, 40 points pour un nuage (3 au moins), 260 séances, 7 × 7 cellules, tableau de 10 × 8. `resolve` produit le `ResolvedVisual` ; une valeur sans donnée est omise et nommée, et la troncature est signalée par `total`.
- **Bibliothèque** (`visual_library.py`, table `visual_templates`) : 12 modèles intégrés (`BUILTIN_TEMPLATES`, jamais écrits en base) : 3 pour le Market Strategist et le Technical Analyst, 6 pour le Financial Analyst (3 de DCF, et Marges, Multiples de valorisation, Chiffre d'affaires et free cash flow, pour qu'il ait un visuel hors DCF), plus les modèles créés à la volée, en `draft` puis `kept` si l'utilisateur les garde. Seuls les intégrés et les gardés sont proposés au choix ; les brouillons de plus de 30 jours sont purgés au démarrage.
- **Choix** : après les agents, en parallèle de la sélection GenUI, System One reçoit pour chaque spécialiste réussi une question `show_<id>` par modèle dont le jeu de données est présent, et une question `new_visual`. Les réponses classent les modèles sans les filtrer : le mieux classé qui a des données est toujours montré, le suivant seulement s'il atteint 0,5 (`VISUAL_THRESHOLD`), soit 2 `AgentVisualCard` au plus, placées après les tableaux de valeurs. Une ligne de cours à plusieurs séries (cours et moyennes) ne se résout que sur une valeur. Une carte lisant le jeu `dcf` est une opinion, les autres sont des faits.
- **Création à la volée** : si `new_visual` atteint 0,6 et que le spécialiste a moins de 2 visuels, il écrit un modèle (`VisualTemplateDraft`, niveau de raisonnement). Au plus une création par tour, la plus probable. Le tour émet `visual_building { buildId, agent, label }` avant les autres cartes, puis `card_ready` avec `id` = `buildId`. Un modèle refusé est renvoyé une fois avec son motif ; refusé de nouveau, le tour émet `visual_failed { buildId, agent, message }` et la réponse le mentionne. Un modèle valide est enregistré en `draft`.
- **DCF** (`valuation.py`, spec `valuation-models`) : pour une analyse ou une comparaison de 1 à 3 valeurs (`MAX_DCF`), les états financiers sont récupérés et le Financial Analyst reçoit `dcfInputs`. Il ne donne que ses hypothèses (`DcfAssumptions` : croissance du chiffre d'affaires sur 5 ans, marge de free cash flow, WACC, croissance terminale, chacune justifiée). Python projette 5 ans, calcule la valeur terminale de Gordon-Shapiro, le pont jusqu'à la valeur par action et une sensibilité 5 × 5 WACC × croissance terminale. Hors bornes (croissance −30 à 50 %, marge −20 à 60 %, WACC 5 à 15 %, croissance terminale −1 à 4 %, écart WACC − croissance d'au moins 2 points), les hypothèses sont refusées et le motif apparaît dans la rubrique DCF et la réponse. Sont écartés : les financières, moins de deux exercices, aucun nombre d'actions.

| Endpoint | Réponse |
|---|---|
| `GET /api/terminal/visuals/templates` | Modèles intégrés et gardés de chaque spécialiste : `[{ id, agent, status, title, purpose, spec, createdAt }]` |
| `POST /api/terminal/visuals/templates/{id}/keep` | Le modèle, passé de `draft` à `kept` ; 404 si inconnu |
| `DELETE /api/terminal/visuals/templates/{id}` | 204 ; 409 pour un modèle intégré, 404 si inconnu |

| Module | Rôle |
|---|---|
| `ai_clients.py` | Lecture de `.env`, protocoles `JevDecisionClient` (System One) et `LLMProvider`, clients Laya, Jev et Claude, adaptateurs rejoués pour les tests |
| `terminal_tools.py` | Outils déterministes et fetch à la demande |
| `terminal_agents.py` | Spécialistes : identités, profils, routines, sorties structurées |
| `technicals.py` | Indicateurs techniques, calculs purs sur les clôtures |
| `valuation.py` | DCF : entrées, bornes des hypothèses, projections, pont et sensibilité |
| `visual_grammar.py` | Grammaire des visuels des spécialistes et résolution contre les faits du tour |
| `visual_library.py` | Bibliothèque des modèles de visuels (intégrés, gardés, brouillons) |
| `terminal_ui.py` | Catalogue GenUI fermé (quatorze cartes, dont `AgentVisualCard`, et `MentorCritiqueCard` conservée pour les anciennes vues), sélection par Jev, modèles des vues |
| `terminal_edit.py` | Modifications des cartes du canvas (lignes, colonnes, tri, suppression), appliquées sans LLM |
| `terminal_service.py` | Pipeline d'un tour et événements SSE |

### Variables d'environnement

Copier les variables dans `backend/.env` (ignoré par git), puis relancer le serveur. Sans clé, ou sans serveur Laya joignable, `GET /api/terminal/status` le signale et un tour renvoie un événement `error` lisible ; le reste de l'application fonctionne normalement.

| Variable | Rôle | Défaut |
|---|---|---|
| `ANTHROPIC_API_KEY` | Clé Anthropic (spécialistes et réponse) | — |
| `SYSTEM_ONE` | Moteur System One : `laya` ou `jev` | `laya` |
| `LAYA_URL` | Adresse du serveur `laya-serve` | `http://127.0.0.1:8001` |
| `LAYA_MODEL` | Modèle Laya : `multilingual` (lit le français), `english`, `typed-decisions` | `multilingual` |
| `LAYA_API_KEY` | Jeton, si `laya-serve` en exige un | — |
| `TYPESAFE_API_KEY` | Clé TypeSafe, si `SYSTEM_ONE=jev` | — |
| `JEV_MODEL` | Modèle Jev | `jev-latest` |
| `TERMINAL_FAST_MODEL` | Niveau rapide : tickers et réponse | `claude-haiku-5-5` |
| `TERMINAL_REASONING_MODEL` | Niveau de raisonnement : les trois spécialistes | `claude-sonnet-5-5` |

```dotenv
ANTHROPIC_API_KEY=sk-ant-...
SYSTEM_ONE=laya
```

### Lancer Laya en local

Laya (https://laya-ai.com, code et poids Apache 2.0 de ConvAI Innovations) tourne dans son propre venv, pour ne pas mêler PyTorch aux dépendances de l'API. Il écoute par défaut sur le port 8000, déjà pris par l'API : on le place sur 8001.

```powershell
py -3.12 -m venv $env:LOCALAPPDATA\laya-venv
& $env:LOCALAPPDATA\laya-venv\Scripts\Activate.ps1
pip install "laya[serve]"
$env:LAYA_PORT = "8001"; $env:LAYA_HOST = "127.0.0.1"; $env:LAYA_PRELOAD = "1"; $env:LAYA_MODELS = "multilingual"
laya-serve
```

- `LAYA_MODELS` limite le préchargement au seul modèle utilisé : sans lui, `laya-serve` charge aussi `english` et `typed-decisions`. Le démarrage prend environ 20 s sur CPU (import de PyTorch et de transformers, puis construction du modèle).

- Le premier lancement télécharge le modèle depuis Hugging Face (environ 650 Mo pour `multilingual`). Le GPU est utilisé s'il existe (`LAYA_DEVICE=cuda`), sinon le CPU : compter quelques centaines de ms par appel.
- Dans l'onglet Terminal, « Revérifier » relit l'état une fois le serveur démarré, sans relancer l'API.
- Les seuils du Terminal (élagage sous 0,45, carte affichée à partir de 0,5) ont été posés pour Jev ; ils sont à recaler sur quelques demandes réelles avec Laya.
- Le modèle `multilingual` lit 1 024 jetons par défaut : un très long fil de conversation peut être tronqué dans l'état envoyé au routage.

Les clés ne sont jamais renvoyées par l'API ni stockées côté front. Les tests forcent les clés à vide et `SYSTEM_ONE=jev` (`tests/conftest.py`), utilisent les adaptateurs rejoués et un faux serveur Laya (`httpx.MockTransport`) : ils n'appellent aucun service et ne consomment aucun crédit.

## Listes de constituants

Les fichiers `data/universes/*.csv` (colonnes `ticker,name`) sont versionnés. Leur première ligne indique la source et la date de composition. On les met à jour à la main, par commit.

## Tests

```powershell
pytest
```

Les tests n'appellent jamais le réseau : ils utilisent les fixtures Yahoo de `tests/fixtures/`, enregistrées le 2026-11-27, et un faux `fetch`. Les fixtures du Terminal (`financials_AAPL.json`, `history_AAPL_2y.json`) sont synthétiques, au format des réponses téléchargées : valeurs plausibles, pas des données enregistrées. Les fixtures de la couche légère (`universe_quote.json`, `universe_spark.json` : 10 valeurs des 3 marchés et les 3 taux de change) ont été enregistrées le 2026-12-01 vers 08:51 UTC.

## Comportement observé de Yahoo

Rafraîchir un marché seul passe sans problème : 167 valeurs US en 27 s, 150 valeurs européennes en 26 s, aucun échec.

En revanche, rafraîchir les trois marchés coup sur coup (`refresh all`, ou trois commandes enchaînées) déclenche un rate-limit de Yahoo qui dure plusieurs minutes. Les valeurs concernées passent en `stale`, ou en `unavailable` si elles n'avaient encore jamais été récupérées.

**Règle : on ne récupère valeur par valeur que le marché que l'on consulte.** En cas de blocage, il faut attendre quelques minutes, puis relancer `python -m app.cli refresh <marché>`. La couche légère de l'univers fait exception : ses appels groupés couvrent les 542 valeurs en une trentaine de requêtes.

Aucune valeur n'échoue de façon systématique : les 577 tickers des CSV ont tous un historique Yahoo (vérifié le 2026-11-27).

**Couche légère de l'univers** (`refresh universe`, mesuré le 2026-12-01 vers 09:03 UTC) :
- 542 valeurs réussies sur 542, en 5,6 s, avec 29 requêtes (1 cotation, 28 historiques) et aucune nouvelle tentative ;
- 27 valeurs sans PER (sociétés en perte : 11 en Asie, 9 aux États-Unis, 7 en Europe), 45 sans note de consensus, 0 sans `marketCapEur` ;
- 4 rendements inconnus : des fonds cotés à Londres (ALW.L, BBOX.L, FCIT.L, SMT.L) qui versent un dividende sans que la cotation groupée en donne le rendement ;
- taux du jour pour 1 € : 1,0918 USD, 0,83475 GBP et 174,365 JPY.

### Données macro

`GET /api/macro` alimente l'onglet Macro. Il renvoie `{ lastRefreshedAt, refreshing, markets, economy }` : 5 groupes de séries de marché (26 séries) et 3 groupes d'indicateurs économiques (10 indicateurs), dans l'ordre de l'onglet, chacun `{ id, label, series }`. La réponse pèse environ 270 Ko.

- **Série de marché** : `id`, `label`, `source` (`yahoo` ou `fred`), `unit`, `last`, `lastDate`, les variations `change1d`, `change1w`, `change1m`, `changeYtd`, `change1y`, `history` (1 an de `{ date, value }`), `dataStatus` et `asOf`.
  - `unit` vaut `price` (cours) ou `index` (VIX), avec des variations en % ; ou `rate` (taux, niveau en %) ou `spread` (écart de taux, niveau en points de %), avec des variations en points de base.
- **Indicateur économique** : `id`, `label`, `zone` (`us` ou `ea`), `frequency` (`monthly`, `quarterly` ou `policy`), `unit` (`percent`, `thousands` ou `points`), `last` et `period`, `previous` et `previousPeriod`, `change`, `yearAgo`, `history` (24 mois) et `dataStatus`.
  - Pour un taux directeur (`policy`), `period` est la date du dernier changement, et `change` est en points de base.
  - Une valeur dont la période de référence n'a pas été publiée vaut `null`. Par exemple, octobre 2025 manque sur FRED pour le CPI et le chômage américains : le glissement annuel du CPI d'octobre 2026 est donc incalculable.

**Sources et rythme** :
- Yahoo : 1 cotation groupée et 2 historiques groupés (2 ans) ;
- FRED : le CSV public de chaque série (`https://fred.stlouisfed.org/graph/fredgraph.csv?id=…`), sans clé, avec un user-agent générique, **une requête à la fois, espacées d'une seconde**. FRED coupe les rafales et les clients qui imitent un navigateur.

Même règle de fraîcheur que l'univers : périmé après 24 h, rafraîchissement en arrière-plan, réponse immédiate avec `refreshing: true`, une série en échec garde ses valeurs en `stale`.

**Mesuré le 2026-12-01 sur le réseau réel** : `refresh macro` récupère les 36 séries en 21 s, sans échec ni coupure de FRED.

```powershell
curl "http://127.0.0.1:8000/api/macro"
```
