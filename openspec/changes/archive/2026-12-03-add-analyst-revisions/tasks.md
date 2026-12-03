# Tasks

## 1. Backend : lecture Yahoo et calculs purs

- [x] 1.1 Dans `source_yahoo.py`, ajouter `download_revisions(ticker)` : un seul `yf.Ticker` ; `upgrades_downgrades`, où une `YFDataException` d'historique vide donne une liste vide ; `get_eps_trend()` et `get_eps_revisions()`. Ajouter aussi la fonction pure `normalize_revisions(payload, today)` : actions des 90 derniers jours seulement, codes `up`, `down`, `init`, `main` et `reit` gardés, objectif à 0 ou absent → `null`, périodes BPA sans `current` écartées. Vérifier dans `tests/test_source_yahoo.py`, sur des payloads figés : action vieille de 120 jours écartée, code inconnu écarté, payload sans colonnes d'objectif, historique vide, ordre `0q`, `+1q`, `0y`, `+1y`.
- [x] 1.2 Créer `backend/app/revisions.py` avec les fonctions pures `vote_changes(consensus_trend)`, `action_windows(actions, today)`, `recent_actions(actions)` et `eps_rows(eps)`, et ajouter les modèles `RevisionsRecord` et `RevisionsOut` (avec leurs sous-modèles) dans `models.py`. Vérifier par `pytest tests/test_revisions.py` avec chaque scénario chiffré des exigences « Variation des votes », « Score des votes », « Décompte des actions des courtiers », « Actions récentes des courtiers » et « Variation du BPA attendu » : −0,10 de score, fenêtres 30 / 90 jours, 10 actions sur 25, +3,33 %, +20,0 % pour une perte qui se réduit, `null` si le BPA d'avant vaut 0.

## 2. Backend : récupération à la demande et endpoint

- [x] 2.1 Ajouter dans `cache.py` la table `analyst_revisions` avec `read_revisions` et `write_revisions`, puis `RevisionsFetcher` dans `revisions.py`, calqué sur `NewsFetcher` : TTL de 24 h, une récupération par valeur à la fois, `with_retry`, pause de 15 min après un échec, horloge et fonction de récupération injectables. Vérifier par `pytest tests/test_revisions.py` avec une fausse source : première ouverture (`refreshing` vrai, `actions` et `eps` à `null`), aucun appel sur un cache de 10 h, une seule récupération pour 5 appels simultanés, cache conservé après un échec et nouvel essai 15 min plus tard, listes vides et `fetchedAt` mis à jour pour une valeur sans suivi, relecture après réouverture de la base.
- [x] 2.2 Dans `main.py`, ajouter `revisions` à `StockPageOut` et à `GET /api/stocks/{ticker}` (injection de `RevisionsFetcher` comme pour `NewsFetcher`). Vérifier dans `tests/test_api_stock_page.py` que la réponse contient `revisions`, que `votes` est calculé sans récupération, et qu'un rafraîchissement de marché ne lance aucune récupération de révisions.
- [x] 2.3 Mettre à jour `backend/README.md` (endpoint d'une valeur, bloc `revisions`, récupération à la demande, table `analyst_revisions`). Vérifier que les noms cités existent dans le code.

## 3. Frontend

- [x] 3.1 Ajouter les types de `revisions` dans `api.ts`. Dans `useStock.ts`, poursuivre l'interrogation tant que `data.revisions.refreshing` vaut `true`. Ajouter `EPS_REVISION_BANDS` et `epsRevisionTone` dans `colorScale.ts`. Vérifier par Vitest : `useStock` interroge jusqu'à `revisions.refreshing` = `false`, puis s'arrête ; `epsRevisionTone` donne −7,2 très défavorable, 0,4 neutre, −1 défavorable, +5 très favorable.
- [x] 3.2 Créer `components/AnalystRevisions.tsx` et l'insérer dans `StockPage.tsx`, entre le graphique et le consensus et les données approfondies. Il contient le titre, la ligne « Dérivée seconde : … » et trois groupes : votes (écarts signés et score, couleurs), décompte et liste des actions des courtiers, révisions de BPA. Il gère aussi les états « Chargement des révisions… », « Révisions indisponibles », « Votes indisponibles », « Aucune action de courtier sur 90 jours » et « Estimations de BPA indisponibles ». Ajouter les styles dans `app.css`, en jetons uniquement. Vérifier par des tests Vitest qui reprennent les scénarios de la spec `stock-page` : « +2 » favorable et « 2,10 → 2,00 », ligne Morgan Stanley, initiation sans opinion d'avant, « 6,20 USD · +3,3 % · ↑ 5 · ↓ 1 », états de chargement et ordre des sections.
- [x] 3.3 Mettre à jour `DESIGN.md`, section « Page d'une valeur » : nouvelle section 5 « Révisions des analystes », puis renuméroter. Vérifier que les jetons cités existent dans `tokens.css`.

## 4. Validation d'ensemble

- [x] 4.1 Mettre à jour `PLAN.md` (endpoint d'une valeur, feuille de route). Puis exécuter `openspec validate add-analyst-revisions --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`, et vérifier que tout passe.
- [ ] 4.2 Essai réel avec `.\start.ps1` : ouvrir la page de `AAPL` (US), de `SAP.DE` (Europe) et de `9984.T` (Nikkei), et vérifier les trois groupes, l'état de chargement puis l'arrivée des révisions, et l'absence de nouvel appel à la réouverture dans les 24 h. Si `currentPriceTarget` et `priorPriceTarget` manquent dans les vraies réponses Yahoo, le signaler.

## Workflow follow-up

- Archiver ce change une fois l'essai réel validé.
