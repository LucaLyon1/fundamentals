# Tasks

## 1. Backend : calculs déterministes

- [x] 1.1 Créer `backend/app/technicals.py` : moyennes mobiles simples 20/50/200 et écarts, dernier croisement 50/200, RSI 14 de Wilder, MACD 12/26/9 et dernier croisement, tendance (pente de la moyenne 200 sur 20 séances), pivots à 5 séances sur 126 séances avec les 2 supports et les 2 résistances les plus proches, range 52 semaines et écart au plus haut de la fenêtre. Vérifier par `pytest tests/test_technicals.py` : valeurs de référence sur séries synthétiques (RSI d'une série montante proche de 100, MACD d'une série constante à 0), `null` sous 200 séances, tendances haussière, baissière et neutre, aucune résistance au plus haut.
- [x] 1.2 Ajouter `market_breadth` et `technical_snapshot` dans `terminal_tools.py` (largeur par marché et par secteur sur l'univers en cache, avec la provenance de l'univers ; indicateurs sur l'historique `2y`). Vérifier dans `tests/test_terminal_tools.py` : médianes, part au-dessus de la moyenne 200 jours avec valeurs inconnues exclues, aucun appel réseau pour la largeur, et `technical_snapshot` sans historique qui renvoie des indicateurs `null`.

## 2. Backend : spécialistes

- [x] 2.1 Réécrire le registre de `terminal_agents.py` : `AgentSpec` avec `identity`, `profile` et `routine` ; spécialistes `market_strategist`, `financial_analyst` et `technical_analyst` ; sorties `StrategistOutput`, `AnalystOutput` et `TechnicalOutput` ; prompt système construit dans l'ordre identité, routine numérotée, sortie, `COMMON_RULES` ; consigne de screening « exactement `count` valeurs ». Retirer `trader_mentor` et `MentorOutput`. Vérifier dans `tests/test_terminal_agents.py` que chaque prompt système contient l'identité et les étapes dans l'ordre, que chaque agent ne reçoit que ses faits, et qu'un échec est rendu sans exception.
- [x] 2.2 Dans `terminal_ui.py`, élargir `ThesisSynthesisCard` (`agent` aux trois spécialistes plus les anciens `analyst` et `economist`, `sections` limitées à 4), ajouter `MarketBreadthCard`, `TechnicalSnapshotCard` et `selected_count` sur `DropScreenCard`, garder `MentorCritiqueCard` dans l'union, et décrire les nouvelles cartes dans `CARD_PURPOSE`. Vérifier dans `tests/test_terminal_ui.py` : nouvelles cartes valides, plus de 4 rubriques refusées, vue sauvegardée avec `MentorCritiqueCard` et `ThesisSynthesisCard` de l'Economist relue sans erreur.

## 3. Backend : orchestrateur

- [x] 3.1 Dans `terminal_service.py` : intentions (retrait de `thesis_critique`, ajout de `technical_analysis`, mise à jour de `STOCK_INTENTS`), questions de routage tirées des profils, question `wants_peers`, repli par intention, `long_history` forcé à `2y` quand le Technical Analyst est activé, et construction des faits `breadth` et `technicals` seulement pour leur spécialiste. Vérifier par des tests de flux SSE avec le client rejoué : activation multi-spécialistes, repli `technical_analysis` vers le Technical Analyst, `data_fetching` de l'historique 2 ans, et échec d'un spécialiste isolé.
- [x] 3.2 Cartes candidates : une `ThesisSynthesisCard` par spécialiste avec ses rubriques (Régime et Inclinaisons ; Valorisation et Catalyseurs ; Tendance, Niveaux clés et Invalidation), `MarketBreadthCard` (secteurs des valeurs étudiées, ou les onze), `TechnicalSnapshotCard` (une ligne par valeur, dans l'ordre), et `FundamentalsTableCard` sans pairs sauf si `wants_peers`. Vérifier par des tests : une valeur sans pairs donne 1 ligne, une demande de pairs en donne au plus 4, cinq valeurs citées donnent exactement 5 lignes dans chaque tableau.
- [x] 3.3 Screening : `count` dans `DropScreenParams` et dans la consigne du modèle léger (de 1 à 10, 5 par défaut), `_screen_card` limitée au panier tronqué à `count`, repli sur les `count` premières candidates si l'agent échoue, `selected_count` renseigné, `MAX_SCREEN_CARD_ROWS` retiré. Vérifier par des tests : 5 demandées sur 82 candidates donnent 5 lignes, 3 candidates donnent 3 lignes avec le message, et un agent en échec donne les 5 premières sans « Panier IA ».
- [x] 3.4 Mettre à jour `backend/README.md` (section Terminal IA : spécialistes, profils, routines, faits, intentions). Vérifier que les noms cités existent dans le code.

## 4. Frontend

- [x] 4.1 Mettre à jour `terminalTypes.ts` (agents, `sections`, `selectedCount`, deux nouvelles cartes) et `terminalLabels.ts` (libellés des spécialistes, badge « Expérimental », anciens libellés conservés). Vérifier avec `npm run build`.
- [x] 4.2 Dans `cards.tsx` et `GenUIRenderer.tsx`, rendre les rubriques de `ThesisSynthesisCard`, la `MarketBreadthCard` (marchés puis secteurs, performances connotées) et la `TechnicalSnapshotCard` (tendance en pastille, RSI connoté au-dessus de 70 et sous 30, « — » pour `null`). Remplacer « N affichées » par « N retenues sur M candidates » dans la `DropScreenCard`. Ajouter les styles dans `app.css`, en jetons uniquement. Vérifier par des tests Vitest : badge « Opinion IA · Technical Analyst · Expérimental », rubriques, nombre de lignes, en-tête du screening, ancienne `MentorCritiqueCard` toujours rendue.
- [x] 4.3 Mettre à jour `DESIGN.md`, section Terminal : badges des spécialistes, rubriques, deux nouvelles cartes, en-tête du screening. Vérifier que les jetons cités existent dans `tokens.css`.
- [x] 4.4 Tableau des valeurs en tête : dans `JevUISelector.select`, trier `DropScreenCard` puis `FundamentalsTableCard` avant les autres cartes, quelle que soit leur priorité ; dans `groupCards` et `TerminalCanvas`, ajouter le groupe « Valeurs » en tête (tableaux du dernier tour seulement) ; mettre à jour `DESIGN.md` (groupes du canvas). Vérifier par des tests : `test_terminal_ui.py` (tableau à priorité basse envoyé en premier), `useTerminal.test.ts` (groupe `stocks`, tableau épinglé ancien dans `pinned`), et un test du canvas sur l'ordre des groupes.
- [x] 4.5 Coordination : champ `role` dans `AgentSpec`, bloc ÉQUIPE dans le message de chaque spécialiste et règle commune « ta part seulement » ; en screening, Financial Analyst d'abord puis les autres en parallèle avec `basket` dans leurs faits (premières candidates si l'analyste échoue). Vérifier par des tests : `test_terminal_agents.py` (bloc ÉQUIPE présent, absent pour un spécialiste seul, `basket` transmis au Strategist et au Technical Analyst), `test_api_terminal.py` (ordre des événements `agent_completed` en screening, panier dans le prompt du Strategist, repli sur les premières candidates, exécution parallèle hors screening).

## 5. Validation d'ensemble

- [x] 5.1 Mettre à jour `PLAN.md` (agents du Terminal), puis exécuter `openspec validate add-specialist-agents --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.
- [ ] 5.2 Essai réel avec `.\start.ps1` : « 5 valeurs qui ont baissé sans raison » (5 lignes exactement), « Analyse SAP » (1 ligne), « Europe ou US, quels secteurs ? » (Market Strategist seul) et « Supports de TotalEnergies ? » (Technical Analyst). Vérifier les cartes et la télémétrie des agents.

## 6. Panier : historique et capitalisation

- [x] 6.1 En screening, après le Financial Analyst, récupérer 1 an de clôtures des valeurs du panier (`1y` dans `LONG_PERIODS` et les périodes des cartes), puis transmettre leurs indicateurs au Technical Analyst. Ajouter `marketCapEur` après `sector` dans `DROP_SCREEN_COLUMNS`. Vérifier par `pytest` : `data_fetching` des historiques `1y` du panier, `technicals` dans les faits du Technical Analyst, colonne de capitalisation ; et Vitest pour la période « 1 an ».

## Workflow follow-up

- Remplacer, au moment de l'archive, le paragraphe Purpose de la spec principale `ai-terminal` (qui nomme Analyst, Economist et Trader Mentor) par les trois spécialistes.
- Archiver ce change avant `add-basket-analytics`, rebasé sur celui-ci.
