# Tasks

## 1. Backend : Clients IA, Configuration & Protocoles

- [ ] 1.1 Ajouter `anthropic`, `typesafe-sdk` et `python-dotenv` dans `backend/pyproject.toml` et charger `.env` au démarrage de l'application (`main.py` / config dédiée).
- [ ] 1.2 Créer `backend/app/ai_clients.py` définissant les protocoles `JevDecisionClient` et `LLMProvider`, les implémentations réelles (`TypeSafeJevClient`, `AnthropicLLMClient`), ainsi que les adaptateurs déterministes `ReplayJevClient` et `ReplayLLMClient` pour les tests hors ligne. Ajouter des tests unitaires sur les adaptateurs et la gestion d'erreur en l'absence de clé.

## 2. Backend : Outils déterministes, Fetch à la demande & Cache SQLite

- [ ] 2.1 Étendre `backend/app/cache.py` avec les tables `on_demand_cache` et `terminal_views`, et leurs opérations CRUD. Vérifier par tests unitaires la migration sur une base existante et les aller-retours JSON.
- [ ] 2.2 Créer `backend/app/terminal_tools.py` exposant les outils déterministes en lecture seule sur le cache (`lookup_stock`, `compare_stocks`, `run_screener_query`, `get_macro_snapshot`, `get_relevant_news`, `compute_risk_metrics`) ainsi que le fetch à la demande borné et verrouillé vers Yahoo Finance (états financiers pluriannuels, historique `2y`/`5y`, fiche complète manquante) avec `with_retry` et mise en cache `on_demand_cache`. Tester avec fixtures Yahoo enregistrées.

## 3. Backend : Agents, Sélection GenUI & Streaming SSE

- [ ] 3.1 Créer `backend/app/terminal_ui.py` définissant le schéma Pydantic strict du catalogue GenUI Option A (`KpiStripCard`, `FundamentalsTableCard`, `PriceChartCard`, `ConsensusCard`, `FinancialStatementsCard`, `MacroContextCard`, `RiskProfileCard`, `NewsImpactCard`, `ThesisSynthesisCard`, `MentorCritiqueCard`, métadonnées `provenance` et `epistemicKind`) ainsi que `JevUISelector` (`Noul`, `Score`, `Choice`). Tester la validation stricte des schémas.
- [ ] 3.2 Créer `backend/app/terminal_agents.py` implémentant le registre d'agents (`Analyst`, `Economist`, `Trader Mentor`) recevant exclusivement les résultats d'outils déterministes et produisant des sorties structurées séparant faits et opinion.
- [ ] 3.3 Créer `backend/app/terminal_service.py` orchestrant le pipeline complet (routage Jev → élagage des cartes non épinglées → outils/fetch à la demande → agents parallèles → sélection GenUI Jev → validation Pydantic) et générant le flux d'événements SSE (`routing`, `data_fetching`, `agent_started`, `agent_completed`, `ui_selecting`, `card_pruned`, `card_ready`, `message_delta`, `done`, `error`).
- [ ] 3.4 Ajouter dans `backend/app/main.py` les endpoints `GET /api/terminal/status`, `POST /api/terminal/stream`, `GET /api/terminal/views`, `POST /api/terminal/views`, `PATCH /api/terminal/views/{id}` et `DELETE /api/terminal/views/{id}`. Tester avec `TestClient` et clients IA simulés (flux SSE, élagage des cartes non épinglées vs épinglées, CRUD vues).

## 4. Frontend : Onglet Terminal, GenUI Option A & Passerelles

- [ ] 4.1 Mettre à jour `frontend/src/router.ts`, `TabNav.tsx`, `TopBar.tsx` et `App.tsx` pour ajouter l'onglet `Terminal` (`/terminal`) en dernière position, le retirer de `isIndexTab`, conserver le marché/indice lors des allers-retours, et afficher l'état IA + vue active dans `TopBar`.
- [ ] 4.2 Créer `frontend/src/terminalTypes.ts` (miroir strict TypeScript du catalogue GenUI Option A et des événements SSE) et étendre `frontend/src/api.ts` avec le lecteur de flux SSE (`streamTerminal`) et les appels `/api/terminal/views` et `/api/terminal/status`.
- [ ] 4.3 Créer les composants sous `frontend/src/components/terminal/` : `TerminalPage.tsx`, `AgentPipelineBar.tsx` (télémétrie en direct + squelettes Graphite), `TerminalCanvas.tsx` (grille responsive, épinglage/suppression de carte, transition d'élagage), `SavedViewsMenu.tsx` et `GenUIRenderer.tsx` avec toutes les cartes typées conformes à `DESIGN.md` (badge Faits vs Opinion IA, provenance `asOf`, formatage `tnum` et dates `JJ mmm AA`).
- [ ] 4.4 Ajouter les passerelles « Analyser dans Terminal » sur `StockPage.tsx`, `ScreenerPage.tsx`, `MacroPage.tsx` et `NewsPage.tsx` (navigation vers `/terminal` avec contexte préchargé).
- [ ] 4.5 Ajouter les styles dans `frontend/src/styles/app.css` en utilisant exclusivement les jetons de `tokens.css`, puis écrire les tests Vitest (`TerminalPage.test.tsx`, `GenUIRenderer.test.tsx`, `router.test.ts` / `TopBar.test.tsx`).

## 5. Documentation & Validation

- [ ] 5.1 Mettre à jour `PLAN.md`, `DESIGN.md` (section Terminal et distinction Faits / Opinion) et `backend/README.md` (variables `.env` et architecture Jev + Claude).
- [ ] 5.2 Exécuter `openspec validate add-ai-terminal --strict`, `pytest` et la suite front (`npm run lint`, `npm test`, `npm run build`).
