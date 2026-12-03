# Design

Rappel : les specs ont la priorité sur ce document, sur `DESIGN.md`, `PLAN.md` et les README.

## Context

- Les votes des 4 derniers mois (`consensusTrend`) sont déjà enregistrés pendant le rafraîchissement du marché (`source_yahoo.download` lit `tk.recommendations`) et servis par `GET /api/stocks/{ticker}`. Rien ne calcule leur variation.
- Les actualités d'une valeur suivent déjà le modèle voulu : `NewsFetcher` (`backend/app/news.py`) lance en arrière-plan, à l'ouverture de la page, une récupération par valeur à la fois, avec `with_retry`, un TTL, un délai de 15 min après échec, et une table SQLite clé = ticker, payload JSON. La page (`useStock.ts`) interroge l'API toutes les 2,5 s tant qu'un `refreshing` vaut `true`.
- yfinance 1.8.0 :
  - `Ticker.upgrades_downgrades` lit le module `upgradeDowngradeHistory`. Les colonnes `Firm`, `ToGrade`, `FromGrade` et `Action` sont indexées par `GradeDate`. Yahoo y joint en général `priceTargetAction`, `currentPriceTarget` et `priorPriceTarget`, que yfinance ne renomme pas. Si l'historique est vide, la propriété lève `YFDataException`.
  - `get_eps_trend()` et `get_eps_revisions()` lisent tous deux le module `earningsTrend`, mis en cache dans l'objet `Ticker` : ils ne coûtent qu'un appel.

## Goals / Non-Goals

**Goals :**
- 2 appels Yahoo par valeur ouverte et par 24 h, jamais pendant la requête HTTP.
- Des calculs purs, testables sans réseau : la variation des votes, les fenêtres de 30 et 90 jours, et les variations du BPA.
- Ne rien changer au rafraîchissement des marchés ni au compte-gouttes.

**Non-Goals :**
- Factoriser `NewsFetcher` et le nouveau module en une classe commune (voir Décisions).
- Montrer les révisions ailleurs que sur la page d'une valeur.

## Decisions

### 1. Récupération à la demande, calquée sur les actualités
Un nouveau module `backend/app/revisions.py` contient `RevisionsFetcher`, de même forme que `NewsFetcher` : `revisions_for(ticker, consensus_trend) -> RevisionsOut`, `start_background`, `REVISIONS_TTL = 24 h` et `REVISIONS_RETRY_AFTER = 15 min`.
- *Alternative écartée : ajouter les deux appels au téléchargement de la couche approfondie.* Ils seraient alors faits pour les 542 valeurs, soit +50 % d'appels au compte-gouttes. La spec ne demande les révisions que sur la page d'une valeur.
- *Alternative écartée : extraire une classe commune `BackgroundFetcher` pour les actualités et les révisions.* Cela modifierait `news.py`, qui fonctionne. La duplication porte sur une cinquantaine de lignes ; on pourra factoriser lors d'une troisième source à la demande.

### 2. On stocke des données normalisées brutes, on calcule à la lecture
La table `analyst_revisions (ticker PRIMARY KEY, payload TEXT)` reçoit un `RevisionsRecord` :
- `actions` : les actions des 90 derniers jours à la date de récupération, avec `date`, `firm`, `action` (code Yahoo), `from_grade`, `to_grade`, `prior_target` et `target` ;
- `eps` : par période, le BPA attendu actuel et celui d'il y a 7, 30 et 90 jours, `up_last30d`, `down_last30d` et `currency` ;
- `fetched_at`.

Les fenêtres de 30 et 90 jours, les 10 actions récentes et les variations du BPA sont calculées à chaque réponse par des fonctions pures (`action_windows(actions, today)`, `recent_actions`, `eps_rows`), ancrées sur la date du jour (UTC) fournie par l'horloge injectée. Avec un TTL de 24 h, l'écart entre la date de récupération et celle de la réponse reste d'un jour au plus.
- *Alternative écartée : stocker les agrégats.* Ils dépendraient de la date de récupération, et les tests devraient figer deux horloges.

### 3. Variation des votes : calculée dans l'endpoint, sans récupération
`vote_changes(consensus_trend) -> list[VoteChange]` est une fonction pure de `revisions.py`, appelée par `RevisionsFetcher.revisions_for` avec le `consensusTrend` de l'enregistrement approfondi. Le groupe Votes ne dépend donc ni de la récupération ni de son échec.
- Regroupement Buy = strong buy + buy, Sell = sell + strong sell, comme la barre de répartition (`frontend/src/consensus.ts`).
- Le score est arrondi à 2 décimales avant le calcul de `scoreChange`, pour que l'écart affiché soit celui des deux scores affichés.

### 4. Lecture Yahoo
`source_yahoo.download_revisions(ticker) -> dict` utilise un seul `yf.Ticker`. Il lit `upgrades_downgrades` (une `YFDataException` d'historique vide donne une liste vide), puis `get_eps_trend()` et `get_eps_revisions()`. La normalisation, pure et testée sur des payloads figés, se fait dans `normalize_revisions(payload, today)` :
- seules les actions des 90 derniers jours sont gardées ; les codes connus sont `up`, `down`, `init`, `main` et `reit`, et les autres sont écartés ;
- un objectif à 0 ou absent vaut `null` (Yahoo met 0 quand il n'a pas l'objectif) ;
- une période BPA absente ou sans `current` est écartée ; le BPA d'il y a 90 jours vient de la colonne `90daysAgo`.

### 5. Variation du BPA en valeur absolue au dénominateur
(actuel − passé) / |passé| × 100 garde le sens de la révision pour une société en perte : une perte attendue qui passe de −1,00 à −0,80 est une révision favorable de +20 %. Si le BPA d'avant vaut 0, la variation est `null`.

### 6. Frontend
- `api.ts` : types `StockRevisions`, `VoteChange`, `ActionWindow`, `BrokerAction` et `EpsRevision`.
- Un nouveau composant `components/AnalystRevisions.tsx`, inséré dans `StockPage.tsx` entre `.stock-columns` et `Fundamentals`.
- `useStock.ts` interroge aussi tant que `data.revisions.refreshing` vaut `true`.
- `colorScale.ts` : `EPS_REVISION_BANDS = { veryGood: 5, good: 1, bad: -1, veryBad: -5 }` et `epsRevisionTone`, sur le modèle d'`upsideTone` (bornes favorables inclusives, défavorables inclusives côté négatif). Les écarts de votes et les compteurs prennent seulement les crans `good` et `bad`.
- La section est un `section.panel` comme les autres sections de la page. Ses trois petits tableaux suivent les règles des tableaux de `DESIGN.md` (chiffres alignés à droite, `.num`). Les styles vont dans `app.css`, avec les jetons existants : on n'ajoute aucune couleur.

## Risks / Trade-offs

- [yfinance ne fournit pas `currentPriceTarget` ni `priorPriceTarget` pour certaines valeurs] → les objectifs valent `null`, les compteurs d'objectifs restent à 0 et la liste n'affiche pas d'objectif. Un test couvre le payload sans ces colonnes.
- [Couverture faible en Asie (Nikkei)] → listes vides, ce n'est pas un échec (spec). La page affiche « Aucune action de courtier sur 90 jours » et « Estimations de BPA indisponibles ».
- [Opinions des courtiers hétérogènes (Overweight, Outperform, Buy…)] → on ne les compare pas entre elles : seul le code d'action Yahoo (`up`, `down`…) classe l'action. Les opinions sont affichées telles quelles.
- [La première ouverture de la page attend les révisions] → la page s'affiche aussitôt, le groupe Votes compris. Seuls deux groupes montrent « Chargement des révisions… », le temps des deux appels Yahoo.
- [Rate-limit Yahoo] → `with_retry` (3 tentatives), une seule récupération par valeur, pause de 15 min après échec, aucun appel hors ouverture de page.

## Migration Plan

- La table `analyst_revisions` est créée par `CREATE TABLE IF NOT EXISTS` au démarrage : aucune migration.
- Retour arrière : retirer la section et le bloc `revisions`. La table orpheline est sans effet.
