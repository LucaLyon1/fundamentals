# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Les onglets existants reposent sur FastAPI + SQLite (`cache.py`), React + TypeScript (`router.ts`, `App.tsx`, `TopBar.tsx`, `TabNav.tsx`) et la direction artistique Graphite de `DESIGN.md`. Jusqu'ici, le backend n'embarque aucun SDK d'IA et sert des endpoints JSON en lecture seule.

`add-ai-terminal` introduit une couche d'orchestration IA sans casser la rapidité ni la fiabilité déterministe des données existantes : **Jev** (System One, décision probabiliste rapide) pilote le contrôle de flux et le choix des cartes UI, **Anthropic Claude** rédige l'analyse qualitative spécialisée, et **Python** conserve le monopole absolu du calcul et du fetch des données.

## Goals / Non-Goals

**Goals :**
- Latence de routage et de décision UI sub-seconde grâce au passage en parallèle des questions typées vers Jev.
- Zéro hallucination numérique : toute valeur chiffrée dans le GenUI est injectée côté serveur depuis des outils déterministes.
- Interface générative 100 % cohérente avec `DESIGN.md` via un catalogue fermé et typé (Option A).
- Flux SSE progressif avec télémétrie claire et squelettes Graphite.
- Architecture testable hors ligne par injection de protocoles (`JevDecisionClient`, `LLMProvider`).

**Non-Goals :**
- Génération dynamique de JSX/HTML/CSS ou specs Vega arbitraires par le LLM.
- Stockage des produits structurés complexes (réservé au change suivant `add-product-structurer`).
- Streaming temps réel de cotations intraday.

## Decisions

### 1. Pipeline d'exécution d'un tour (`terminal_service.py`)

```
Prompt utilisateur + État canvas (cartes + épinglages) + Contexte inter-onglet
   │
   ▼  [Étape 1 : Jev System One — 1 appel parallèle]
   ├─► Choice: intent
   ├─► Noul: needs_analyst, needs_economist, needs_trader_mentor
   ├─► Noul: needs_on_demand_fetch
   └─► Noul (par carte non épinglée): keep_card_<id>
   │
   ▼  [Étape 2 : Extraction paramètres (Haiku / regex déterministe) + Outils Python]
   ├─► Élagage immédiat des cartes non épinglées avec keep_card < 0.45 (SSE card_pruned)
   ├─► Lecture SQLite (universe, snapshots, stock_details, macro_series, market_news)
   └─► Fetch à la demande Yahoo borné si donnée critique manquante (SSE data_fetching)
   │
   ▼  [Étape 3 : Agents spécialisés en parallèle (Claude Sonnet)]
   ├─► Analyst (fondamentaux, valorisation, pairs, états financiers)
   ├─► Economist (régime macro, taux, inflation, devises/matières premières)
   └─► Trader Mentor (volatilité, risque/rendement, biais, critères d'invalidation)
   │
   ▼  [Étape 4 : Jev System One — Sélection GenUI Option A]
   ├─► Noul (par type de carte candidat): include_<card_type>
   ├─► Score (par carte retenue): priority_score
   └─► Choice (par carte retenue): density (compact | standard | expanded)
   │
   ▼  [Étape 5 : Assemblage déterministe & Validation Pydantic]
   └─► Injection des chiffres Python + provenance + synthèses → SSE card_ready → done
```

### 2. Pourquoi un double passage Jev plutôt qu'un gros prompt d'outil unique
- Un LLM classique qui choisit à la fois les agents, les requêtes de données et la mise en page JSON d'interface coûte plusieurs secondes de génération de tokens et reste sujet à des erreurs de schéma.
- Jev évalue des dizaines de `Choice`/`Score`/`Noul` en parallèle sans décodage autoregressif, avec probabilités calibrées permettant des seuils explicites (ex. seuil d'élagage `0.45`, seuil d'activation agent `0.55`).
- Le registre d'agents est conçu de façon modulaire (`AgentSpec` / `AgentResult`) afin que `add-product-structurer` puisse ajouter `product_structurer` sans refondre l'orchestrateur.

### 3. Fetch à la demande et tables SQLite (`cache.py`, `terminal_tools.py`)
- Nouvelle table `on_demand_cache (key TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL, as_of TEXT NOT NULL)` pour stocker avec un TTL de 24 h :
  - états financiers Yahoo (`financials:{ticker}`) : compte de résultat, bilan, flux de trésorerie annuels/trimestriels ;
  - historiques longs (`history_long:{ticker}:{range}`) : `2y` ou `5y` pour comparaisons et volatilité longue ;
  - fiches à la demande pour un ticker `unavailable` ouvert avant le passage du compte-gouttes.
- Verrou par clé de fetch pour éviter les requêtes Yahoo redondantes sur appels simultanés ; réutilisation de `with_retry` (`retry.py`).
- Nouvelles tables `terminal_views (id TEXT PRIMARY KEY, title TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)` pour la persistance des vues sauvegardées (JSON contenant historique de conversation + cartes + état d'épinglage).

### 4. Contrat GenUI Option A (`terminal_ui.py` & `frontend/src/components/terminal/`)
- Chaque carte hérite d'une enveloppe commune :
  - `id: string`, `type: CardType`, `title: string`, `priority: number`, `density: "compact" | "standard" | "expanded"`, `pinned: boolean`, `epistemicKind: "facts" | "opinion" | "hybrid"`, `provenance: { sources: string[], asOf: string | null, stale: boolean }`.
- Tous les nombres sont formatés côté frontend avec les utilitaires existants (`tnum`, vrai signe moins `−`, espace fine insécable, dates `JJ mmm AA`, échelle de connotation `colorScale.ts` / `tokens.css`).
- Les cartes d'opinion (`ThesisSynthesisCard`, `MentorCritiqueCard`) affichent systématiquement un badge `Synthèse IA` ou `Opinion IA · Trader Mentor` et séparent tout tableau de chiffres dans des blocs `facts`.

### 5. Configuration `.env` et sécurité
- Chargement via `python-dotenv` au démarrage de FastAPI (`main.py` / `ai_clients.py`) :
  - `ANTHROPIC_API_KEY`
  - `TYPESAFE_API_KEY`
  - `JEV_MODEL` (défaut documenté, ex. `jev-latest` ou version épinglée)
  - `TERMINAL_FAST_MODEL` (défaut `claude-haiku-5-5`)
  - `TERMINAL_REASONING_MODEL` (défaut `claude-sonnet-5-5` ; repli côté serveur activé en cas de refus, bêta `server-side-fallback-2026-07-01`)
- Aucune clé n'est transmise dans les réponses HTTP ni stockée côté frontend.
