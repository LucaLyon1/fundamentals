# Fundamentals : plan et fonctionnement

Screener d'analyse fondamentale. L'utilisateur choisit un **marché**, puis un **indice**, et obtient un tableau de valeurs avec leurs données fondamentales et le consensus des analystes.

> Ce document est une synthèse. **Les specs OpenSpec (`openspec/`) ont toujours la priorité** sur ce document, sur les design.md et sur DESIGN.md.

## Architecture

```
Yahoo Finance ──(yfinance, 1×/24 h par marché)──► Backend FastAPI ──► cache SQLite
FRED (CSV publics, 1×/24 h) ─────────────────────────────┘
                                                        │
                                                        ▼
                                              API JSON (lecture seule)
                                                        │
                                                        ▼
                                              Frontend React + TS
```

- **Backend** : Python 3.12, FastAPI, yfinance, SQLite. Dossier `backend/`.
- **Frontend** : React, Vite et TypeScript. Dossier `frontend/`, qui suit la direction artistique de [DESIGN.md](DESIGN.md). Lancement : `.\start.ps1` à la racine ouvre trois fenêtres (Laya sur le port 8001 s'il est installé, l'API sur 8000, le frontend sur 5173) et le navigateur. À la main : l'API dans un terminal (`uvicorn app.main:app --reload` dans `backend/`), puis `npm run dev` dans `frontend/`, et ouvrir http://localhost:5173. Voir [frontend/README.md](frontend/README.md).
- **Pas de temps réel.** Toutes les requêtes sont servies depuis le cache, et ni Yahoo ni FRED ne sont appelés pendant une requête HTTP. Seule exception : un tour du Terminal peut lancer un fetch Yahoo borné (états financiers pluriannuels, historique 2 ou 5 ans, historique complet des valeurs d'un panier, fiche périmée), mis en cache SQLite 24 h.
- **IA (onglet Terminal)** : un moteur System One, **Laya** (modèle local servi par `laya-serve`, par défaut) ou TypeSafe **Jev** (`SYSTEM_ONE`), prend les décisions rapides (routage, élagage des cartes, sélection et densité de l'interface) ; **Claude** (Anthropic) rédige les analyses des agents et la réponse. Les clés restent dans `backend/.env`, jamais envoyées au front. Aucun LLM ne calcule de chiffre : toutes les valeurs des cartes viennent des outils Python sur le cache. Détail : [backend/README.md](backend/README.md#terminal-ia).
- **Trois sources** : Yahoo Finance pour tout ce qui est coté ; FRED (Réserve fédérale de Saint-Louis) pour les indicateurs économiques, des séries de taux et d'écarts et les agrégats de la valorisation ; le fichier `ie_data.xls` de Robert Shiller (shillerdata.com) pour le CAPE et l'Excess CAPE Yield. Chaque source est isolée dans son module (`source_yahoo.py`, `source_fred.py`, `source_shiller.py`).
- **Deux couches de données** :
  - **couche approfondie**, valeur par valeur (environ 4 appels Yahoo chacune) : le marché que l'utilisateur ouvre est rafraîchi d'un bloc, et les autres valeurs le sont au compte-gouttes, en arrière-plan. Elle sert le Dashboard, les Secteurs, le Calendrier et la page d'une valeur ;
  - **couche légère** de tout l'univers (542 valeurs) : une cotation groupée et 28 historiques groupés, soit 29 requêtes. Elle porte valorisation, consensus, volatilités, performances et capitalisation en euros, et servira le Screener. Les deux couches sont rangées dans des tables séparées.

## Marchés et indices

| Marché | Indices |
|---|---|
| `us` (États-Unis) | `sp100` (S&P 100), `nasdaq100` (Nasdaq 100) |
| `europe` (Europe) | `eurostoxx50` (Euro Stoxx 50), `ftse100` (FTSE 100) |
| `asia` (Asie) | `nikkei225` (Nikkei 225) |

- On consulte toujours **un indice à la fois**. Il n'y a pas de vue fusionnée d'un marché.
- La composition de chaque indice est une liste CSV versionnée dans le projet. Elle se met à jour à la main.
- Une valeur peut appartenir à deux indices, par exemple `AAPL`. Elle figure alors dans les deux, avec les mêmes données, et son champ `indices` vaut `["sp100", "nasdaq100"]`.
- Le marché est défini par la place de cotation. ASML, cotée au Nasdaq, fait donc partie de `us`.
- Le marché US compte 167 valeurs distinctes : 101 + 101 constituants, dont 35 communs aux deux indices.

## Données d'une valeur

| Champ | Contenu |
|---|---|
| `ticker`, `name`, `sector`, `currency`, `indices` | Identité. La devise est celle de Yahoo : Londres cote en pence (`GBp`). |
| `pe`, `eps` | P/E et EPS trailing, sur les 12 derniers mois. |
| `peg`, `marketCap` | La capitalisation est dans la devise locale, sans conversion. |
| `dividendYield` | Rendement en %. **0 si la société ne verse pas de dividende**, `null` si la donnée est inconnue. |
| `exDividendDate` | La dernière date connue de Yahoo, qui peut être passée. |
| `recommendationScore` | Score moyen, de 1 (strong buy) à 5 (strong sell). |
| `recommendationLabel` | Étiquette dérivée du score : < 1,5 `strong_buy`, < 2,5 `buy`, < 3,5 `hold`, < 4,5 `sell`, sinon `strong_sell`. |
| `recommendationBreakdown`, `analystCount` | Votes du mois (strongBuy, buy, hold, sell, strongSell). Ils alimenteront la barre de consensus colorée. |
| `targetPrice` | Objectif de cours moyen des analystes. |
| `lastClose`, `lastCloseDate` | Clôture de la dernière séance terminée. C'est le cours « At close » de Yahoo ; le « Previous Close » de Yahoo correspond, lui, à la séance d'avant. |
| `dayChange`, `dayChangePct` | Variation du jour : la dernière clôture rapportée à celle de la séance précédente, en valeur et en %. `null` s'il y a moins de deux séances closes. |
| `upside`, `upsidePct` | `target − close` et `(target / close − 1) × 100`. |
| `vol10`, `vol20`, `vol30`, `vol50` | Volatilité historique annualisée en % : écart-type des N derniers rendements log × √252. Le champ est `null` si l'historique est trop court. |
| `vol252` | Volatilité 1 an, même calcul sur 252 séances : celle du pricing de la Structuration. Calculée par la couche légère de l'univers (2 ans d'historique) et reprise dans les lignes d'un indice, dont la fiche n'a que 6 mois. |
| `nextEarningsDate` | Prochaine date de résultats, aujourd'hui ou plus tard. |
| `dataStatus`, `asOf` | Statut de la donnée (`ok`, `stale` ou `unavailable`) et date de la dernière récupération réussie. |

Un champ manquant vaut `null` et ne fait jamais échouer la fiche.

## Fraîcheur et rafraîchissement

- **Un marché est rafraîchi d'un bloc.** On récupère toutes les valeurs de ses indices, chacune une seule fois. Ouvrir le Nasdaq 100 rafraîchit donc aussi le S&P 100.
- **Les données sont périmées au bout de 24 h.** La requête suivante lance alors un rafraîchissement en arrière-plan et répond **immédiatement** avec le cache existant, accompagné de `refreshing: true`.
- **Au premier lancement**, le cache est vide. L'API renvoie les noms des valeurs sans leurs données, avec `refreshing: true`. Le chargement complet d'un marché prend environ 30 s (mesuré : 27 s pour les 167 valeurs US).
- **L'affichage est progressif.** Chaque valeur est visible dans l'API dès qu'elle est récupérée. Le front interroge l'API toutes les 2 à 3 s tant que `refreshing` vaut `true`, et les lignes se remplissent au fur et à mesure. Tant qu'une ligne n'a pas de données, elle affiche des cellules en chargement (skeleton).
- **Yahoo est ménagé** : 4 requêtes en parallèle au maximum, et jusqu'à 3 tentatives avec un délai croissant en cas de rate-limit.
- **Un échec ne bloque pas le marché.** Une valeur en échec garde sa fiche précédente (statut `stale`), ou reste vide si elle n'a jamais été récupérée (statut `unavailable`).
- **On ne récupère valeur par valeur que le marché que l'utilisateur ouvre, au moment où il l'ouvre.** Enchaîner les trois marchés déclenche un rate-limit de Yahoo qui dure plusieurs minutes. La couche légère de l'univers échappe à cette règle : ses appels groupés ne font qu'une trentaine de requêtes.
- **Commande pour rafraîchir un marché à la main** : `python -m app.cli refresh <us|europe|asia>`. L'option `all` existe, mais elle est à éviter pour la même raison. `python -m app.cli refresh universe` rafraîchit la couche légère, `python -m app.cli refresh macro` les données macro, `python -m app.cli refresh news` les actualités marché.
- **Couche légère de l'univers** : même règle de 24 h et même réponse immédiate avec `refreshing: true`, avec son propre verrou. Ses requêtes partent l'une après l'autre. Si la cotation échoue, rien n'est écrit ; si un paquet d'historiques échoue, seules ses 20 valeurs passent en `stale`.
- **Compte-gouttes** : le serveur rafraîchit en arrière-plan les fiches complètes de tout l'univers, une valeur toutes les 3 s (`FUNDAMENTALS_TRICKLE_INTERVAL`, 3 au minimum), soit environ 30 min pour un passage complet. Il prend d'abord les valeurs jamais récupérées, puis les plus anciennes, et ne reprend pas une fiche de moins de 24 h. Il se suspend pendant un rafraîchissement de marché, et 10 min après une limitation de débit persistante. `FUNDAMENTALS_TRICKLE=off` le désactive.

## API

| Endpoint | Réponse |
|---|---|
| `GET /api/markets` | Les marchés, leurs indices et le nombre de valeurs par indice. |
| `GET /api/markets/{market}/indices/{index}/stocks` | `{ market, index, lastRefreshedAt, refreshing, total, okCount, lastCloseDate, summary, sectors, matchCount, stocks: [...] }` |

- **Recherche et filtres côté serveur** : paramètres facultatifs, appliqués à tout l'indice avant le tri et la pagination :
  - `q` : texte cherché dans le nom et le ticker, sans casse ni accents, 100 caractères au plus ;
  - `sector` : un secteur, paramètre répétable ;
  - `consensus` : une étiquette, de `strong_buy` à `strong_sell`, paramètre répétable ;
  - `positiveUpside=true` : seulement les valeurs dont le potentiel est strictement positif.

  Les valeurs d'un paramètre répété s'additionnent (OU), et les paramètres différents se cumulent (ET). `matchCount` est le nombre de valeurs retenues.
- **Tri et pagination côté serveur** : paramètres facultatifs `sort` (une clé de fiche), `order` (`asc` ou `desc`), `offset` et `limit` (1 à 500). Le tri porte sur la liste filtrée, avant la pagination, et les valeurs absentes restent en fin de liste. Sans paramètre, la réponse contient toutes les valeurs, dans l'ordre de l'indice.
- **Le front charge 20 lignes**, puis 20 de plus à chaque clic. Chaque requête repart de l'offset 0 avec `limit` = lignes chargées. Modifier un filtre ramène à 20 lignes.
- **Métadonnées sur tout l'indice**, quels que soient la page et les filtres :
  - `total` ;
  - `okCount`, les valeurs au statut `ok`, pour la progression ;
  - `lastCloseDate`, la dernière clôture ;
  - `summary` ;
  - `sectors`, les secteurs de l'indice et leur nombre de valeurs, pour les pastilles de filtre.
- **`summary`** contient les moyennes à parts égales de toutes les valeurs de l'indice, chacune avec son décompte :
  - PER : moyenne harmonique des PER positifs ;
  - rendement : 0 % compté, inconnu exclu ;
  - score de consensus, avec son étiquette ;
  - Vol. 30 j ;
  - potentiel.
- Une erreur 422 est renvoyée si un paramètre est invalide.
- Une erreur 404 est renvoyée si le marché est inconnu ou si l'indice n'appartient pas au marché.

| Endpoint | Réponse |
|---|---|
| `GET /api/markets/{market}/indices/{index}/sectors` | `{ market, index, refreshing, sectors: [{ name, count, weight, dayChangePct, summary }] }` : l'onglet Secteurs. |

- **Mêmes filtres** que la liste des valeurs (`q`, `sector`, `consensus`, `positiveUpside`), et mêmes erreurs 422 et 404.
- **Agrégats** : ils portent sur les valeurs du secteur retenues par les filtres, et `summary` se calcule comme la synthèse de l'indice. Un secteur sans valeur retenue est absent.
- **`weight`** : la capitalisation de ces valeurs, en % de celle de **tout l'indice**, filtres ignorés. Les valeurs cotées dans une autre devise que celle de l'indice en sont exclues.

| Endpoint | Réponse |
|---|---|
| `GET /api/markets/{market}/indices/{index}/calendar` | `{ market, index, refreshing, from, to, events: [{ date, type, stock }] }` : l'onglet Calendrier corporate. |

- **`days`** : 7, 30 ou 90, 30 par défaut ; une autre valeur donne 422. `from` est la date du jour à Paris, et `to` vaut `from` + `days` − 1.
- **Événements** : `earnings` (depuis `nextEarningsDate`) et `exDividend` (depuis `exDividendDate`, seulement si la date est à venir), sur les valeurs retenues par les filtres (`q`, `sector`, `consensus`, `positiveUpside`).
- **Tri** : par date, capitalisation décroissante, puis résultats avant détachement.

| Endpoint | Réponse |
|---|---|
| `GET /api/stocks/{ticker}` | `{ market, indices, lastRefreshedAt, refreshing, stock, history, details, consensusTrend, targetRange, news, revisions }` : tout ce qu'affiche la page d'une valeur. Les actualités (6 h) sont récupérées en arrière-plan à l'ouverture de la page ; les révisions (`{ votes }`) sont calculées sur le cache. |

- **`history`**, **`details`**, **`consensusTrend`** et **`targetRange`** : clôtures des 6 derniers mois, données approfondies (croissance, marges, ROE, dette, trésorerie, free cash flow, bêta, plus haut et plus bas sur 52 semaines), votes des 4 derniers mois et fourchette des objectifs.
  - Ils sont enregistrés au rafraîchissement du marché, à partir des réponses Yahoo déjà téléchargées : aucun appel de plus.
  - Ils sont vides tant que le marché n'a pas été rafraîchi depuis leur ajout (le 27/11/2026).
- **`news`** : les 10 dernières actualités. C'est le seul appel Yahoo supplémentaire.
  - L'appel est fait en arrière-plan à l'ouverture de la page, si les actualités manquent ou datent de plus de 6 h.
  - Après un échec, on attend 15 min avant de réessayer.
  - Le front interroge l'API toutes les 2,5 s tant que `news.refreshing` vaut `true`.

| Endpoint | Réponse |
|---|---|
| `GET /api/universe` | `{ lastRefreshedAt, refreshing, total, okCount, fx, deep, stocks }` : la couche légère des 542 valeurs, triées par ticker, sans pagination. |

- **Champs d'une valeur** : identité (`ticker`, `name`, `market`, `indices`, `currency`), `marketCap` et `marketCapEur`, `pe`, `forwardPe`, `priceToBook`, `dividendYield`, `recommendationScore` et `recommendationLabel`, `nextEarningsDate`, `lastClose` et `lastCloseDate`, `dayChangePct`, `vol10`, `vol30`, `vol50`, `perf1m`, `perf3m`, `fromHigh52w`, `fromLow52w`, `fromMa200`, `dataStatus` et `asOf`.
- **`fx`** : `{ date, rates: { USD, GBP, JPY } }`, les unités de chaque devise pour 1 €, au taux du rafraîchissement. Toute interface qui affiche un montant en euros peut indiquer le taux et sa date.
- **Pence** : Yahoo publie en livres la capitalisation des valeurs cotées en `GBp`. On lui applique donc le taux GBP.
- **`deep`** : `{ fresh, total, running }`, le nombre de valeurs dont la fiche complète a moins de 24 h, et l'état du compte-gouttes (actif, ou désactivé ou en pause après une limitation).

| Endpoint | Réponse |
|---|---|
| `POST /api/screener` | `{ total, matchCount, missingData, universe, stocks }` : l'onglet Screener, sur les 542 valeurs. Avec `view = "points"`, `points` (`{ ticker, name, peg, vol252 }` de toutes les valeurs retenues, sans tri ni pagination) remplace la page de valeurs : la carte PEG × Vol. |

- **Corps** : `{ match, criteria, sort, order, offset, limit }`. `match` vaut `all` (tous les critères) ou `any` (au moins un). Au plus 20 critères :
  - numérique : `{ kind: "range", metric, min, max }`, une borne au moins, bornes incluses, dans l'unité de l'API (% ; euros pour `marketCapEur` ; ratio brut) ;
  - de liste : `{ kind: "list", field, values }`, sur `market`, `index`, `sector` ou `consensus`.
- **Catalogue** : 16 indicateurs de la couche légère (`marketCapEur`, `dayChangePct`, `pe`, `forwardPe`, `priceToBook`, `dividendYield`, `recommendationScore`, `vol10`, `vol30`, `vol50`, `vol252`, `perf1m`, `perf3m`, `fromHigh52w`, `fromLow52w`, `fromMa200`) et 11 de la dernière fiche complète (`peg`, `upsidePct`, `analystCount`, `revenueGrowth`, `earningsGrowth`, `grossMargin`, `operatingMargin`, `profitMargin`, `returnOnEquity`, `debtToEquity`, `beta`). PER, rendement et score viennent de la couche légère, la plus fraîche.
- **Données manquantes** : une donnée inconnue ne remplit jamais un critère. `missingData` compte les valeurs écartées dont au moins un critère n'a pu être évalué.
- **Tri et pagination** : `sort` = `name` ou un indicateur (`marketCapEur` par défaut), `order` (`desc` par défaut), valeurs absentes en fin de liste ; `limit` de 1 à 500 (20 par défaut).
- **`universe`** : `{ lastRefreshedAt, refreshing, fx, deep }`, comme `GET /api/universe`. Le front réinterroge toutes les 2,5 s tant que `refreshing` vaut `true`.
- Une erreur 422 est renvoyée pour un indicateur, un champ, un marché, un indice ou un consensus inconnu, des bornes absentes ou inversées, plus de 20 critères ou un `limit` hors de 1 à 500.
- Une erreur 404 est renvoyée pour un ticker absent des listes d'indices.

| Endpoint | Réponse |
|---|---|
| `GET /api/macro` | `{ lastRefreshedAt, refreshing, valuation, markets, economy }` : l'onglet Macro. |

- **`markets`** : 5 groupes, 26 séries (indices actions, taux américains, devises et crypto, matières premières, risque). Chaque série porte son niveau et sa date, les variations 1 j, 1 sem., 1 mois, YTD et 1 an (en % pour les cours, en points de base pour les taux et écarts de taux) et son historique sur 1 an.
- **`economy`** : 3 groupes, 10 indicateurs (croissance et emploi, inflation, politique monétaire), avec dernière valeur et période, précédente, écart, valeur d'il y a un an et historique sur 2 ans. L'inflation est un glissement sur 1 an, les créations d'emplois une variation mensuelle ; pour un taux directeur, la période est la date du dernier changement.
- **Sources** : Yahoo (1 cotation et 2 historiques groupés) et FRED (13 CSV, une requête à la fois, espacées d'une seconde : FRED coupe les rafales). Environ 20 s en tout.
- **Fraîcheur** : 24 h, rafraîchissement en arrière-plan, réponse immédiate avec `refreshing: true`, une série en échec garde ses valeurs (`stale`). Le front réinterroge toutes les 2,5 s tant que `refreshing` vaut `true`.
- **Donnée non publiée** : octobre 2025 manque sur FRED pour le CPI et le chômage américains. Le glissement annuel du CPI d'octobre 2026 est donc incalculable, et l'onglet montre septembre 2026, avec sa période.

| `GET /api/news` | `{ lastRefreshedAt, refreshing, totalCount, matchCount, items }` : l'onglet News (en anglais, filtré par importance). |

- **Sources** : proxies Yahoo Finance (indices, taux, matières premières, dollar) et flux RSS financiers publics (Fed, BCE, médias financiers), dédupliqués par URL canonique et similarité de titre.
- **Scoring** : classement et note d'importance de 1 à 5 par le moteur System One (Laya local par défaut, ou TypeSafe Jev), avec repli déterministe.
- **Fraîcheur** : 2 h, rafraîchissement non bloquant en arrière-plan, délai de 15 min après échec total. CLI : `python -m app.cli refresh news`.

| Endpoint | Réponse |
|---|---|
| `GET /api/terminal/status` | `{ anthropicConfigured, jevConfigured, ready, fastModel, reasoningModel, jevModel, systemOne, layaUrl }` : état des moteurs IA, sans aucun secret. `jevConfigured` et `jevModel` portent sur le moteur System One choisi (`systemOne`) ; avec Laya, `jevConfigured` dit si le serveur local répond. |
| `POST /api/terminal/stream` | Flux `text/event-stream` d'un tour du Terminal. |
| `GET` / `POST /api/terminal/views`, `GET` / `PATCH` / `DELETE /api/terminal/views/{id}` | Vues sauvegardées en SQLite : titre, fil de conversation, cartes et épinglages. |
| `GET /api/terminal/visuals/templates`, `POST …/{id}/keep`, `DELETE …/{id}` | Bibliothèque des visuels des spécialistes : modèles intégrés et gardés, garder un modèle créé à la volée, retirer un modèle gardé (409 pour un intégré). |

- **Corps du flux** : `{ prompt, history, cards, context }` : la demande (2 000 caractères au plus), les 40 derniers messages, l'état du canvas (`id`, `type`, `title`, `pinned`, `subjects` de chaque carte) et le contexte d'une passerelle (`source` : `stock`, `screener`, `macro` ou `news`, et ses tickers).
- **Pipeline** : le moteur System One (Laya ou Jev) route (intention, agents, besoin de données, maintien de chaque carte non épinglée) ; les outils lisent le cache et lancent au besoin un fetch Yahoo borné ; les spécialistes **Market Strategist** (vision descendante : régime, appétit pour le risque, rotation), **Financial Analyst** (comptes, valorisation face aux pairs, consensus) et **Technical Analyst** (expérimental, sur les clôtures quotidiennes : tendance, moyennes mobiles, RSI, MACD, supports et résistances) tournent en parallèle sur Claude, chacun avec son identité, son profil et sa routine ; le moteur lit chaque profil pour décider qui appeler, et les pairs ne sont ajoutés que si la demande les veut ; il choisit aussi les cartes candidates à afficher, leur priorité et leur densité, et classe les visuels de la bibliothèque de chaque spécialiste (le mieux classé est toujours montré, un second s'il est pertinent) ; Claude rédige la réponse.
- **Événements** : `routing`, `card_pruned`, `data_fetching`, `agent_started`, `agent_completed`, `ui_selecting`, `visual_building`, `card_ready`, `visual_failed`, `message_delta`, `done` et `error` (avec `variable` quand une clé manque).
- **Screening des baisses** : sans valeur citée, le modèle léger dit pendant le routage si la demande cherche des valeurs en baisse sans justification économique. L'outil parcourt alors tout l'univers en cache : baisse d'au moins 10 % sur 3 mois (ou selon la demande), chiffre d'affaires et bénéfices en croissance, marge opérationnelle positive, consensus à l'achat avec au moins 10 % d'upside, médianes du secteur et du marché pour comparer. Le Financial Analyst en tire un panier d'exactement le nombre demandé (5 par défaut, 10 au plus), et la carte ne montre que ces valeurs, avec leur capitalisation. Le tour récupère ensuite 1 an de clôtures du panier pour le Technical Analyst.
- **Panier construit** : une demande de panier pour un produit structuré (worst-of, autocall) compose un panier équipondéré de 2 à 10 valeurs avant les spécialistes : les valeurs citées dans leur ordre, ou, sans elles, une proposition tirée de l'univers selon les critères lus par le modèle léger (marchés, secteurs, volatilité, fondamentaux solides, corrélation faible ou forte). Python récupère l'historique complet (`max`) de chaque valeur, puis calcule les volatilités 30, 90 et 252 jours, les corrélations par paire, la volatilité du panier, l'écart au plus haut historique, les drawdowns sur 1 et 5 ans et un verdict de fondamentaux sur six tests. La carte « Panier » vient en tête des valeurs ; le Financial Analyst juge le panier et montre d'abord la carte de chaleur « Corrélations du panier ». Ajouter, retirer ou remplacer une valeur recalcule le panier et ses visuels sur place. Le profil de l'utilisateur (structureur) est donné au moteur System One à chaque routage.
- **Produit structuré** : une demande de produit (Autocall Phoenix, Athena, reverse convertible à barrière, note à capital protégé) suit l'intention `structuring` : le panier est composé comme ci-dessus (ou une seule valeur), le modèle léger lit les paramètres, et chaque paramètre absent prend une valeur par défaut que la term sheet nomme. Python simule 5 000 trajectoires neutres au risque (graine fixe, volatilités 1 an, corrélations et dividendes du panier, taux sans risque de la devise), calcule le coupon au pair (ou la participation), les probabilités de rappel, de coupon et de perte en capital, et cinq scénarios de stress. Trois cartes : term sheet en tête du canvas, remboursement à maturité, stress, chacune avec la mention de simulation indicative. Le Structureur commente le produit. « Baisse la barrière à 50 % » recalcule les trois cartes sur place ; modifier le panier aussi.
- **Analyses du produit** : chaque produit est accompagné de trois cartes de plus. Le backtest relance le produit chaque semaine de l'historique commun du panier, au coupon de la term sheet, et met ses fréquences de rappel et de perte en regard des probabilités simulées (52 lancements au moins, sinon la réponse dit pourquoi). La grille donne le coupon au pair (ou la participation) et la probabilité de perte sur 5 barrières (ou planchers) × 5 maturités, la case du produit égale à la term sheet. Les sensibilités chiffrent ±10 points de corrélation, ±2 points de volatilité, ±0,5 point de dividende, puis +2 points de volatilité par sous-jacent pour nommer celui qui fait le prix. « Quelle barrière me donne 8 % ? » cherche la valeur la plus protectrice d'une barrière, de la maturité ou du plancher qui atteint la cible, puis ajuste le produit sur place ; hors d'atteinte, le produit reste inchangé et la réponse donne le meilleur résultat.
- **Modification du canvas** : une demande qui porte sur les cartes affichées (retirer ou ajouter des lignes, des colonnes, trier, supprimer une carte) les modifie sur place, sans agent ni nouvelle carte. Le modèle léger lit la demande face au contenu des cartes ; le code applique les changements et revalide la carte.
- **Visuels des spécialistes** : chaque spécialiste a une bibliothèque de modèles (trois intégrés pour le Market Strategist, huit pour le Financial Analyst, quatre pour le Technical Analyst, plus ceux que l'utilisateur garde). Un modèle est une spécification déclarative validée (ligne, barres, nuage avec quadrants, cascade, carte de chaleur, tableau) liée aux faits du tour par noms de champs ; Python en résout chaque nombre. Sans modèle adapté, le spécialiste en écrit un, affiché pendant le tour derrière une carte de chargement, puis gardé ou non par l'utilisateur.
- **DCF** : pour 1 à 3 valeurs, le Financial Analyst ne choisit que les hypothèses (croissance, marge de free cash flow, WACC, croissance terminale), bornées ; Python calcule le pont de valorisation et une sensibilité 5 × 5. Ses visuels sont des opinions.
- **Cartes** : un catalogue fermé de quatorze types (`AgentVisualCard` pour les visuels des spécialistes, `KpiStripCard`, `FundamentalsTableCard`, `PriceChartCard`, `ConsensusCard`, `FinancialStatementsCard`, `MacroContextCard`, `MarketBreadthCard`, `TechnicalSnapshotCard`, `RiskProfileCard`, `NewsImpactCard`, `DropScreenCard`, `ThesisSynthesisCard`, `MentorCritiqueCard`, cette dernière gardée pour les vues sauvegardées), validé strictement avant envoi. Chaque carte porte sa `provenance` (`sources`, `asOf`, `stale`) et sa nature : faits vérifiés ou opinion IA.

- La documentation interactive est disponible sur `/docs`, une fois le serveur lancé.

## Feuille de route

| # | Change | Contenu | Statut |
|---|---|---|---|
| 1 | `add-market-data-layer` | Backend : données, calculs, cache, API | **Fait** (archivé le 2026-11-27) |
| 2 | Tableau screener | Sélecteur marché puis indice, tableau avec toutes les colonnes, barre de consensus, chargement progressif. Une infobulle par colonne explique l'importance de l'indicateur et nos choix le concernant. Skeleton en basse priorité. | **Fait** (archivé le 2026-11-27) |
| 3 | `add-search-filters` | Recherche par nom ou ticker, filtres simples (secteur, consensus, potentiel positif) appliqués par le serveur à tout l'indice. Les filtres avancés (plages de valeurs) restent à proposer. | **Fait** (archivé le 2026-11-30) |
| 4 | Résumé agrégé, couleurs et pagination | Bandeau de moyennes (PER, rendement, consensus, Vol. 30 j, potentiel) sur tout l'indice. Une société sans dividende compte pour 0 %, car on simule un portefeuille ; un rendement inconnu est exclu. S'y ajoutent la colonne Var. j, l'échelle de couleur des valeurs connotées, et le tri et la pagination par 20 côté serveur. | **Fait** (archivé le 2026-11-27) |
| — | `add-tabs-sectors` | Onglets Dashboard et Secteurs sous la synthèse, avec une URL par onglet. L'onglet Secteurs montre une ligne par secteur : poids, variation du jour et moyennes de la synthèse, avec les filtres en cours. Un clic sur un secteur ouvre le Screener filtré. | **Fait** (archivé le 2026-11-30) |
| 5 | `add-corporate-calendar` | Onglet Calendrier corporate : résultats et ex-dividendes à venir, par jour, sur 7, 30 ou 90 jours, avec les filtres en cours. | **Fait** (archivé le 2026-12-01) |
| 6 | Page d'une valeur | Page `/valeur/{ticker}`, ouverte depuis le tableau : indicateurs, graphique de cours sur 6 mois, évolution du consensus et fourchette des objectifs, données approfondies colorées, actualités. Le retour au tableau conserve l'indice, le tri et les lignes chargées. | **Fait** (archivé le 2026-11-27) |
| 7 | Lisibilité | Échelle typographique relevée d'un cran, trois niveaux de titre (section, groupe, paire) et espacements desserrés. | **Fait** (archivé le 2026-11-30) |
| 8 | `summary-buy-count` | La tuile Consensus de la synthèse devient « Au moins Buy » : le nombre de valeurs dont le consensus est Buy ou Strong Buy. | **Fait** (archivé le 2026-12-01) |
| 8b | `refine-table-dates` | DIV% non coloré, dates au format « 11 dec 27 », tableaux en 13 px avec 24 px entre colonnes. | **Fait** (archivé le 2026-12-01) |
| 8c | `compact-market-cap` | Capitalisation compacte dans chaque cellule (« 5,17 T$ », « 84,3 Md€ »), avec unité et symbole de la devise ; en-tête « Cap. » sans unité. | **Fait** (archivé le 2026-12-01) |
| 9a | `add-universe-refresh` | Couche légère de tout l'univers (542 valeurs) par appels groupés, soit une trentaine de requêtes par jour : cotation, valorisation, consensus, volatilités, performances, capitalisation en euros et taux de change. | **Fait** (archivé le 2026-12-01) |
| 9b | `add-deep-data-trickle` | Fiches complètes de tout l'univers rafraîchies au compte-gouttes en arrière-plan : une valeur toutes les 3 s, pause pendant un rafraîchissement de marché ou après une limitation. | **Fait** (archivé le 2026-12-01) |
| 9c | `add-stock-screener` | Onglet Screener (`/screener`, 2e onglet) sur tous les marchés : constructeur de critères (plages, listes, ET / OU) sur 26 indicateurs, montants en euros toujours indiqués, valeurs écartées faute de données signalées. | **Fait** (archivé le 2026-12-01) |
| 9d | `add-screener-presets` | Six screens prédéfinis (Value, Rendement, GARP, Momentum, Qualité, Plébiscitées), et screens enregistrés dans le navigateur (`localStorage`, 50 au plus). Le 2026-12-01, sur l'univers réel, chaque screen prédéfini retient des valeurs : de 38 (Rendement) à 214 (Plébiscitées). | **Fait** (archivé le 2026-12-01) |
| 10 | `add-macro-dashboard` | Onglet Macro (`/macro`, dernier onglet) : 26 séries de marché (indices, taux, devises, matières premières, risque) et 10 indicateurs économiques (croissance, inflation, taux directeurs), avec variations, courbes et infobulles. Deuxième source de données : FRED. | **Fait** (archivé le 2026-12-02) |
| 11 | `add-market-news` | Onglet News (`/news`, en anglais) : agrégation marché (proxies Yahoo + RSS), déduplication, scoring Jev/déterministe, cache SQLite 2 h, liens vers `/valeur/{ticker}` et passerelle Terminal. | **Fait** (archivé le 2026-12-02) |
| 12 | `add-ai-terminal` | Onglet Terminal (`/terminal`, dernier onglet) : espace conversationnel où Jev route chaque demande et choisit les cartes, et où trois agents Claude (Analyst, Economist, Trader Mentor) analysent des faits issus du cache. Canvas de cartes typées (faits vérifiés ou opinion IA), épinglage et élagage, vues sauvegardées, passerelles depuis une valeur, le Screener, Macro et News. | **Fait** (archivé le 2026-12-02) |
| 13 | `add-specialist-agents` | Trois spécialistes remplacent les agents du Terminal : Market Strategist, Financial Analyst et Technical Analyst (expérimental), chacun avec identité, profil de routage et routine. Cartes Largeur de marché et Indicateurs techniques ; tableaux limités aux valeurs demandées. | **Fait** (archivé le 2026-12-03) |
| 14 | `add-agent-visuals` | Visuels des spécialistes : bibliothèque de modèles par spécialiste, choix par System One, grammaire déclarative validée, modèles créés à la volée avec carte de chargement et approbation de l'utilisateur. DCF calculé en Python sur les hypothèses du Financial Analyst. | **Fait** (archivé le 2026-12-03) |
| 15 | `add-analyst-revisions` | Section « Révisions des analystes » de la page d'une valeur : variation des votes depuis 1 et 3 mois, actions des courtiers sur 30 et 90 jours (relèvements, abaissements, objectifs), révisions du BPA attendu sur 7, 30 et 90 jours. Récupérées à la demande, gardées 24 h. | **Fait** (archivé le 2026-12-03, essai réel à faire) |
| 16 | `add-basket-analytics` | Panier construit du Terminal pour les produits structurés : valeurs citées ou proposition par critères, historique complet, volatilités, corrélations, drawdowns, verdict de fondamentaux. Carte « Panier », modèles de panier dans la bibliothèque (corrélations, volatilités, drawdowns), modification sur place. Évaluation du routage (`eval-routing`). | **Appliqué** (essai réel à faire, puis archivage) |
| 17 | `redesign-macro-dashboard` | Onglet Macro en tableau de bord de sept cartes plein écran : CAPE de Shiller, indicateur de Buffett, Q de Tobin, S&P 500 / M2 (centile, jauge, historique), courbe des taux (aujourd'hui, 1 mois, 1 an), VIX et écart high yield ; un ton par carte (cher ou stressé en rouge). Côté données, 13 séries de plus (49 en tout, servies au Terminal) : valorisation, taux réel, point mort, pente 10 ans – 3 mois, spread IG, règle de Sahm, liquidité nette de la Fed, M2, NFCI. Troisième source : Robert Shiller. | **Fait** (archivé le 2026-12-04) |
| 18 | `add-product-structurer` | Produit structuré du Terminal sur le panier construit : intention `structuring`, Autocall Phoenix, Athena, reverse convertible à barrière, note à capital protégé ; paramètres lus dans la demande avec valeurs par défaut ; Monte Carlo neutre au risque à graine fixe, coupon au pair, probabilités, stress ; cartes term sheet, remboursement à maturité et stress ; spécialiste Structureur ; ajustement sur place. | **Archivé** |
| 19 | `add-product-analytics` | Analyses du produit structuré : backtest sur dates de lancement hebdomadaires, grille coupon au pair × barrière et maturité, solveur inverse (« Quelle barrière me donne 8 % ? »), sensibilités à la corrélation, à la volatilité, au dividende et par sous-jacent ; trois cartes recalculées avec le produit. | **Archivé** le 2026-12-09 (essai réel repris dans `add-plain-product-summary`) |
| 20 | `simplify-macro-dashboard` | Onglet Macro réduit à trois cartes, une par horizon : CAPE de Shiller en pleine largeur (valorisation), courbe des taux américains (cycle) et écart high yield US (stress). Buffett, Tobin, S&P 500 / M2 et le VIX quittent l'onglet, mais restent servis par `GET /api/macro` au Terminal. | **Archivé** le 2026-12-11 |
| 21 | `add-plain-product-summary` | Remplace `simplify-structuring-response` (abandonné sans archivage : il visait un investisseur non structureur). Un tour de structuration garde la vue d'un structureur : panier, term sheet en tête du groupe « Produit », payoff, stress, backtest, grille, sensibilités, avis du Structureur d'expert à expert. La carte « Le produit en clair » (ce que l'on reçoit, ce que l'on peut perdre avec un exemple chiffré, prix du coupon, passé du produit, termes expliqués) ne s'affiche qu'à la demande (« explique-le en clair »), pour présenter le produit à un conseiller ou à un client. Ajustements et résolutions depuis n'importe quelle carte du produit. | **Archivé** le 2026-12-11, sans essai réel (Terminal mis en pause) |
| 22 | `refine-stock-page` | Page d'une valeur allégée : fourchette des objectifs de cours retirée de la section Consensus (l'objectif et le potentiel restent dans les indicateurs) ; DIV%, EX-DIV et Résultats dans la famille Marché (quatre familles sur une rangée) ; Données approfondies dans l'ordre Bilan, Rentabilité, Croissance, Risque ; cinq actualités au plus. | **Archivé** le 2026-12-11 |
| 23 | `pause-terminal` | Après le premier entretien avec le structureur (2026-12-11), le Terminal est mis en pause : plus d'onglet, `/terminal` mène au Dashboard, passerelles retirées (page d'une valeur, Screener, Macro, News). Le code du Terminal reste en place et testé. | **Archivé** le 2026-12-11 |
| 24 | `add-cape-quartiles` | Carte du CAPE : D1, Q1, Q3 et D9 de tout l'historique (API et courbe), repères libellés et zones ombrées, position dans les quartiles sous le centile, infobulle complétée. | **Archivé** le 2026-12-11 |
| 25 | `add-product-builder` | Onglet Structuration (`/structuration`), sous-onglet Produit : recherche de valeur par Yahoo Finance (y compris hors univers), jusqu'à dix sous-jacents avec niveau initial, PEG, volatilité 1 an, DIV% et potentiel ; formulaire Autocall Phoenix ou Athena (dégressivité par constat ou annuelle) ; coupon au pair, valeur au coupon saisi et échéancier recalculés à chaque modification ; produit gardé dans le navigateur. | **Archivé** le 2026-12-11 |
| 26 | `add-product-diagnosis` | Sous-onglets Diagnostic et Monte Carlo de Structuration. Diagnostic, dans l'ordre de lecture du structureur : panier (volatilité, corrélation, dividende, potentiel moyens, secteurs), risque worst-of (risque moyen des valeurs face au risque du panier), produit (durée de vie espérée en tête, probabilités, échéancier des probabilités), sur la simulation de référence. Monte Carlo à la demande sur 5 000, 20 000 ou 50 000 trajectoires, par blocs de 5 000 : convergence, total remboursé, durée de vie, échantillon de trajectoires. | **Archivé** (2026-12-14) |
| 27 | `add-product-report` | Bouton « Rapport » en bas du sous-onglet Produit de Structuration : génère et télécharge le PDF du produit en cours. PDF A4 rendu côté serveur par Chromium sans interface (Playwright) d'un gabarit HTML Jinja2 : en-tête, caractéristiques, sous-jacents, diagnostic du panier, risque worst-of, résultats simulés, échéancier, profil de remboursement, Monte Carlo de la dernière simulation, avertissement ; mêmes chiffres que l'écran ; mise en page provisoire. | **Archivé** (2026-12-14 ; direction artistique dans un change suivant) |
| 28 | `add-reverse-pricer` | Pricer inverse dans le Résultat du sous-onglet Produit : pour le coupon saisi, la barrière de protection, la barrière de coupon (Phoenix) ou la maturité la plus protectrice qui l'atteint, avec « Appliquer » ; `POST /api/products/solve` sur le solveur du Terminal. | Retiré le 2026-12-14 (pas retenu à l'essai) ; le change reste à reprendre |
| 29 | `add-sensitivity-matrix` | Matrice de sensibilité 5 × 5 du coupon au pair, ouverte par une icône en coin des champs du formulaire (protection, coupon, rappel, dégressivité, maturité) : le paramètre en lignes, un axe au choix en colonnes (maturité par défaut, autre paramètre ou volatilité ±4 points). Pas dans le PDF. | **Archivé** (2026-12-14) |
| 30 | `add-structure-comparison` | Comparer deux structures côte à côte (paramètres, coupon au pair, probabilités, profil, échéancier), par exemple le produit en cours et une variante gardée. | **Archivé** (2026-12-14) |
| 31 | `add-worst-of-screener` | Screener de sous-jacents pour worst-of : suggérer des valeurs selon les fondamentaux, la corrélation avec le panier en cours et la volatilité. La volatilité implicite demande une source de données que l'application n'a pas (volatilités historiques seulement). | **Archivé** (2026-12-14) |
| 32 | `add-report-benchmark` | Rapport PDF : section « Face à des placements simples » : le produit face à l'investissement direct équipondéré (dividendes réinvestis) et à un compte à terme au taux sans risque, sur les mêmes trajectoires neutres au risque, jusqu'à l'échéance (montant reçu au rappel placé au taux sans risque) : rendements annualisés (5e centile, médiane, 95e centile), probabilité de perte, fréquence où le produit fait mieux. | **Archivé** (2026-12-14) |
| 33 | `link-fundamentals-to-structuring` | Passerelle Fundamentals → Structuration : volatilité 1 an (`vol252`) dans le Dashboard, le Screener (colonne par défaut et critère) et les lignes d'un indice ; case à cocher par ligne (dix au plus) et barre de sélection « Structurer » dans le Dashboard et le Screener ; carte PEG × Vol du Screener (bascule Tableau / Carte) ; « Ajouter au produit » sur la page d'une valeur. | Construit le 2026-12-15 ; essai avec le structureur à faire avant l'archivage |
| 34 | `add-product-families` | Mécanismes du sous-onglet Produit rangés en trois familles EUSIPA (Rendement, Protection, Participation ; ni levier, ni range accrual, ni constructeur générique) : reverse convertible à barrière et capital protégé ouverts au formulaire, et trois nouveaux mécanismes, discount (prix juste et décote), bonus (barrière américaine, bonus, cap) et shark fin (capital protégé à barrière désactivante et rebate). Mesure au pair selon le mécanisme (coupon, participation ou prix juste) dans le Résultat, la sensibilité, le Diagnostic, le Monte Carlo, la Comparaison, les Suggestions et le rapport PDF. | En cours |
| 35 | `add-sidebar-navigation` | Navigation principale en barre latérale à gauche (constat du 2026-12-18 : le structureur confondait onglets et sous-onglets de Structuration) : trois groupes (Indice · <indice>, Tous marchés, Produits), repliable en rail d'icônes Lucide (choix gardé, repliée sous 1 100 px) ; en-tête d'écran (titre et phrase) sur chaque onglet ; sous-onglets de Structuration seule navigation horizontale. | **Archivé** (2026-12-21) ; essai avec le structureur encore à faire |
| 36 | `nest-underlying-suggestions` | Suggestions de sous-jacents rangées dans le panneau Sous-jacents (constat du 2026-12-18 : le structureur les prenait pour des sous-jacents) : zone en retrait au cadre en tirets, titrée « Suggestions pour ce panier », repliée par défaut (choix gardé, rien de calculé tant qu'elle l'est) ; « Ajouter » en première colonne ; ligne ajoutée mise en évidence 2 s. | **Archivé** (2026-12-21) ; essai avec le structureur encore à faire |
| 37 | `add-index-underlyings` | Indices comme sous-jacents du sous-onglet Produit : recherche des indices Yahoo (marque « Indice », ETF écartés) ; ligne d'un indice sans secteur, PEG ni potentiel ; dividende retenu et sa source (estimé par les constituants pour les cinq indices de l'application, Yahoo pour une action, inconnu à 0 % sinon, avec alerte) ; dividende saisi de 0 à 15 % par sous-jacent, suivi par le calcul, le Diagnostic, la sensibilité, le Monte Carlo, la Comparaison et le rapport PDF. | Construit le 2026-12-21 ; essai avec le structureur à faire avant l'archivage |
| 38 | `add-currency-risk-free-rates` | Taux sans risque de onze devises de plus (constat du 2026-12-21 : un produit sur le KOSPI prenait le repli de 3 %) : taux interbancaire 3 mois de l'OCDE (JPY, KRW, CHF, CAD, AUD, CNY, SEK, NOK, DKK) et taux au jour le jour (GBP, pence compris, et INR), récupérés sur FRED avec les données macro, hors de l'onglet Macro ; libellé avec le pays et le mois. À archiver après `add-index-underlyings`. | Construit le 2026-12-21 ; vérification sur FRED réel en attente (CSV de FRED refusé depuis le poste) |
| 39 | `add-monte-carlo-terms` | Sous-onglet Monte Carlo : paramètres simulés à droite des cartes (lignes de la Comparaison, produit au lancement), paramètre lu dans la note de chaque carte, lignes changées marquées avec leur valeur en cours quand le résultat est périmé. | Construit le 2026-12-23 ; essai avec le structureur à faire avant l'archivage |
| 40 | `suggest-index-underlyings` | Suggestions d'un panier fait uniquement d'indices : d'autres grands indices (liste fixe de 17, États-Unis, Europe, Asie-Pacifique), corrélation et volatilité comme une action, tris par corrélation seuls, sans filtres ni colonnes Secteur, PEG, Potentiel ; un panier avec une action garde les actions de l'univers. | Construit le 2026-12-23 ; à archiver après `add-index-underlyings` |
| 41 | `add-rolled-backtest` | Sous-onglet Backtest : le produit relancé aux mêmes termes à chaque rappel ou échéance sur 5, 10, 20 ans ou tout l'historique ; courbe face au panier détenu (échelle log), rendement annualisé, pire baisse, rolls, durée de vie moyenne, crises marquées (bandes, table, pertes en crise), commentaire IA ; partie « Backtest historique » du rapport PDF. | **Appliqué** le 2026-12-23 (à montrer au structureur, puis archivage) |
| 42 | `add-screener-agent` | Agent du Screener : une phrase traduite en critères (actions) ou en tableau des 17 grands indices (indices) ; « Compris », « Non couvert ». | **Appliqué** le 2026-12-23 (à montrer au structureur) |
| 43 | `add-product-optimizer` | Sous-onglet Optimisation : un objectif en une phrase, traduit par l'IA, cherché sur la grille du pricer ; proposition « avant → après », alternatives, contraintes non respectées, application au produit sur clic. | **Appliqué** le 2026-12-23 (à montrer au structureur) |
| 44 | `add-report-analyst-consensus` | Rapport PDF : consensus des analystes dans chaque fiche d'action (avis, note, analystes, votes, objectif, potentiel) ; fiches des sous-jacents juste après la page de garde. | **Appliqué** le 2026-12-23 (à faire relire au structureur) |
| 45 | `add-macro-valuation-axis` | Macro : quatre cartes en 2×2, le Q de Tobin rejoint le CAPE de Shiller, échelle de temps sous les courbes de valorisation. | **Appliqué** le 2026-12-23 (à faire relire au structureur) |
| 46 | `add-basket-contribution` | Sous-jacents : note des valeurs qui n'apportent presque rien au produit (recalcul sans chaque valeur sur les mêmes tirages), bouton « Retirer ». | **Appliqué** le 2026-12-23 (seuil à régler avec le structureur) |
| 47 | `add-theme-basket` | Sous-jacents : panier thématique, un thème en texte libre, l'IA choisit au plus dix actions de l'univers (nom, secteur, marché), l'utilisateur ajoute celles qu'il veut. | **Appliqué** le 2026-12-23 (à faire essayer au structureur) |
| 48 | `add-macro-composer` | Macro : « Ma vue », composée à la main (ajout, retrait) ou d'une phrase traduite par l'IA en cartes du catalogue ; le tableau de bord reste. | **Appliqué** le 2026-12-23 (à faire essayer au structureur) |
| Idée | `use-maturity-volatility` | Pricing, diagnostic et profil sur la volatilité historique de la durée du produit (5 ans pour un produit de 5 ans) au lieu de la volatilité 1 an, comme les Suggestions. Décision du structureur (2026-12-14) ; à proposer après `add-worst-of-screener`, car elle déplace tous les coupons. | À proposer |
| Idée | `add-report-white-label` | Rapport PDF personnalisable par distributeur (CGP, banque privée) : couleurs, logo, et niveau de lecture « Expert / Institutionnel » ou « Pédagogique / Client final ». Suppose la direction artistique du rapport (mise en page encore provisoire) et un stockage des profils de distributeur. | À proposer (idée du 2026-12-14) |
| Plus tard | | Calendrier des publications économiques (source candidate : l'export hebdomadaire de Forex Factory, sans le chiffre publié et sans licence documentée), baskets sur mesure (filtres, thèmes, chat IA), page d'une valeur enrichie (profil, autres périodes, états financiers), portefeuilles, comptes et profils | |

## Points d'attention

- **API Yahoo non officielle** : elle peut changer ou rate-limiter. Tout l'accès à Yahoo est isolé dans un seul module, pour pouvoir changer de fournisseur.
- **Devises mélangées** : les capitalisations ne sont pas comparables d'une devise à l'autre. Ce point sera à traiter pour le résumé agrégé.
  - Les valeurs londoniennes cotent en pence, mais leur capitalisation est en GBP.
  - L'EPS est dans la devise de reporting de la société, qui peut différer de celle du cours (HSBC : USD, pour un cours en pence).
- **Dividende à 0 % à tort** : si Yahoo omet les champs de dividende d'une société qui en verse un, elle ressortira à 0 %. La vérification finale de l'implémentation contrôle ces cas.

## Où trouver le détail

- Specs en vigueur (elles font foi) : [openspec/specs/](openspec/specs/)
- Changes archivés (proposition, design, tâches) : [openspec/changes/archive/](openspec/changes/archive/)
- Backend : [backend/README.md](backend/README.md)
- Frontend : [frontend/README.md](frontend/README.md)
- Changes proposés : [add-basket-analytics](openspec/changes/add-basket-analytics/) (appliqué le 2026-12-03, essai réel à faire) et [add-product-structurer](openspec/changes/add-product-structurer/) (appliqué le 2026-12-04, essai réel à faire).
- Direction artistique : [DESIGN.md](DESIGN.md)
