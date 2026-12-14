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
python -m playwright install --only-shell chromium
```

La dernière commande télécharge le Chromium sans interface qui rend le rapport PDF de Structuration (environ 300 Mo sur disque, dans `%LOCALAPPDATA%\ms-playwright`). `start.ps1` la relance à chaque démarrage : elle ne télécharge rien si Chromium est déjà là. Sans lui, `POST /api/products/report` répond 503 avec cette commande. Derrière un proxy qui bloque le téléchargement, définir `HTTPS_PROXY` avant de la lancer.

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
python -m app.cli refresh macro     # 49 séries macro (Yahoo, FRED et Robert Shiller)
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
| `revisions` | `{ votes }` : variation des votes des analystes (spec `analyst-revisions`), détaillée ci-dessous. |

Les champs `history`, `details`, `consensusTrend` et `targetRange` sont enregistrés au rafraîchissement du marché, sans appel Yahoo de plus. Ils sont vides ou `null` pour une valeur dont le marché n'a pas été rafraîchi depuis leur ajout.

Les actualités sont le seul appel supplémentaire. Elles sont récupérées en arrière-plan à l'ouverture de la page, si elles manquent ou ont plus de 6 h. Après un échec, on attend 15 min avant de réessayer.

Le bloc `revisions` mesure comment le jugement des analystes évolue. `votes` compare les votes de `0m` à `-1m`, `-2m` puis `-3m`, `[{ since, buy, hold, sell, scoreFrom, scoreTo, scoreChange }]`. Buy regroupe strong buy et buy, Sell regroupe sell et strong sell ; le score va de 1 (strong buy) à 5 (strong sell). Il est calculé sur `consensusTrend` en cache, sans appel Yahoo. Les actions des courtiers et les révisions du BPA attendu ne sont plus récupérées ; l'ancienne table `analyst_revisions` est supprimée à l'ouverture du cache.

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

### Structuration

L'onglet Structuration s'appuie sur huit endpoints (specs `ticker-search`, `product-builder`, `product-diagnosis`, `product-monte-carlo`, `product-report`, `product-sensitivity` et `underlying-suggestions`).

| Endpoint | Réponse |
|---|---|
| `GET /api/search?q=…` | Actions trouvées par Yahoo Finance : `[{ ticker, name, exchange, inUniverse }]`, 8 au plus, sans les marchés OTC. Moins de 2 caractères : `[]`. Résultat gardé 24 h dans `on_demand_cache` (clé `search:{q}`) ; si Yahoo ne répond pas, le dernier résultat gardé est servi, sinon 503 « Recherche indisponible, réessayez ». |
| `GET /api/products/config` | `{ bounds, defaults }` : bornes de chaque paramètre numérique (`[min, max]`) et défauts de l'Autocall Phoenix et de l'Athena. |
| `POST /api/products/price` | Coupon au pair, valeur au coupon saisi et échéancier d'un produit (voir ci-dessous). |
| `POST /api/products/diagnosis` | Diagnostic du produit sur la simulation de référence (voir ci-dessous). |
| `POST /api/products/monte-carlo` | Monte Carlo à la demande, par blocs de 5 000 trajectoires (voir ci-dessous). |
| `POST /api/products/sensitivity` | Matrice de sensibilité 5 × 5 : corps de `/price`, `row` (barrière de protection, de coupon, de rappel, dégressivité ou maturité) et `column` (un autre de ces paramètres ou `vol`, décalage de −4 à +4 points de toutes les volatilités ; maturité par défaut). Coupon au pair, probabilité de perte et motif d'une combinaison impossible par case ; la case du produit égale le coupon au pair de `/price`. 422 par champ (axe égal aux lignes, barrière de coupon de l'Athena). ~1,5 s. |
| `POST /api/products/suggestions` | Neuf valeurs de l'univers à ajouter au panier : `tickers` (1 à 9), `maturityMonths`, `sort` (`correlation` par défaut, `correlation_high`, `peg`, `upside`), `solid` (« Fondamentaux solides ») et `large` (plus de 100 Md$ de capitalisation), actifs par défaut. Présélection (corrélation moyenne sur les 6 mois des fiches, filtres, tri) sur le cache ; puis, pour les valeurs rendues, historique complet récupéré s'il manque (24 h), corrélation recalculée comme le Diagnostic (1 an quotidien, 2 ans hebdomadaire) qui les reclasse, et volatilité sur la durée du produit. 422 par la validation. ~1 s, quelques secondes au premier appel. |
| `POST /api/products/report` | Rapport PDF du produit (voir ci-dessous). |

**Corps de `POST /api/products/price`** : `{ tickers, params }`.
- `tickers` : de 1 à 10 tickers, dans l'ordre de la liste. Une valeur hors univers est acceptée : sa fiche et son historique complet sont récupérés à la demande, gardés 24 h, une valeur à la fois.
- `params` : les champs de `ProductParams` en camelCase (`archetype`, `basketMode`, `maturityMonths`, `observationFrequency`, `autocallBarrierPct`, `autocallStepDownPct`, `autocallStepDownFrequency` = `observation` ou `annual`, `couponBarrierPct`, `memoryCoupon`, `protectionBarrierPct`, `barrierObservation`, `couponRateAnnualPct`). Un champ absent prend le défaut du mécanisme ; un coupon absent vaut le coupon au pair.

**Réponse** : `{ underlyings, terms, schedule, error, fairCouponPct, noFairValue, valueAtCouponPct, rate, provenance }`.
- `underlyings` : une ligne par valeur (`ticker`, `name`, `market`, `inUniverse`, `status`, `currency`, `sector`, `initialLevel`, `initialDate`, `peg`, `vol252`, `dividendYield`, `upsidePct`) ; `status` vaut `unavailable` si ses données manquent.
- `schedule` : une ligne par observation (`index`, `month`, `maturity`, `autocallBarrierPct`, `couponBarrierPct`) ; la dernière, à l'échéance, porte `maturity: true`.
- `error` : une phrase quand le produit ne peut être calculé (aucun sous-jacent, données manquantes, volatilité inconnue, corrélation impossible faute de 60 rendements communs) ; les chiffres sont alors nuls.

**Erreurs 422** : `detail` est une liste `[{ field, message }]`, par exemple `{ "field": "maturityMonths", "message": "maturité : de 12 à 96 mois" }`. Sont refusés : un paramètre hors bornes, une maturité qui n'est pas un multiple de la période d'observation, une barrière de coupon au-dessus de la barrière de rappel, un mécanisme autre que Phoenix ou Athena.

Phoenix worst-of trimestriel sur ASML.AS, SAP.DE et HO.PA (hors univers), le 2026-12-11 : coupon au pair de 37,97 % par an (la volatilité 1 an d'ASML est de 47 %). La même demande en Athena avec une dégressivité annuelle de 5 points donne 114,37 % et l'échéancier 100 % (4 observations), 95 % (4), 90 % (3), puis l'échéance. Premier calcul en 11,8 s (récupérations Yahoo), puis 1,2 à 1,4 s :

```powershell
$body = @{ tickers = @("ASML.AS", "SAP.DE", "HO.PA"); params = @{
  archetype = "athena"; basketMode = "worst_of"; observationFrequency = "quarterly"
  autocallStepDownPct = 5; autocallStepDownFrequency = "annual"
} } | ConvertTo-Json -Depth 4
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/products/price" -ContentType "application/json" -Body $body
```

**`POST /api/products/diagnosis`** reçoit le corps de `/price` et en partage les erreurs. La simulation de référence (5 000 trajectoires, graine 42) est gardée en mémoire avec le calcul : passer de Produit à Diagnostic ne resimule pas. Réponse `{ underlyings, terms, error, profile, basket, riskWorstOf, stats, rate, provenance }` :
- `profile` : `label` (`prudent`, `balanced` ou `aggressive`), `score` et `factors` (`volatility`, `correlation` pour un worst-of seulement, `loss`), chacun `{ id, value, level }` avec `level` 0 (faible), 1 (modéré) ou 2 (élevé). Seuils : volatilité moyenne 25 et 35 %, corrélation moyenne 0,6 et 0,3, perte en capital 10 et 25 % (bornes modérées) ; somme 0–1 Prudent, 2–3 Équilibré, 4+ Agressif, perte au-dessus de 25 % toujours Agressif ;
- `basket` : `count`, `meanVol252`, `meanCorrelation` (nulle pour une valeur), `correlationMethod` et `correlationWindow` (méthode de `basket-analytics`), `meanDividendYield` (dividende absent à 0 %), `meanUpsidePct` et `upsideCount` (potentiels connus seulement), `sectors` (distincts, dans l'ordre du panier) ;
- `riskWorstOf` (worst-of de deux valeurs ou plus, sinon `null`) : pour chaque valeur, `belowProtectionProbability` (performance à l'échéance sous la protection, rappel ou non) et `worstProbability` (la moins performante à la fin de vie, total de 100 %) ; puis `meanRisk`, `worstBelowProtectionProbability` et `lossProbability` ;
- `stats` : les indicateurs du moteur (`expectedLifeYears`, `earlyRecallProbability`, `lossProbability`, `meanLossPct`, `protectionBreachProbability`, `couponRatio`, `repaymentP10/P50/P90`, `referenceCouponPct`) et `observations`, avec `recallProbability` et `couponProbability` à chaque date.

**`POST /api/products/monte-carlo`** reçoit le corps de `/price` et `paths` : 5 000, 20 000 (défaut) ou 50 000 ; un autre nombre donne une 422 `{ "field": "paths", "message": "trajectoires : 5 000, 20 000 ou 50 000" }`. Le bloc `i` est tiré avec la graine `42 + i` : 5 000 trajectoires redonnent exactement le diagnostic. Réponse `{ terms, schedule, error, paths, seconds, stats, figures, provenance }`, avec `figures` :
- `convergence` : coupon au pair cumulé après chaque bloc ;
- `histogram` : classes de 5 points du total remboursé (non actualisé, coupons compris), `{ low, high, probability }`, et `belowNominalProbability` ;
- `life` : probabilité d'arrêt à chaque observation (rappel ou échéance) ;
- `sample` : 100 trajectoires du premier bloc, niveau du panier en % à chaque observation vécue.

Sur le même Phoenix, le 2026-12-11 : diagnostic en 1,7 s (durée de vie espérée 2,34 ans, risque moyen des valeurs 32,1 %, la moins performante sous la protection 69,5 %, perte en capital 56,4 %). Monte Carlo : 0,01 s de calcul pour 5 000 trajectoires (mêmes chiffres que le diagnostic), 0,05 s pour 20 000, 0,12 s pour 50 000, environ 1,5 s par requête avec la lecture des données. Pire cas mesuré (10 valeurs, 96 mois, mensuel, barrière américaine) : 8,7 s pour 50 000.

**`POST /api/products/report`** reçoit le corps de `/price` et, en option, `paths` (5 000, 20 000 ou 50 000), le nombre de trajectoires de la dernière simulation de Monte Carlo du produit ; sans `paths`, pas de bloc Monte Carlo ni de distribution. La réponse est le PDF (`application/pdf`), nommé par `Content-Disposition` : `Phoenix_ASML.AS-SAP.DE-HO.PA_2026-12-11.pdf`. Les chiffres viennent du service de produit (même simulation de référence que `/price` et `/diagnosis`), le gabarit `app/templates/product_report.html` est rendu par Chromium sans interface (Playwright), un navigateur lancé par rapport. Erreurs : 422 pour des paramètres invalides (`detail` en liste de champs, comme `/price`) ou un produit impossible à calculer (`detail` en phrase) ; 503 si Chromium est introuvable, avec la commande d'installation. Le rapport comprend une partie « Détails par actif & corrélation » : fourchettes 52 et 4 semaines et moyennes mobiles 20 et 50 séances tirées de l'historique long, volatilités, PEG, note des analystes, potentiel, dividende, corrélation de chaque paire et sa lecture selon le mode de panier. La partie « Résultats simulés » met les indicateurs en cartes et trace les 100 premières trajectoires de la simulation de référence (gardées en mémoire avec elle), colorées par issue. Le PDF suit le rapport de référence du structureur en quatre parties, chacune sur une nouvelle page : page de garde (« Fundamentals », « Structured Products », « Product Analyzer Report », tickers, termes, dates) ; paramètres et diagnostic (profil et alertes, moyennes du panier dont le PEG, risque worst-of avec volatilité max, dispersion, stress récent, ratio de danger et score sur 100) ; détails par actif, simulation et résultats, échéancier, profil de remboursement, comparaison à des placements simples, distribution ; avertissement en paragraphes. Sur un Phoenix worst-of de trois valeurs avec 20 000 trajectoires : 4 à 10 s selon la machine, dont l'essentiel au lancement de Chromium, 9 pages.

## Terminal IA

L'onglet Terminal (spec `ai-terminal`) combine deux moteurs :

- **System One** prend les décisions rapides, en un appel parallèle à chaque étape : intention et spécialistes à lancer, besoin de données, besoin de pairs (`wants_peers`), maintien de chaque carte non épinglée (élaguée sous 0,45), puis inclusion, priorité et densité de chaque carte candidate. L'état de ces décisions porte le profil de l'utilisateur, un structureur de produits structurés actions (`USER_PROFILE`, dans `terminal_ui.py`). Le moteur est **Laya** (modèle local, par défaut) ou **TypeSafe Jev** (API hébergée), au choix par `SYSTEM_ONE`. Les deux reçoivent les mêmes questions (`noul`, `choice`, `score`) ; le scoring des news utilise le même moteur.
- **Claude** (Anthropic) rédige : le niveau rapide extrait les tickers et écrit la réponse en flux ; le niveau de raisonnement fait tourner les spécialistes (voir ci-dessous) en sortie structurée, en parallèle sauf en screening. Sur les modèles qui le permettent, un refus déclenche le repli côté serveur (`server-side-fallback`).

### Spécialistes

`terminal_agents.py` décrit chaque spécialiste en un seul endroit (spec `terminal-specialists`) : son identité, son profil (la question `needs_<nom>` posée à System One, activé à partir de 0,55), sa routine (étapes numérotées dans son prompt), les faits qu'il reçoit et sa sortie structurée.

| Spécialiste | Appelé pour | Faits reçus | Rubriques de sa carte |
|---|---|---|---|
| `market_strategist` | Vue descendante : régime macro, taux, banques centrales, appétit pour le risque, rotation entre régions et secteurs, allocation | `macro`, `breadth` (largeur de marché), `stocks`, `news`, `basket`, `basketMetrics`, `correlation` | — |
| `financial_analyst` | Valorisation face aux pairs, croissance, marges, bilan, free cash flow, consensus, états financiers, sélection sur les fondamentaux | `stocks`, `peers`, `financials`, `news`, `screen`, `dcfInputs` (1 à 3 valeurs), `basket`, `basketMetrics`, `correlation` | DCF (hypothèses refusées) |
| `technical_analyst` (expérimental) | Tendance, moyennes mobiles, momentum, supports et résistances, timing | `technicals` (indicateurs sur 2 ans de clôtures, récupérés à la demande), `stocks`, `basket`, `basketMetrics`, `correlation` | — |

Si System One n'active aucun spécialiste, l'intention choisit (`FALLBACK_AGENT`) : `macro` et `news` donnent le Market Strategist, `technical_analysis` le Technical Analyst, les autres le Financial Analyst. Les indicateurs techniques (`technicals.py` : moyennes mobiles 20/50/200, RSI 14 de Wilder, MACD 12/26/9, tendance, pivots) et la largeur de marché (`market_breadth`, médianes par marché et par secteur sur l'univers en cache) sont calculés en Python pur. Le Technical Analyst ne lit que les clôtures : ni volume, ni plus haut ou plus bas intraday.

Les spécialistes travaillent en équipe. Chacun reçoit un bloc `ÉQUIPE` (les autres spécialistes du tour et leur `role`), et une règle commune lui fait traiter sa part seulement, sans jamais dire qu'il ne peut pas faire ce qu'un autre traite. En screening, le Financial Analyst tourne d'abord. Le tour récupère alors 1 an de clôtures de chaque valeur de son panier (`BASKET_HISTORY`, cache à la demande de 24 h) ; les autres reçoivent ensuite ce panier (`basket`, ou les premières candidates s'il échoue) pour le commenter, et le Technical Analyst ses indicateurs techniques.

Les tableaux de valeurs (`DropScreenCard`, `BasketCard`, puis `FundamentalsTableCard`) passent toujours en tête des cartes du tour, quelle que soit leur priorité (`STOCK_TABLE_ORDER`). Ils ne montrent que les valeurs que vise la demande : un tableau de fondamentaux n'ajoute au plus 3 pairs que si `wants_peers` passe 0,5. Les pairs restent dans les faits du Financial Analyst.

Aucun LLM ne calcule de chiffre : les outils de `terminal_tools.py` lisent le cache SQLite (`universe_quotes`, fiches, données approfondies, macro, news) et ne lancent un fetch Yahoo borné (`with_retry`, verrou par clé, table `on_demand_cache`, fraîcheur 24 h) que pour les états financiers pluriannuels, l'historique 1, 2 ou 5 ans, l'historique complet (`max`) d'une valeur d'un panier construit, ou une fiche absente ou périmée. Les cartes (`terminal_ui.py`) sont validées strictement avant envoi et portent leur provenance.

Une demande qui ne cite aucune valeur et cherche des actions en baisse sans justification économique déclenche le screening de tout l'univers en cache (`screen_drops`, sans appel réseau). Le modèle rapide le détecte pendant le routage et en lit la période, la baisse minimale, les marchés, les secteurs et le nombre de valeurs voulu (`count`, de 1 à 10, 5 par défaut). L'outil garde les valeurs dont la croissance, la marge et le consensus tiennent, les compare à la médiane de leur secteur et transmet les 25 plus fortes baisses au Financial Analyst, qui en retient exactement `count`. La `DropScreenCard` n'affiche que ces valeurs (« N retenues sur M candidates ») ; si l'agent échoue, elle montre les `count` premières candidates.

### Panier construit

Une demande de panier (intention `basket`, spec `basket-analytics`) compose un panier équipondéré de 2 à 10 valeurs avant les spécialistes, puis active toujours le Financial Analyst. Le modèle rapide lit ses paramètres dans `RequestReading.basket_params` (`BasketParams` : `count`, 4 par défaut, `markets`, `sectors`, `vol30Min`, `vol30Max`, `solidFundamentals`, `correlation` `low|high|any`, `include`, `exclude`). Avec au moins 2 valeurs citées, le panier les prend dans l'ordre de citation (`build_basket`) ; une valeur hors univers est signalée, au-delà de 10 les suivantes sont ignorées. Sinon, `basket_candidates` filtre l'univers en cache et garde les 15 plus grandes capitalisations, et `propose_basket` choisit de façon gloutonne selon la préférence de corrélation, à partir des valeurs imposées. Un screening des baisses (`wants_screen`) garde la priorité.

Les calculs sont dans `basket.py`, en Python pur. Chaque valeur du panier a son historique complet (`history_long:{ticker}:max`, 24 h), lu ensuite par `long_series` (`max`, puis `5y`, `2y`, `1y`). On en tire :
- les volatilités 30, 90 et 252 séances ;
- la corrélation de chaque paire, sur 252 rendements quotidiens communs, ou sur 104 semaines de rendements hebdomadaires si le panier mêle `asia` à `us` ou `europe`. Une paire de moins de 60 rendements communs reste `null` ;
- la volatilité du panier, le plus haut historique et l'écart à ce plus haut, et les drawdowns maximaux sur 1 et 5 ans ;
- le verdict de fondamentaux sur six tests (`solid`, `mixed`, `fragile`, `unknown`).

La `BasketCard` porte ces lignes et les agrégats. Les spécialistes reçoivent `basket`, `basketMetrics` et `correlation`. Le Technical Analyst calcule ses indicateurs sur les 2 dernières années de la série complète, sans fetch de 2 ans à part.

Pour modifier un panier affiché, on ajoute, retire ou remplace une valeur. La valeur de remplacement prend la place de celle qu'elle remplace. Le tour récupère d'abord l'historique des valeurs ajoutées (`data_fetching`), puis recalcule le panier avec le même identifiant. Il résout de nouveau les visuels du canvas qui portent son `basketId`, en gardant leur `id`. Sous 2 valeurs, le panier et ses visuels sont retirés ; au-delà de 10, l'ajout est refusé.

Quand le canvas porte des cartes, le client envoie leur contenu complet (`cards[].content`). Le modèle rapide lit alors la demande face à ce canvas pendant le routage, en parallèle de System One, et en tire des modifications : lignes à retirer, garder ou ajouter, colonnes à ajouter ou retirer, tri, carte à supprimer. `terminal_edit.py` les applique sans LLM. Les lignes ajoutées et les nouvelles colonnes viennent des outils. La carte modifiée est revalidée, puis renvoyée en `card_ready` avec le même `id` ; une carte supprimée est renvoyée en `card_pruned`. Si la demande ne veut rien d'autre, le tour s'arrête là (intention `canvas_edit`, aucun agent) et la réponse décrit les changements.

### Visuels des spécialistes

Après son analyse, chaque spécialiste peut montrer ses propres visuels (spec `agent-visuals`). Le LLM ne fournit jamais de données : il choisit un modèle, ou en écrit un dans une grammaire déclarative, et Python résout chaque nombre depuis les faits du tour.

- **Grammaire** (`visual_grammar.py`) : un `VisualSpec` strict (`kind` parmi `line`, `bar`, `scatter`, `waterfall`, `heatmap`, `table`) se lie à un jeu de données du tour (`stocks`, `peers`, `basket`, `history`, `rsi`, `technicals`, `breadth`, `macro`, `financials`, `dcf`, `correlation`) par noms de champs. Le jeu `basket` ajoute aux indicateurs du Screener `vol90`, `vol252`, `fromAllTimeHigh`, `maxDrawdown1y`, `maxDrawdown5y` et `range52w`, à `null` pour le panier d'un screening. Le jeu `correlation` (matrice d'un panier construit) ne se rend qu'en `heatmap`, à échelle `diverging`, avec sa méthode et sa fenêtre en légende. Champ inconnu, HTML, données littérales et combinaisons non permises sont refusés avec leur motif (`describe_errors`). Limites : 5 séries, 40 points pour un nuage (3 au moins), 260 séances, carte de chaleur de 10 × 10 cellules (`MAX_HEATMAP`), tableau de 10 × 8. `resolve` produit le `ResolvedVisual` ; une valeur sans donnée est omise et nommée, et la troncature est signalée par `total`.
- **Bibliothèque** (`visual_library.py`, table `visual_templates`) : 15 modèles intégrés (`BUILTIN_TEMPLATES`, jamais écrits en base) : 3 pour le Market Strategist ; 4 pour le Technical Analyst, dont Plus haut historique et drawdowns ; 8 pour le Financial Analyst (3 de DCF, Marges, Multiples de valorisation, Chiffre d'affaires et free cash flow pour qu'il ait un visuel hors DCF, et Corrélations du panier, Volatilités du panier), plus les modèles créés à la volée, en `draft` puis `kept` si l'utilisateur les garde. Seuls les intégrés et les gardés sont proposés au choix ; les brouillons de plus de 30 jours sont purgés au démarrage.
- **Choix** : après les agents, en parallèle de la sélection GenUI, System One reçoit pour chaque spécialiste réussi une question `show_<id>` par modèle dont le jeu de données est présent, et une question `new_visual`. Les réponses classent les modèles sans les filtrer : le mieux classé qui a des données est toujours montré, le suivant seulement s'il atteint 0,5 (`VISUAL_THRESHOLD`), soit 2 `AgentVisualCard` au plus, placées après les tableaux de valeurs. Une ligne de cours à plusieurs séries (cours et moyennes) ne se résout que sur une valeur. Une carte lisant le jeu `dcf` est une opinion, les autres sont des faits. Pour un panier construit, « Corrélations du panier » (`BASKET_CORRELATION`) passe en tête du Financial Analyst quel que soit son classement, dès qu'une paire est connue ; une carte qui lit `basket` ou `correlation` porte le `basketId` du panier.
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
| `basket.py` | Panier construit : volatilités, corrélations, plus haut historique, drawdowns, verdict de fondamentaux, sélection par critères |
| `valuation.py` | DCF : entrées, bornes des hypothèses, projections, pont et sensibilité |
| `visual_grammar.py` | Grammaire des visuels des spécialistes et résolution contre les faits du tour |
| `visual_library.py` | Bibliothèque des modèles de visuels (intégrés, gardés, brouillons) |
| `terminal_ui.py` | Catalogue GenUI fermé (quinze cartes, dont `BasketCard` et `AgentVisualCard`, et `MentorCritiqueCard` conservée pour les anciennes vues), sélection par Jev, modèles des vues |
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

### Évaluation du routage

`python -m app.cli eval-routing [--file …]` interroge le moteur System One configuré sur `evals/routing_structurer.jsonl` : 52 demandes types de structureurs, dont des paniers de valeurs citées ou par critères, des suivis et modifications de panier (canvas dans l'état), des produits structurés, deux demandes d'explication en clair d'un produit affiché (intention `structuring`, cartes du produit gardées ; l'absence de nouvelle analyse relève de la lecture de la demande, couverte par `test_api_structurer.py`), des comparaisons pièges, des screenings, de la macro et des analyses de valeur. Chaque ligne a le format de `laya-train` (`state`, `questions`, `expected`) et un bloc `meta` (demande, fil, canvas, mode de panier attendu). La commande reconstruit l'état et toutes les questions du routage depuis `meta` avec le code du Terminal : un libellé modifié est évalué sans régénérer le fichier. Elle affiche le taux d'intentions correctes, le taux de maintien des cartes correct (élagage sous 0,45), la durée moyenne par appel et chaque erreur ; sans moteur joignable, elle sort avec le code 2.

Rapport avec Laya `multilingual` (CPU), le 3 décembre 2026 :

```
Demandes : 38
Intentions correctes : 13/38 (34%)
Maintien des cartes correct : 10/16 (62%) (élagage sous 0.45)
Durée moyenne par appel : 6.61 s
```

Erreurs d'intention :
- 14 demandes de panier sur 21 classées ailleurs, surtout en `general`, `technical_analysis`, `comparison` ou `macro` ;
- 4 analyses d'une valeur sur 4, en `technical_analysis`, `general` ou `basket` ;
- 2 comparaisons sur 5, et 2 questions macro sur 3, en `general` ;
- les 3 screenings classés `basket` ou `macro`. Pour eux, l'écart est sans effet : `wants_screen` prime sur l'intention.

Erreurs de maintien : les cartes du panier sont élaguées sur « Ajoute Airbus au panier » (0,02 et 0,08) et gardées sur les deux changements de sujet (0,95 à 1,00).

Essais, sans gain retenu :
- Libellés d'intention courts, ou en français : de 18 à 21 sur 38 quand on ne pose que les questions évaluées, mais 9 sur 38 dans l'appel réel, avec toutes les questions du routage. La réponse de Laya à `intent` dépend des autres questions du même appel : seul l'appel réel fait foi.
- Profil structureur (`USER_PROFILE`) retiré de l'état : 17 sur 38 dans l'appel réel, contre 13. La spec `ai-terminal` exige le profil, qui reste donc en place.
- Consigne de la question reformulée, état allégé des champs vides, trois formulations de `keep_card_*` : aucun gain.

Seuils inchangés : les réponses fausses de maintien sont aux extrêmes (0,02 ou 0,99), dans le mauvais sens, et aucun seuil ne les corrige.

Le modèle `multilingual` tel quel ne distingue pas ces intentions. La suite logique est un ré-entraînement par `laya-train`, avec ce jeu comme point de départ.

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

`GET /api/macro` alimente l'onglet Macro. Il renvoie `{ lastRefreshedAt, refreshing, valuation, markets, economy }`, dans l'ordre de l'onglet, chaque groupe sous la forme `{ id, label, series }` :
- 1 groupe de valorisation (5 indicateurs) ;
- 5 groupes de séries de marché (30 séries) ;
- 4 groupes d'indicateurs économiques (14 indicateurs).

La réponse pèse environ 490 Ko : 284 Ko pour les historiques de marché sur 1 an, et 185 Ko pour la valorisation, dont l'historique complet du CAPE (1 751 mois) et de l'Excess CAPE Yield. Chaque point de courbe est arrondi à 6 chiffres significatifs ; le dernier niveau et les variations gardent leur précision.

- **Série de marché** : `id`, `label`, `source` (`yahoo` ou `fred`), `unit`, `last`, `lastDate`, les variations `change1d`, `change1w`, `change1m`, `changeYtd`, `change1y`, `history` (1 an de `{ date, value }`), `dataStatus` et `asOf`.
  - `unit` vaut `price` (cours) ou `index` (VIX), avec des variations en % ; ou `rate` (taux, niveau en %) ou `spread` (écart de taux, niveau en points de %), avec des variations en points de base.
  - Taux réel (`DFII10`) et point mort (`T10YIE`) sont des `rate` ; pentes (`T10Y2Y`, `T10Y3M`) et écarts de crédit (`BAMLH0A0HYM2`, `BAMLC0A0CM`) des `spread`. Les écarts ICE n'ont que 3 ans d'historique sur FRED.
- **Indicateur économique** : `id`, `label`, `zone` (`us` ou `ea`), `frequency` (`monthly`, `quarterly`, `weekly` ou `policy`), `unit` (`percent`, `thousands`, `points`, `billions` ou `index`), `last` et `period`, `previous` et `previousPeriod`, `change`, `yearAgo`, `history` (2 ans) et `dataStatus`.
  - Pour un taux directeur (`policy`), `period` est la date du dernier changement, et `change` est en points de base.
  - Pour un indicateur hebdomadaire (`weekly`), `period` est la date de l'observation, `previous` l'observation précédente, et `yearAgo` l'observation 52 semaines plus tôt.
  - La liquidité nette de la Fed vaut, à chaque date du bilan : `WALCL` − `WTREGEN` (millions de $) − `RRPONTSYD` au plus tard ce jour-là (milliards de $). Elle est exprimée en milliards de dollars.
  - M2 est en glissement sur 1 an (`M2SL`). La règle de Sahm (`SAHMREALTIME`) et le NFCI sont publiés tels quels.
  - Une valeur dont la période de référence n'a pas été publiée vaut `null`. Par exemple, octobre 2025 manque sur FRED pour le CPI et le chômage américains : le glissement annuel du CPI d'octobre 2026 est donc incalculable.
- **Indicateur de valorisation** : `id`, `label`, `sources` (`fred`, `shiller`), `unit` (`ratio` ou `percent`), `frequency` (`monthly` ou `quarterly`), `decimals` (décimales d'affichage), `last` et `period`, `median` et `percentile`, `since`, `estimate`, `history` (tout l'historique), `dataStatus` et `asOf`.
  - CAPE et Excess CAPE Yield (en %) : lus tels quels dans le fichier de Robert Shiller, depuis 1881.
  - Indicateur de Buffett : `NCBEILQ027S` (actions des sociétés non financières, millions de $) / `GDP` (milliards de $), en %.
  - Q de Tobin : `NCBEILQ027S` / `TNWMVBSNNCB` (actif net de ces sociétés).
  - S&P 500 / M2 : cours mensuel moyen du fichier de Shiller / `M2SL`.
  - Un rapport ne porte que sur les périodes où ses deux termes sont connus.
  - `percentile` : part, arrondie, des valeurs antérieures strictement inférieures à la dernière. `median` : sur tout l'historique.
  - `estimate` (Buffett et Tobin seulement) vaut `{ value, date }` : la valeur officielle × la dernière clôture du S&P 500 / sa clôture au plus tard à la fin du trimestre. Sans ces deux clôtures dans l'historique du S&P 500 en cache, il vaut `null`.

**Sources et rythme** :
- Yahoo : 1 cotation groupée et 2 historiques groupés (2 ans) ;
- FRED : le CSV public de chaque série (`https://fred.stlouisfed.org/graph/fredgraph.csv?id=…`), sans clé, avec un user-agent générique, **une requête à la fois, espacées d'une seconde**. FRED coupe les rafales et les clients qui imitent un navigateur. Chaque identifiant distinct n'est demandé qu'une fois (26 requêtes : M2 et les actions des sociétés non financières servent à deux indicateurs).
- Robert Shiller (`source_shiller.py`), après FRED, en deux requêtes :
  - la page d'accueil de `shillerdata.com`, dont on lit le lien vers `ie_data.xls`, car l'adresse du fichier change à chaque publication ;
  - puis ce fichier (environ 1,6 Mo, lu avec `xlrd`). Les colonnes sont repérées par leurs en-têtes : `P`, `CAPE` (et non `TR CAPE`) et `Excess CAPE Yield`. La date `2026.1` est octobre 2026.
  - Une page sans lien, ou un fichier sans ces colonnes, ne fait échouer que le CAPE, l'Excess CAPE Yield et S&P 500 / M2 ; ils passent en `stale`.
- La valorisation est calculée en dernier. Elle lit le S&P 500 rafraîchi plus tôt dans le même passage.

Même règle de fraîcheur que l'univers : périmé après 24 h, rafraîchissement en arrière-plan, réponse immédiate avec `refreshing: true`, une série en échec garde ses valeurs en `stale`.

**Mesuré le 2026-12-04 sur le réseau réel** : `refresh macro` récupère les 49 séries en 38 s, sans échec ni coupure de FRED. Valeurs obtenues :
- CAPE de novembre 2026 : 39,4, au 98e centile depuis 1881 ;
- indicateur de Buffett du 2e trimestre 2026 : 255,0 % ;
- liquidité nette au 02/12/2026 : 5 774 Md$.

```powershell
curl "http://127.0.0.1:8000/api/macro"
```
