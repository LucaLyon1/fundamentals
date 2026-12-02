# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Le projet part de zéro : le dépôt ne contient encore que `openspec/`. La motivation est décrite dans proposal.md (section Why), et le comportement attendu dans les trois specs :
- `market-universe` ;
- `stock-snapshot` ;
- `market-data-refresh`.

Contraintes observées sur le poste de développement :
- Windows 11 ;
- Python 3.12.10 et 3.15 installés, la 3.15 étant lancée par défaut ; le projet utilise la 3.12 ;
- pip disponible, uv absent ;
- Node présent (il servira au frontend, dans un change ultérieur).

Le volume à traiter est de l'ordre de 150 à 225 valeurs par marché, soit 542 valeurs au total. Le marché US en compte 167 : le S&P 100 et le Nasdaq 100 ont 101 constituants chacun, dont 35 en commun (composition au 27/11/2026). Yahoo n'a pas d'API officielle. `yfinance` interroge plusieurs endpoints non documentés, et chaque valeur demande plusieurs appels : `info`, historique, recommandations et calendrier.

## Goals / Non-Goals

**Goals :**
- Un backend qui sert le screener en millisecondes depuis le cache, sans jamais attendre Yahoo dans le chemin d'une requête HTTP.
- Des calculs (upside, volatilités, étiquette de consensus) dans des fonctions pures, testables sans réseau.
- Une frontière nette entre la source de données Yahoo et le reste, pour pouvoir changer de fournisseur plus tard (par exemple Bloomberg ou un fournisseur payant) sans toucher à l'API.

**Non-Goals :**
- Planificateur interne (cron) : le rafraîchissement est paresseux, déclenché à la demande, en plus de la commande en ligne.
- Verrou inter-processus entre le serveur et la commande en ligne (voir Risks).
- Déploiement, conteneurisation, authentification.

## Decisions

### Structure du backend

```
backend/
  pyproject.toml
  app/
    main.py            # app FastAPI, routes
    markets.py         # chargement des univers depuis data/universes/*.csv
    models.py          # modèles Pydantic (contrat JSON, alias camelCase)
    metrics.py         # fonctions pures : upside, volatilités, étiquette
    source_yahoo.py    # unique module qui importe yfinance
    snapshot.py        # assemblage d'une fiche (données Yahoo + calculs)
    cache.py           # accès SQLite
    refresh.py         # orchestration du rafraîchissement d'un marché
    cli.py             # python -m app.cli refresh [market|all]
  data/universes/      # sp100.csv, nasdaq100.csv, eurostoxx50.csv, ftse100.csv, nikkei225.csv
  tests/
```

Le découpage par fichier suit les responsabilités. On n'ajoute pas de couche d'abstraction supplémentaire. `source_yahoo.py` expose `fetch_raw(ticker) -> RawQuote`, qui est la seule couture nécessaire pour les tests et pour un changement de fournisseur. Elle se compose de deux étapes :
- `download(ticker)` : les appels réseau, qui produisent un payload JSON brut. C'est aussi le format des fixtures de test.
- `normalize(payload, now)` : une fonction pure.

Le module expose aussi `RETRYABLE_ERRORS`, la liste des erreurs à retenter, pour que yfinance ne soit importé nulle part ailleurs.

### Univers : un CSV par indice, et les marchés définis dans le code

- Chaque CSV contient les colonnes `ticker,name`.
- La table des marchés est une constante Python. Chaque marché (`us`, `europe`, `asia`) y a une liste ordonnée d'indices, et chaque indice un identifiant, un libellé et un fichier CSV.
- Au chargement, on construit deux choses :
  - la liste des constituants de chaque indice, qui sert à l'affichage ;
  - l'ensemble dédoublonné des valeurs du marché, qui sert au rafraîchissement, avec pour chaque valeur la liste `indices` de ses indices.
- La lecture du cache filtre les fiches du marché selon les constituants de l'indice demandé.
- Le nom figure dans le CSV pour qu'une valeur jamais récupérée ait quand même un libellé (démarrage à froid et statut `unavailable`).
- Le marché est défini par la place de cotation, pas par la nationalité de la société. Les sociétés non américaines du Nasdaq 100 (par exemple ASML, AZN, PDD, ARM) y sont cotées en USD et restent donc dans `us`.

Alternative écartée : récupérer la composition des indices dynamiquement, par scraping de Wikipédia. C'est fragile, et l'univers changerait silencieusement d'un jour à l'autre. Une liste versionnée est explicite et se met à jour par un simple commit.

### Correspondance des champs Yahoo

| Champ API | Source yfinance |
|---|---|
| name, sector, currency | `info.longName` (sinon `shortName`), `info.sector`, `info.currency` |
| pe, eps | `info.trailingPE`, `info.trailingEps` |
| peg | `info.trailingPegRatio` (sinon `info.pegRatio`) |
| marketCap | `info.marketCap` |
| dividendYield | `info.dividendYield` (voir la normalisation ci-dessous) |
| exDividendDate | `info.exDividendDate` (epoch, converti en date) |
| recommendationScore, analystCount | `info.recommendationMean`, `info.numberOfAnalystOpinions` |
| recommendationBreakdown | `Ticker.recommendations`, ligne `period == "0m"` |
| targetPrice | `info.targetMeanPrice` |
| lastClose, lastCloseDate | dernière ligne de `history(period="6mo", interval="1d")` |
| vol10…vol50 | calculées sur ce même historique |
| nextEarningsDate | `Ticker.calendar["Earnings Date"]`, première date ≥ aujourd'hui, sinon `info.earningsTimestamp` |

Détails à retenir :
- **Dernière clôture.** On prend `lastClose` dans l'historique plutôt que `info.previousClose`. On obtient ainsi la date exacte de la séance, et la valeur est cohérente avec les volatilités.
  - Le « Previous Close » de Yahoo est la clôture de l'avant-dernière séance. Notre `lastClose` est celle de la dernière séance terminée, c'est-à-dire le cours « At close » affiché par Yahoo. L'infobulle du tableau devra le préciser.
  - On écarte la barre du jour tant que la séance locale n'est pas terminée : clôture plus 20 minutes de marge, d'après une table par fuseau (New York 16:00, Londres 16:30, Tokyo 15:30, autres places européennes 17:30).
  - Les demi-séances (par exemple le lendemain de Thanksgiving) ne sont pas modélisées : leur clôture n'apparaît qu'après l'heure normale, ce qui est sans conséquence.
- **Six mois d'historique** donnent environ 125 séances, une marge confortable pour 51 clôtures.
- **Rendement du dividende.** yfinance 1.8.0, la version fixée, fournit `dividendYield` directement en pourcentage (AAPL 0.3, HSBA.L 2.45), ce que vérifient les tests sur fixtures.
  - Il n'y a pas de recalcul de secours à partir de `dividendRate / lastClose`. Pour certaines valeurs, `dividendRate` est dans la devise de reporting (HSBC : USD, alors que le cours est en pence), donc ce calcul mélangerait les devises.
  - Si le rendement est absent mais qu'un montant de dividende existe, `dividendYield` vaut `null`.
- **Société sans dividende.** Si `info` a bien été récupéré et que `dividendYield`, `dividendRate` et `trailingAnnualDividendRate` sont tous absents ou nuls, la société est considérée comme non distributrice et `dividendYield` vaut 0. Yahoo renvoie d'ailleurs souvent directement `dividendYield = 0.0` pour ces sociétés (AMZN, TSLA…). Le résumé agrégé simule un portefeuille : une société sans dividende doit y peser pour 0 %, ce qui n'est possible que si l'API la distingue d'une donnée manquante (`null`).

### Les calculs dans `metrics.py`, en fonctions pures

- `upside(target, close)` renvoie le couple (absolu, pourcentage), ou (None, None).
- `realized_vol(closes, n)` calcule l'écart-type échantillon (ddof=1) des `n` derniers rendements log, multiplié par √252 × 100. Elle renvoie None si l'historique compte moins de `n + 1` clôtures.
- `consensus_label(score)` applique les seuils de la spec.

Ces fonctions ont des tests unitaires directs, avec des séries construites à la main : par exemple, des rendements constants doivent donner une volatilité nulle.

### Cache SQLite, stockage en JSON par valeur

Deux tables :
- `snapshots` : `market`, `ticker`, `payload` (le JSON de la fiche), `as_of`, `status`, avec la clé primaire (`market`, `ticker`) ;
- `market_refresh` : `market`, `last_refreshed_at`.

On écrit valeur par valeur, par upsert, au fur et à mesure du rafraîchissement. Une interruption en cours de route conserve donc ce qui a déjà été récupéré. `last_refreshed_at` n'est écrit qu'à la fin du rafraîchissement. C'est aussi l'écriture valeur par valeur qui permet l'affichage progressif : chaque écriture est validée immédiatement (une transaction par valeur), et une lecture concurrente voit donc les valeurs déjà récupérées. Le front interrogera l'API à intervalles réguliers tant que `refreshing` vaut `true`.

Alternative écartée : pousser les valeurs au front par streaming (SSE ou WebSocket). Pour un rafraîchissement qui a lieu au plus une fois par jour, interroger l'API toutes les 2 à 3 secondes suffit, et le front comme le back restent plus simples.

Alternative écartée : une colonne par champ. Le schéma va évoluer (pages individuelles, données plus riches), et le stockage en JSON évite une migration à chaque nouveau champ. Les filtres se feront côté client, ou en mémoire côté serveur, sur environ 225 lignes : on n'a pas besoin de requêtes SQL sur les champs.

Le fichier de base est `backend/data/cache.sqlite3`, ignoré par git. On le configure par la variable d'environnement `FUNDAMENTALS_DB`, avec une valeur par défaut. Les tests utilisent une base temporaire. La base est en mode WAL, et chaque opération ouvre sa propre connexion, ce qui la rend sûre entre threads.

### Rafraîchissement paresseux, en arrière-plan, avec un verrou par marché

1. Le handler de `GET /api/markets/{m}/indices/{i}/stocks` lit le cache.
2. Si le marché est périmé et qu'aucun rafraîchissement n'est en cours, il lance `refresh_market(m)` dans un thread d'arrière-plan.
3. Il répond immédiatement, avec `refreshing` = `true`.

Le verrou est un ensemble en mémoire des marchés en cours de rafraîchissement, protégé par un `threading.Lock`.

Le rafraîchissement utilise un `ThreadPoolExecutor` de 4 workers. `yfinance` est synchrone, donc des threads suffisent : asyncio n'apporterait rien ici. Pour chaque valeur, on fait au maximum 3 tentatives, avec un backoff exponentiel (1 s, 2 s, 4 s) et un peu de jitter, sur les erreurs de rate-limit (`YFRateLimitError`, HTTP 429) et les erreurs réseau. Les autres exceptions comptent directement comme un échec, sans nouvelle tentative.

Le rafraîchissement porte sur le marché, même si l'utilisateur consulte un indice. Alternative écartée : rafraîchir indice par indice. Les valeurs communes à deux indices (35 aujourd'hui pour les indices US) seraient récupérées deux fois, et une même action pourrait avoir des données d'âges différents selon l'indice consulté.

**On ne récupère que le marché que l'utilisateur ouvre, au moment où il l'ouvre.** Les durées mesurées le sont pour un marché seul, sans échec : 167 valeurs US en 27 s, 150 valeurs européennes en 26 s. En revanche, enchaîner les trois marchés (environ 2 000 requêtes en 2 minutes) déclenche un rate-limit de Yahoo, que les retentatives courtes ne suffisent pas à absorber : le blocage dure plusieurs minutes. On n'ajoute pas de mécanisme supplémentaire contre ce cas. On ne préchauffe simplement pas tous les marchés d'un coup, et `refresh all` est à éviter.

Alternative écartée : un rafraîchissement synchrone dans la requête. Le chargement d'un marché prend environ 30 s, ce qui est trop long pour une requête HTTP, et l'affichage progressif ne serait plus possible.

Alternative écartée : un planificateur (APScheduler ou cron). Il ajoute une dépendance et un processus à surveiller, alors que le rafraîchissement paresseux et la commande en ligne couvrent le besoin.

### Contrat JSON en camelCase

Les modèles Pydantic utilisent `alias_generator=to_camel`, et les champs Python restent en snake_case. Le frontend TypeScript consomme directement les noms définis dans les specs. FastAPI publie le contrat sur `/docs` (OpenAPI), ce qui servira à générer les types TypeScript plus tard.

### Environnement Python

Le projet utilise Python 3.12, déjà installé sur le poste et bien supporté par pandas, numpy et yfinance. Comme `python` lance la 3.15 par défaut, le venv est créé explicitement avec `py -3.12 -m venv .venv`, puis on lance `pip install -e .[dev]` depuis le venv activé. `pyproject.toml` déclare `requires-python = ">=3.12"`.

## Risks / Trade-offs

- **[Rate-limit ou blocage par Yahoo]** → 4 workers seulement, des tentatives avec backoff, au plus un rafraîchissement par 24 h, et uniquement pour le marché consulté. Un échec isolé dégrade une valeur en `stale`, jamais le marché entier. Si Yahoo bloque massivement, la frontière `source_yahoo.py` permet de changer de fournisseur.
  - Limite connue : si Yahoo bloque un rafraîchissement entier, il se termine quand même, et le marché reste en `stale` pendant 24 h. Le seul recours est alors `python -m app.cli refresh <marché>` une fois le blocage levé.
- **[Instabilité de l'API non officielle et des versions de yfinance]** → La version de yfinance est fixée. La normalisation des champs ambigus est couverte par des tests sur fixtures. Les tests ne dépendent jamais du réseau.
- **[Devises hétérogènes]** → Les places de Londres cotent en pence (`GBp`) et Tokyo en JPY. L'upside reste cohérent, car l'objectif et le cours sont dans la même unité. En revanche, les capitalisations ne sont pas comparables d'une devise à l'autre. On expose `currency` sans convertir ; l'agrégation multi-devises sera traitée par le change du résumé. Deux nuances observées :
  - Pour une valeur cotée en pence, Yahoo donne `marketCap` en GBP, pas en pence.
  - `eps` est exprimé dans la devise de reporting de la société, qui peut différer de la devise de cotation : HSBC publie en USD, alors que son cours est en pence. Le P/E calculé par Yahoo reste cohérent. Le front devra éviter d'afficher l'EPS avec l'unité du cours ; une exposition de `financialCurrency` est à envisager dans un change ultérieur.
- **[Base SQLite dans un dossier OneDrive]** → La synchronisation peut gêner SQLite. Le README recommande de placer `FUNDAMENTALS_DB` hors de OneDrive, par exemple dans `%LOCALAPPDATA%`.
- **[Listes de constituants qui vieillissent]** → Chaque CSV indique en en-tête la date de composition. La mise à jour est manuelle et se fait par commit.
- **[Rafraîchissement simultané du serveur et de la commande en ligne]** → Le verrou est propre à chaque processus, donc les deux peuvent tourner en même temps. Les upserts par valeur sont idempotents : le pire cas est un double appel à Yahoo, sans corruption. On accepte ce risque plutôt que d'ajouter un verrou fichier.
- **[Thread de rafraîchissement interrompu par l'arrêt du serveur]** → Les valeurs déjà écrites sont conservées. Comme `last_refreshed_at` n'a pas été mis à jour, le marché reste périmé et le rafraîchissement repart à la requête suivante.
- **[Dates ex-dividende passées]** → Yahoo ne fournit que la dernière date connue. Le calendrier corporate devra filtrer les dates futures ; c'est noté pour ce change.
- **[Société distributrice classée à 0 % à tort]** → Si Yahoo omet les champs de dividende d'une société qui en verse un, elle ressortira à 0 %. La vérification de bout en bout (tâches 6.2 et 6.3) contrôle les valeurs à 0 % de chaque marché contre la page Yahoo.
