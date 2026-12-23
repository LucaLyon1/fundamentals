# Tasks

## 1. Backend

- [x] 1.1 `screener_agent.py` : catalogue du prompt, `ScreenerAgentOutput`, `to_query` (conversion, validation, capitalisation × 10⁹, secteurs vérifiés, critères invalides en non couvert, critères sans objet pour un indice) ; vérifier par des tests unitaires : PEG et région, capitalisation, secteur inconnu, PEG pour des indices, et chaque `MetricId` présent dans le prompt
- [x] 1.2 `ProductService.index_rows()` : indicateurs de cours des 17 indices et dividende estimé ; vérifier par un test sur historiques synthétiques (vol, perf, écarts) et un indice sans historique écarté
- [x] 1.3 Route `POST /api/screener/agent` : 422 sur phrase vide ou trop longue, indisponible sans clé ou sur échec, réponse actions ou indices filtrés et triés ; vérifier avec `ReplayLLMClient` dans `test_screener_agent.py`

## 2. Frontend

- [x] 2.1 `api.ts` et `ScreenerPage.tsx` : champ, bouton, Entrée, « Traduction… », « Compris », « Non couvert », indisponible, tableau « Indices » avec décompte ; `App.tsx` applique une requête d'actions comme un screen ouvert ; vérifier dans `ScreenerAgent.test.tsx` les scénarios de la spec
- [x] 2.2 `DESIGN.md` (champ de l'agent, tableau des indices) et capture headless de l'onglet Screener après une phrase ; vérifier : `npm test` passe, capture conforme

## Workflow follow-up

- Montrer l'agent au structureur avant d'archiver.
