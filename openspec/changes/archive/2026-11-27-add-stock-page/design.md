# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation.

État actuel, après `add-summary-colors-pagination` :
- **Téléchargement par valeur** : `source_yahoo.download(ticker)` fait déjà trois appels Yahoo, `info`, `history(6mo)` et `recommendations` (plus `calendar`). Il ne garde que les clés `INFO_KEYS`, les clôtures, et seulement la période `0m` des recommandations.
- **Cache** : SQLite, une table `snapshots` (une fiche JSON par valeur) et une table `market_refresh`. L'historique n'est pas conservé.
- **Frontend** : un seul écran, sans routeur. L'état du tableau (marché, indice, tri, pages) vit dans `App`, `useNavigation` et `useIndexStocks`.

Constat du 27/11/2026, sur AAPL avec yfinance 1.8 :
- **`info`** contient bien `totalRevenue`, `revenueGrowth` et `earningsGrowth` (fractions), `grossMargins`, `operatingMargins` et `profitMargins` (fractions), `totalDebt`, `totalCash`, `debtToEquity` (en %, 84,286), `freeCashflow`, `returnOnEquity` (fraction), `beta`, `fiftyTwoWeekHigh`, `fiftyTwoWeekLow` et `targetLowPrice`, `targetHighPrice`, `targetMedianPrice`.
- **`Ticker.news`** renvoie une liste de 10 éléments `{ id, content: { title, summary, pubDate, provider: { displayName }, canonicalUrl: { url }, clickThroughUrl: { url } … } }`.

## Goals / Non-Goals

**Goals :**
- Pas d'appel Yahoo supplémentaire pour l'historique, les données approfondies et le consensus : on garde ce qui est déjà téléchargé.
- L'endpoint de la liste de l'indice reste léger : l'historique n'y figure pas.
- Retour au tableau sans perte d'état et sans requête superflue.
- Aucune nouvelle dépendance npm ni Python.

**Non-Goals :**
- Pas de routeur générique. Deux routes suffisent : le tableau, et `/valeur/{ticker}`.
- Pas de bibliothèque de graphiques.

## Decisions

### Données : une table de détails à côté des fiches

Nouvelle table SQLite `stock_details (market, ticker, payload, PRIMARY KEY (market, ticker))`. Son `payload` est un JSON `StockDetailsRecord` qui contient `history`, `details`, `consensusTrend` et `targetRange`.

- **Pourquoi une table séparée** : `read_market` désérialise toutes les fiches à chaque requête du tableau. Y ajouter 125 clôtures par valeur alourdirait chaque réponse de liste (225 × 125 points), pour un usage qui ne concerne qu'une page.
- **Écriture** : `Refresher._refresh_one` écrit la fiche et les détails dans une même transaction (`Cache.upsert(market, snapshot, details)`). En cas d'échec, on n'écrit pas les détails, et ceux de la veille restent : c'est l'exigence « Échec d'une valeur ».
- **Lecture** : `Cache.read_details(market, ticker)` renvoie `None` si la valeur n'a jamais été enregistrée.

**Alternative écartée** : un champ `history` dans `StockSnapshot`. Il est simple, mais il alourdit le tableau, et il obligerait à l'exclure de la sérialisation de la liste.

### Source Yahoo

- **`INFO_KEYS`** gagne les 16 clés de la liste du Context.
- **`RawQuote`** :
  - il garde les dates des séances (`sessions: list[tuple[date, float]]`) au lieu des seules clôtures. `closes` devient une propriété dérivée, ce qui ne change rien pour `realized_vol` et `day_change` ;
  - il gagne `consensus_trend`, les périodes `0m` à `-3m` triées de la plus ancienne à la plus récente, ainsi que `details` et `target_range`.
- **Normalisation** :
  - les fractions sont multipliées par 100 (marges, croissances, ROE) ;
  - `debtToEquity` est divisé par 100 ;
  - les montants ne sont pas convertis ;
  - `_num` écarte toujours les valeurs non finies.
- **Actualités** : nouvelle fonction `fetch_news(ticker) -> list[NewsItem]`, qui appelle `yf.Ticker(ticker).news` et normalise par une fonction pure `normalize_news(payload)`, testée sur fixture.
  - Pour l'URL, on prend `clickThroughUrl.url`, sinon `canonicalUrl.url`.
  - Pour la date, `pubDate`.
  - Les articles sans titre ou sans URL sont écartés.
  - Le résultat est trié par date décroissante et limité à 10.
- Les fixtures `tests/fixtures/*.json` sont réenregistrées avec les nouvelles clés et toutes les périodes de recommandation. On ajoute aussi `AAPL_news.json`.

### Endpoint `GET /api/stocks/{ticker}`

1. Le ticker est retrouvé dans `universe.market_members`. Une valeur n'appartient qu'à un seul marché, car le marché est défini par la place de cotation. Sinon, l'API répond 404.
2. La règle de fraîcheur du marché s'applique : c'est le même code que `list_stocks`, extrait dans une fonction `ensure_fresh(market)`.
3. Le système lit la fiche (ou `identity_snapshot`), les détails, et les actualités.
4. Si les actualités datent de plus de 6 h, ou n'existent pas, il lance `news_fetcher.start_background(ticker)`.

Réponse :

```jsonc
{
  "market": "us", "indices": ["sp100", "nasdaq100"],
  "lastRefreshedAt": "…", "refreshing": false,
  "stock": { /* StockSnapshot */ },
  "history": [{ "date": "2026-05-27", "close": 301.2 }, …],
  "details": { "totalRevenue": 4.79e11, "revenueGrowth": 11.7, … } | null,
  "consensusTrend": [{ "period": "-3m", "strongBuy": 5, … }, …] | null,
  "targetRange": { "low": 250, "mean": 345.63, "median": 355, "high": 425 } | null,
  "news": { "items": […], "fetchedAt": "…" | null, "refreshing": true }
}
```

### Actualités en arrière-plan (`app/news.py`)

`NewsFetcher` suit le modèle de `Refresher` :
- un verrou par ticker (`_running: set[str]`), et `start_background(ticker)` dans un thread démon ;
- `_fetch_with_retry` reprend la politique de tentatives : 3 essais, délai croissant, sur `RETRYABLE_ERRORS`. La fonction de tentatives de `refresh.py` est extraite dans un petit utilitaire partagé, pour ne pas la dupliquer.

Cache : nouvelle table `news (ticker PRIMARY KEY, payload)`, où `payload` contient les articles et `fetchedAt`. En cas d'échec, on n'écrit rien, et le cache précédent reste.

**Délai après échec** : on retient en mémoire l'heure de l'échec par ticker, et on ne relance pas de récupération pendant `NEWS_RETRY_AFTER` = 15 min. Sans ce délai, chaque interrogation périodique de la page (toutes les 2,5 s) relancerait Yahoo en boucle tant que le cache est périmé.

**TTL de 6 h**, constant (`NEWS_TTL`). Les actualités changent dans la journée, mais 6 h évite de solliciter Yahoo à chaque visite.

**Alternative écartée** : récupérer les actualités pendant le rafraîchissement du marché. Cela ferait 167 appels de plus par marché, dont l'essentiel pour des pages jamais ouvertes, et un risque de rate-limit accru (voir backend/README.md).

### Routage frontend sans dépendance

Un petit module `router.ts` :
- `useRoute()` lit `window.location.pathname` et écoute `popstate`. Il renvoie `{ name: 'table' }` ou `{ name: 'stock', ticker }` ; le ticker est décodé, et tout chemin inconnu mène au tableau ;
- `navigate(path)` appelle `history.pushState`, puis notifie les abonnés ;
- un composant `<Link to>` rend un vrai `<a href>`. Il intercepte le clic simple (bouton gauche, sans Ctrl, Cmd, Maj ni Alt) pour appeler `navigate` ; les autres clics suivent le comportement natif, donc l'ouverture dans un nouvel onglet.

Le serveur Vite sert déjà `index.html` pour les chemins inconnus (`appType: 'spa'`) : `/valeur/AAPL` fonctionne en ouverture directe.

**Alternative écartée** : React Router. Ce serait une dépendance et une API à apprendre, pour deux routes.

### Conserver l'état du tableau

`App` reste monté sur les deux routes. `useNavigation`, l'état de tri et `useIndexStocks` vivent dans `App`, et rien n'est démonté :
- sur la route `stock`, `App` rend `StockPage` à la place du bandeau, du tableau et de la pagination ;
- `useIndexStocks` reçoit `index = null` sur la page d'une valeur. Ainsi, il ne réinterroge pas le tableau pendant la consultation (cela suspend l'interrogation périodique de l'indice) ;
- il garde en mémoire `pages` et la dernière réponse pour cet indice. Au retour, une seule requête recharge le même nombre de lignes, et les anciennes restent affichées entre-temps.

Pour ce dernier point, il faut une petite évolution de `useIndexStocks` : `index = null` ne vide pas les données, et le retour au même indice ne remet pas `pages` à 1. La règle de remise à zéro devient : `pages` revient à 1 seulement quand on passe à un **autre** indice non nul.

**Ouverture directe** : `App` retient si le tableau a déjà été affiché dans cette session. Si ce n'est pas le cas (la première route est une page de valeur), `StockPage` demande la sélection du marché et du premier indice de la valeur (`nav.selectMarket`, puis `nav.selectIndex`) quand la réponse arrive. Le lien de retour mène donc au bon indice.

**Sélecteurs de la barre** : sur la page d'une valeur, choisir un marché ou un indice appelle aussi `navigate('/')`.

### Page (`StockPage.tsx`) et hook `useStock(ticker)`

- `useStock` est calqué sur `useIndexStocks` : annulation, réponses obsolètes ignorées, et interrogation toutes les 2,5 s tant que `refreshing || news.refreshing`. Il distingue l'erreur 404 (« Valeur introuvable ») des autres erreurs (message et bouton « Réessayer »).
- `document.title` est mis à jour à l'ouverture, puis restauré au retour.

Mise en page à 1 440 px, dans `<main>` :
1. **En-tête** : lien de retour, nom, ticker, secteur ; à droite, clôture en chiffre clé, `DayChange` et date.
2. **Indicateurs** : grille de tuiles compactes, groupées par famille. On réutilise `COLUMNS` (`render` et `tone`) avec un `CurrencyContext` tiré de la devise de la valeur. La cellule Consensus est rendue telle quelle.
3. **Deux colonnes** :
   - à gauche (2/3), le graphique de cours ;
   - à droite (1/3), le consensus : barres par mois, puis la fourchette des objectifs.
4. **Données approfondies** : quatre groupes en grille (Croissance, Rentabilité, Bilan, Risque).
5. **Actualités**.

### Graphique (`PriceChart.tsx`), SVG fait main

Il suit le skill dataviz : une seule série, donc pas de légende, le titre la nomme.
- **Mise à l'échelle** :
  - x selon l'index de séance (et non la date), pour éviter les trous des week-ends ;
  - y sur [min, max], élargi de 5 % de l'écart de chaque côté : la courbe ne touche pas les bords, et des graduations « rondes » (pas de 1 / 2 / 2,5 / 5 × 10ⁿ) tombent dans la plage, 4 à 6 au plus. Sans cette marge, certaines plages (2 700 à 3 384) n'admettent aucun pas rond donnant 4 à 6 graduations ;
  - cette fonction `niceTicks` est pure et testée.
- **Marques** :
  - ligne de 2 px, jointures et bouts arrondis ;
  - lavis de la même couleur à 10 % ;
  - point final de rayon 4, avec la valeur à côté, en Texte 1.
- **Couleur** : `--up` ou `--down` selon la variation sur la période. C'est la famille Marché de DESIGN.md, car c'est ce que le cours a fait.
- **Grille** : lignes horizontales de 1 px, pleines, en `--rule`. Pas de grille verticale. Les mois sont marqués sur l'axe x, au premier jour de séance de chaque mois (« juin », « juil. »), via `Intl.DateTimeFormat('fr-FR', { month: 'short' })`.
- **Interaction** :
  - `pointermove` sur toute la zone, calé sur la séance la plus proche ; le réticule est un trait vertical de 1 px en `--rule-strong` ;
  - l'infobulle HTML reprend le style `.tooltip` ;
  - le SVG a `tabIndex=0`, les flèches déplacent l'index, et Échap masque l'infobulle ;
  - `role="img"` et un `aria-label` qui résume : « Cours de clôture sur 6 mois, de 301,20 à 355,58 USD, +18,1 % ».
- **Vue en tableau** : `<details><summary>Voir les données</summary><table>…`.
- **Taille** : la largeur suit le conteneur (`ResizeObserver`), et la hauteur est fixe, 280 px.

### Consensus détaillé (`ConsensusDetail.tsx`)

- **Barres par mois** : on réutilise la barre de répartition de `ConsensusCell`, extraite en `ConsensusBar` et paramétrable en largeur (200 px ici), avec les nombres Achat / Conserver / Vente en micro.
- **Fourchette des objectifs** : un axe horizontal de 1 px, qui va de `low` à `high`, avec des repères verticaux :
  - objectif moyen, en violet `--cons-strong-buy`, car c'est une donnée analyste ;
  - clôture, en Texte 1.

  Les étiquettes sont placées au-dessus et au-dessous de l'axe pour ne pas se chevaucher. Les bornes `low` et `high` sont étiquetées aux extrémités.

### Seuils supplémentaires (`colorScale.ts`)

On ajoute les constantes et fonctions `growthTone`, `operatingMarginTone`, `profitMarginTone`, `roeTone`, `debtToEquityTone`, `fcfTone` et `betaTone`, selon les tables de la spec `stock-page`. Elles sont testées à chaque frontière. `help.ts` gagne les textes d'aide des données approfondies, avec leurs seuils, affichés en infobulle sur chaque libellé grâce à `useTooltip`.

### Tests

- **Backend** :
  - `normalize` : nouveaux champs, conversions en %, `debtToEquity`, `consensusTrend` ordonné, sessions datées ;
  - `normalize_news` : format, article sans URL écarté, tri et limite à 10 ;
  - cache : détails et actualités, conservation après échec ;
  - `NewsFetcher` : une seule récupération par ticker, tentatives, échec ;
  - API : 404, réponse complète, marché périmé, TTL des actualités (pas d'appel si récent).
- **Frontend** :
  - `router` : lecture du chemin, `popstate`, `Link` avec clic simple ou Ctrl ;
  - `useStock` : interrogation et arrêt, 404 ;
  - `niceTicks` ;
  - `PriceChart` : couleur, titre de variation, réticule au clavier, vue en tableau, historique vide ;
  - `StockPage` : en-tête, indicateurs colorés, données indisponibles, actualités (liste, vide, chargement) ;
  - retour au tableau avec l'état conservé, et ouverture directe.

## Risks / Trade-offs

- **[Format des actualités Yahoo instable]** → La normalisation tolère les champs absents, et un article inexploitable est écarté. Le test sur fixture détecte une rupture au prochain réenregistrement.
- **[Rate-limit sur les actualités]** → C'est un appel par page ouverte, au plus une fois toutes les 6 h par valeur, avec la même politique de tentatives. En cas d'échec, les actualités précédentes restent servies.
- **[Cache plus gros]** → Il faut compter environ 125 points × 577 valeurs, quelques Mo au plus. C'est acceptable. Rappel : la base est dans OneDrive par défaut (backend/README.md).
- **[Valeurs d'`info` hétérogènes]** → Pour les banques, `debtToEquity` est souvent absent, et `grossMargins` vaut parfois 0. Les champs absents s'affichent « — ». Une marge brute à 0 % pour une banque est trompeuse, mais elle n'est pas colorée.
- **[Retour au tableau pendant un premier chargement]** → L'interrogation du tableau est suspendue pendant la consultation, puis reprend au retour : la progression reprend où elle en est côté serveur.
- **[Ticker avec caractères spéciaux]** → `BRK-B`, `7203.T` et `HSBA.L` passent tels quels dans l'URL. On les encode avec `encodeURIComponent` par précaution.

## Migration Plan

1. **Prérequis** : archiver `add-screener-table`, puis `add-summary-colors-pagination`.
2. Déployer le backend. Les nouvelles tables sont créées au démarrage (`CREATE TABLE IF NOT EXISTS`), et l'endpoint de liste est inchangé.
3. Rafraîchir les marchés un par un, à quelques minutes d'intervalle, pour remplir l'historique et les détails. Sinon, ils se remplissent au rafraîchissement automatique suivant (24 h).
4. Déployer le frontend.

**Retour arrière** : le frontend précédent ignore le nouvel endpoint, et les nouvelles tables sont sans effet sur lui.
