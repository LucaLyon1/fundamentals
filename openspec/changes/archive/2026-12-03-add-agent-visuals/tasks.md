# Tasks

## 1. Backend : DCF

- [x] 1.1 Ajouter `Ordinary Shares Number` à `STATEMENT_LINES`. Créer `backend/app/valuation.py` : `dcf_inputs` (exclusions : secteur Financial Services, moins de deux exercices de chiffre d'affaires et de free cash flow, aucun nombre d'actions ; repli capitalisation / clôture, pence divisés par 100), `DcfAssumptions` avec ses bornes, et `dcf` (projections, Gordon-Shapiro, pont, valeur par action, potentiel ou mention de devise, sensibilité 5 × 5 avec `null` sous 1 point d'écart). Vérifier par `pytest tests/test_valuation.py` avec chaque scénario chiffré de la spec `valuation-models` : 100 / 255 / 355 / 320 / 32, +28 %, cellule centrale 32, coin `null`, banque écartée, HSBC sans potentiel, WACC − g < 2 points refusé.

## 2. Backend : grammaire et bibliothèque

- [x] 2.1 Créer `backend/app/visual_grammar.py` : `VisualSpec` strict, table des jeux de données et des combinaisons permises, refus du HTML, des données littérales et des tickers, limites (5 séries, 40 points, 7 × 7, 10 × 8, titres et libellés). Ajouter `resolve(spec, facts)` (points, lignes, matrice ou étapes, valeurs omises, troncature) et une série `rsi_series` dans `technicals.py`. Vérifier par `pytest tests/test_visual_grammar.py` : quadrant accepté, `html` et `<script>` refusés, champ inconnu refusé avec son motif, série littérale refusée, repères RSI acceptés, 60 valeurs → 40 avec « 40 valeurs sur 60 », valeur sans P/E prévisionnel omise et nommée, nature `opinion` pour `dcf`.
- [x] 2.2 Créer `backend/app/visual_library.py` : les 9 modèles intégrés (validés au chargement), la table `visual_templates` dans `cache.py`, `templates(agent)` (intégrés et `kept`), `add_draft`, `keep`, `remove` (409 pour un intégré) et la purge des brouillons de plus de 30 jours. Vérifier par `pytest tests/test_visual_library.py` : 3 intégrés par spécialiste, brouillon absent du choix, `keep` puis relecture après réouverture de la base, purge à 30 jours, refus de retirer un intégré.

## 3. Backend : pipeline du tour

- [x] 3.1 Dans `terminal_agents.py`, ajouter `dcf: list[DcfAssumptions]` à `AnalystOutput`, la consigne `dcfInputs` dans ses règles de sortie, et le modèle de sortie `VisualTemplateDraft` avec son prompt de construction (grammaire générée depuis le schéma). Dans `terminal_service.py` : récupération des états financiers pour 1 à 3 valeurs quand le Financial Analyst est activé sur une analyse ou une comparaison, `dcfInputs` dans ses faits, calcul du DCF et notes de refus. Vérifier dans `tests/test_api_terminal.py` : `dcfInputs` transmis pour SAP, absent pour 5 valeurs, note pour une banque, hypothèses hors bornes notées.
- [x] 3.2 Toujours dans `terminal_service.py` : la décision System One par spécialiste (en parallèle de la sélection), au plus 2 visuels résolus en `AgentVisualCard` (ajoutée dans `terminal_ui.py` et `CARD_PURPOSE`), la création à la volée (au plus une, avec un second essai), les événements `visual_building` et `visual_failed`, l'ordre d'envoi des cartes, et les visuels et notes transmis à la réponse. Vérifier par des tests SSE avec les clients rejoués : DCF → 2 visuels opinion ; quadrant du Strategist en faits ; brouillon ignoré ; création réussie (`visual_building` puis `card_ready` de même identifiant, modèle en `draft`) ; deux refus (`visual_failed`, tour terminé, note) ; spécialiste en échec sans visuel ; au plus une création par tour.
- [x] 3.3 Dans `main.py`, ajouter `GET /api/terminal/visuals/templates`, `POST …/{id}/keep` et `DELETE …/{id}`. Vérifier dans `tests/test_api_terminal.py` : liste par spécialiste, `keep` d'un brouillon, 404 pour un identifiant inconnu, 409 sur un intégré.
- [x] 3.4 Mettre à jour `backend/README.md` (visuels, grammaire, bibliothèque, DCF, endpoints, événements). Vérifier que les noms cités existent dans le code.

## 4. Frontend

- [x] 4.1 Ajouter dans `terminalTypes.ts` `AgentVisualCard`, `VisualSpec`, `ResolvedVisual` et les événements `visual_building` et `visual_failed`. Dans `useTerminal.ts`, ajouter `turn.building`. Dans `TerminalCanvas.tsx`, la carte de chargement en tête de « Données vérifiées ». Dans `terminalLabels.ts`, les badges « Faits vérifiés · Visuel du <spécialiste> » et « Opinion IA · <spécialiste> ». Vérifier par Vitest : `visual_building` ajoute la carte de chargement, `card_ready` du même identifiant la remplace, `visual_failed` la retire ; badges.
- [x] 4.2 Créer `components/terminal/visuals.tsx` (ligne, barres, nuage avec quadrants, cascade, carte de chaleur, tableau, « Voir les données ») et le brancher dans `GenUIRenderer.tsx`. Ajouter les styles dans `app.css`, en jetons uniquement. Vérifier par Vitest : un rendu par `kind` avec son libellé accessible, les 4 libellés de quadrant, une cascade de 6 étapes sur le cas de référence, une cellule `null` en « — », le tableau de « Voir les données », et la mention « 40 valeurs sur 60 ».
- [x] 4.3 Ajouter la pastille « Nouveau modèle » et le bouton « Garder dans la bibliothèque » (`keepVisualTemplate` dans `api.ts`), et le menu « Bibliothèque » dans l'en-tête du Terminal (liste par spécialiste, « Retirer » sur les modèles gardés). Vérifier par Vitest : le clic appelle l'API et le bouton devient « Dans la bibliothèque » ; « Retirer » appelle `DELETE` ; aucun « Retirer » sur un intégré.
- [x] 4.4 Mettre à jour `DESIGN.md`, section Terminal : visuels des spécialistes, carte de chargement, pastille et bouton, menu Bibliothèque, rendu de chaque type de visuel. Vérifier que les jetons cités existent dans `tokens.css`.

## 6. Visuels sans demande explicite

- [x] 6.1 Dans `terminal_service.py`, classer les modèles au lieu de les filtrer : le mieux classé qui a des données est toujours montré, un second à partir de 0,5. Ajouter au Financial Analyst « Marges », « Multiples de valorisation » et « Chiffre d'affaires et free cash flow ». Dans `visual_grammar.py`, une ligne de cours à plusieurs séries ne porte que sur une valeur. Vérifier par `pytest` : visuel montré sans réponse à 0,5, second visuel à 0,5, six modèles du Financial Analyst, ligne multi-séries refusée sur plusieurs valeurs.
- [x] 6.2 Mettre à jour `backend/README.md`, `DESIGN.md` et la phrase d'usage des modèles. Vérifier `openspec validate add-agent-visuals --strict`.

## 5. Validation d'ensemble

- [x] 5.1 Mettre à jour `PLAN.md` (Terminal, feuille de route), puis exécuter `openspec validate add-agent-visuals --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.
- [ ] 5.2 Essai réel avec `.\start.ps1` : « Quelle valeur intrinsèque pour SAP ? » (pont et sensibilité DCF), « Europe ou US, quels secteurs ? » (quadrant de rotation), « Supports de TotalEnergies ? » (cours, moyennes et niveaux), et une demande sans modèle adapté (carte de chargement, « Nouveau modèle », puis « Garder »). Vérifier la latence et la cohérence des chiffres.

## Workflow follow-up

- Archiver `add-specialist-agents` avant ce change : les deltas `ai-terminal` de ce change partent du catalogue qu'il définit.
