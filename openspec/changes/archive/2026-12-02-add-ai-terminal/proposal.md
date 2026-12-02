# Proposal

## Why

L'application dispose déjà des données fondamentales (542 valeurs, détails approfondis, screener multi-marchés), du contexte macroéconomique (`Macro`) et des actualités de marché (`News`), mais l'utilisateur doit encore croiser manuellement ces onglets pour mener une analyse complète, valider une thèse de trading ou comparer des valeurs.

Un onglet conversationnel « Terminal » ajoute une couche d'intelligence artificielle hybride : un modèle System One (**TypeSafe Jev**) décide rapidement du routage, des données à récupérer et des blocs d'interface optimaux, tandis que des agents spécialisés (**Orchestrator**, **Analyst**, **Economist**, **Trader Mentor** — via **Anthropic Claude**) produisent une interface générative typée (**Option A**), ancrée exclusivement sur des chiffres déterministes.

## What Changes

- **Nouvel onglet « Terminal »** à l'URL `/terminal`, placé en dernière position (`Dashboard`, `Screener`, `Secteurs`, `Calendrier corporate`, `Macro`, `News`, `Terminal`).
- **Onglet global sans sélecteur d'indice** : comme `Screener`, `Macro` et `News`, `/terminal` masque la synthèse et la barre de filtres d'indice ; la barre supérieure affiche la vue active, l'état de connexion des modèles et un accès rapide aux vues sauvegardées.
- **Architecture IA hybride (Jev + Anthropic Claude)** :
  - clés `TYPESAFE_API_KEY` et `ANTHROPIC_API_KEY` chargées depuis `.env` ;
  - **TypeSafe Jev** (`Choice`, `Score`, `Noul`) assure en parallèle le routage d'intention, la sélection des agents actifs, la détection du besoin de données à la demande, l'élagage automatique des cartes non épinglées obsolètes et la sélection des cartes GenUI optimales ;
  - **Anthropic Claude** en deux niveaux de modèles : modèle léger (`Haiku`, configurable) pour les tâches utilitaires/extraction, et modèle de raisonnement (`Sonnet`, configurable) pour la synthèse qualitative des agents spécialisés (**Analyst**, **Economist**, **Trader Mentor**).
- **Ancrage déterministe et séparation Faits / Opinion** :
  - aucun chiffre financier n'est généré librement par un LLM : toutes les métriques affichées proviennent d'outils Python déterministes et du cache SQLite, avec horodatage `asOf` et statut `stale` ;
  - chaque carte distingue visuellement les **Données vérifiées (Faits)** de la **Synthèse / Opinion IA**.
- **Récupération de données à la demande** : si une analyse exige une donnée absente du cache quotidien (états financiers pluriannuels, historique étendu sur 2 à 5 ans, fiche d'une valeur non encore rafraîchie), les agents déclenchent un fetch Yahoo borné et mis en cache dans SQLite.
- **Canvas conversationnel, gestion des cartes et vues sauvegardées** :
  - démarrage sur un canvas vide avec suggestions ; tours de suivi conservant le fil de conversation ;
  - épinglage (`pin`) et suppression manuelle des cartes par l'utilisateur ; élagage automatique par Jev des cartes non épinglées devenues hors sujet ;
  - sauvegarde, renommage, réouverture et suppression des vues Terminal en SQLite.
- **Streaming SSE et UX d'attente futuriste** : flux `POST /api/terminal/stream` affichant en direct l'activation des agents, les récupérations à la demande, les décisions Jev et des squelettes Graphite avant l'apparition des cartes.
- **Passerelles inter-onglets** : boutons « Analyser dans Terminal » depuis la page d'une valeur (`/valeur/{ticker}`), le `Screener`, `Macro` et `News`.

## Capabilities

### New Capabilities
- `ai-terminal`: Orchestration multi-agents (Orchestrator, Analyst, Economist, Trader Mentor), moteur de décision TypeSafe Jev, adaptateur Anthropic Claude multi-niveaux, outils déterministes et fetch à la demande, contrat GenUI typé (Option A) conforme à `DESIGN.md`, streaming SSE, gestion du cycle de vie des cartes, vues sauvegardées et passerelles inter-onglets.

### Modified Capabilities
- `index-tabs`:
  - ajoute l'onglet `Terminal` à l'URL `/terminal` après `News` (en s'appuyant sur `add-macro-dashboard` et `add-market-news`) ;
  - exclut `Terminal` de la synthèse et de la barre de filtres d'indice.
- `index-navigation`:
  - masque les sélecteurs de marché et d'indice sur `/terminal` tout en conservant le choix courant pour le retour aux onglets d'indice ;
  - affiche l'état du Terminal (vue courante ou session active) dans la barre supérieure.

## Impact

- **Backend** :
  - nouveaux modules : `app/ai_clients.py` (protocoles et clients `TypeSafeJevClient` + `AnthropicClient` + adaptateurs mock/replay), `app/terminal_tools.py` (outils déterministes sur cache + fetch à la demande Yahoo), `app/terminal_agents.py` (Orchestrator, Analyst, Economist, Trader Mentor), `app/terminal_ui.py` (catalogue GenUI Pydantic Option A et sélecteur Jev), `app/terminal_service.py` (pipeline SSE et élagage des cartes) ;
  - `app/cache.py` : tables `on_demand_cache`, `terminal_sessions` et `terminal_views` ;
  - `app/models.py` et `app/main.py` (`POST /api/terminal/stream`, `GET/POST/DELETE /api/terminal/views`, `GET /api/terminal/status`) ;
  - `pyproject.toml` : ajout de `anthropic`, `typesafe-sdk` et `python-dotenv`.
- **Frontend** :
  - `router.ts`, `TabNav.tsx`, `TopBar.tsx`, `App.tsx` ;
  - nouveaux composants sous `frontend/src/components/terminal/` (`TerminalPage.tsx`, `TerminalCanvas.tsx`, `GenUIRenderer.tsx`, cartes typées conformes à `DESIGN.md`, `AgentPipelineBar.tsx`, `SavedViewsMenu.tsx`) ;
  - passerelles sur `StockPage.tsx`, `ScreenerPage.tsx`, `MacroPage.tsx` et `NewsPage.tsx` ;
  - `api.ts` (client SSE + API vues) et `styles/app.css`.

## Hors périmètre

- **Agent Product Structurer (Structureur)**, matrices de corrélation de paniers complexes, simulation de payoffs Autocall / Phoenix / BRC et fiches term-sheet : couverts par le change incrémental dédié `add-product-structurer`.
- **Exécution d'ordres ou connexion courtier** : aucune action de passage d'ordre réel.
- **Génération libre de code React/HTML ou de graphiques arbitraires hors catalogue** (Option B écartée au profit du catalogue strict Option A).
- **Authentification multi-utilisateurs et partage public de vues**.
- **Données temps réel payantes** (Bloomberg, Refinitiv, flux tick-by-tick).
