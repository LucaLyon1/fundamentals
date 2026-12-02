# ai-terminal Specification

## Purpose

Fournit un espace de travail conversationnel et génératif dans l'onglet « Terminal » (`/terminal`). Un moteur System One (**TypeSafe Jev**) pilote le routage, l'élagage et la sélection d'une interface générative typée (**Option A**), alimentée par des agents spécialisés (**Analyst**, **Economist**, **Trader Mentor**) et ancrée sur des outils Python déterministes.

## Requirements

### Requirement: Configuration des clients IA hybrides
Le backend SHALL lire `ANTHROPIC_API_KEY` et `TYPESAFE_API_KEY` depuis l'environnement (`.env`) sans jamais les exposer au frontend. **Jev** (`JEV_MODEL`) ou Laya (voir « Moteur System One local Laya ») assure les décisions System One, et **Anthropic** utilise deux niveaux configurables : `TERMINAL_FAST_MODEL` (utilitaire) et `TERMINAL_REASONING_MODEL` (Analyst, Economist, Trader Mentor).

#### Scenario: Clés configurées dans .env
- **WHEN** `ANTHROPIC_API_KEY` et `TYPESAFE_API_KEY` sont présentes dans `.env`
- **THEN** `GET /api/terminal/status` retourne `anthropicConfigured: true` et `jevConfigured: true` sans exposer de secret

#### Scenario: Clé manquante au lancement d'une requête
- **WHEN** l'utilisateur soumet un prompt sans `ANTHROPIC_API_KEY` configurée
- **THEN** le flux renvoie un événement `error` explicite précisant la variable manquante

### Requirement: Moteur System One local Laya
Le moteur System One SHALL être **Laya** (modèle local servi par `laya-serve` à `LAYA_URL`, par défaut) ou **Jev**, choisi par `SYSTEM_ONE`, avec les mêmes questions (`noul`, `choice`, `score`). Les exigences qui nomment Jev s'appliquent au moteur choisi, y compris le scoring des news.

#### Scenario: Serveur Laya injoignable
- **WHEN** `SYSTEM_ONE` vaut `laya` et que `laya-serve` ne répond pas à `LAYA_URL`
- **THEN** `GET /api/terminal/status` retourne `jevConfigured: false`, et un prompt soumis renvoie un événement `error` qui indique de lancer `laya-serve`

### Requirement: Routage et décision System One par Jev
À chaque tour sur `/terminal`, l'Orchestrator SHALL interroger Jev en un appel parallèle (`Choice`, `Noul`) sur le prompt, l'historique récent et les cartes du canvas pour décider l'intention principale, les agents à activer (`analyst`, `economist`, `trader_mentor`), le besoin de fetch à la demande, et le maintien de chaque carte non épinglée.

#### Scenario: Requête multi-agents
- **WHEN** l'utilisateur demande « Compare NVDA et AMD compte tenu des taux US actuels et critique mon idée d'achat sur NVDA »
- **THEN** Jev active `analyst`, `economist` et `trader_mentor` en parallèle et classe l'intention

#### Scenario: Requête ciblée mono-agent
- **WHEN** l'utilisateur demande « Résume l'inflation US et la pente des taux »
- **THEN** Jev active uniquement `economist` sans lancer `analyst` ni `trader_mentor`

### Requirement: Outils déterministes et cache SQLite
Toutes les données chiffrées fournies aux agents et aux cartes UI SHALL provenir d'outils Python déterministes lisant en priorité le cache SQLite (`universe_quotes`, `snapshots`, `stock_details`, `macro_series`, `market_news`). Aucun LLM ne calcule ni n'invente de métrique financière.

#### Scenario: Données déjà en cache
- **WHEN** l'utilisateur analyse `AAPL` dont la fiche complète date de moins de 24 h et qu'aucun état pluriannuels n'est requis
- **THEN** aucun appel réseau Yahoo n'est déclenché

### Requirement: Fetch Yahoo à la demande
Lorsqu'une donnée critique manque ou est périmée (> 24 h) — états financiers pluriannuels (`income`, `balance`, `cashflow`), historique `2y`/`5y`, ou fiche `unavailable` — le backend SHALL lancer un fetch Yahoo borné avec `with_retry` et verrou par clé, persister le résultat dans `on_demand_cache`, et émettre `data_fetching` (ou `stale`/`null` si échec).

#### Scenario: Fetch à la demande déclenché
- **WHEN** l'utilisateur demande l'évolution de la marge et du bilan sur 4 ans d'une société absente de `on_demand_cache`
- **THEN** le serveur émet `data_fetching`, récupère les états financiers auprès de Yahoo, les persiste en SQLite, et alimente la carte avec `asOf`

### Requirement: Ancrage et séparation Faits / Opinion
Chaque carte GenUI SHALL injecter ses valeurs numériques exclusivement depuis les sorties d'outils Python, porter un bloc `provenance` (`sources`, `asOf`, `stale`), et distinguer visuellement les **Données vérifiées (Faits)** de l'**Analyse & Opinion IA** (`Analyst`, `Economist`, `Trader Mentor`).

#### Scenario: Traçabilité d'une métrique
- **WHEN** une carte affiche un PER de `28,4` pour `MSFT`
- **THEN** la valeur `28.4` provient de l'outil Python et la carte expose `provenance.asOf` et `provenance.sources`

#### Scenario: Séparation Faits / Opinion
- **WHEN** `Trader Mentor` affiche ses réserves comportementales et critères d'invalidation
- **THEN** la carte affiche un badge explicite « Opinion IA · Trader Mentor » distinct des blocs de métriques vérifiées

### Requirement: Détection d'une demande de screening des baisses
Quand la demande ne cite aucune valeur, le modèle léger SHALL dire, en parallèle du routage, si elle cherche des valeurs en baisse sans justification économique, et en lire la période, la baisse minimale, les marchés et les secteurs. Une demande qui cite une valeur n'est jamais traitée comme un screening.

#### Scenario: Valeur citée
- **WHEN** l'utilisateur cite une valeur, par exemple « Pourquoi NVDA a-t-elle baissé sans raison ? »
- **THEN** aucun screening n'est lancé et la valeur est analysée comme d'ordinaire

### Requirement: Screening des baisses sans justification visible
Un outil déterministe SHALL parcourir tout l'univers en cache et ne garder que les valeurs en baisse dont le chiffre d'affaires et les bénéfices croissent, la marge opérationnelle est positive et le consensus reste à l'achat avec un upside d'au moins 10 % ; une donnée manquante exclut la valeur. L'Analyst SHALL en tirer un panier de 4 à 6 valeurs et écarter celles dont la baisse a une cause visible.

#### Scenario: Panier de baisses injustifiées
- **WHEN** l'utilisateur demande un panier d'actions qui ont baissé sans justification économique, sans citer de valeur
- **THEN** le flux annonce l'intention `drop_screen`, une étape « Screening de l'univers », puis une `DropScreenCard` (critères en clair, variation comparée à la médiane du secteur, panier de l'Analyst en tête et marqué « Panier IA ») et la synthèse de l'Analyst

### Requirement: Modification des cartes du canvas
Une demande qui porte sur les cartes affichées (lignes, colonnes, tri, suppression d'une carte) SHALL les modifier sur place, d'après leur contenu envoyé par le client : la carte garde son `id` et est revalidée, et ses nouvelles valeurs viennent des outils Python. Une demande qui ne fait que modifier le canvas SHALL n'ajouter aucune carte et ne lancer aucun agent.

#### Scenario: Retirer une ligne et ajouter une colonne
- **WHEN** le canvas montre une `DropScreenCard` et l'utilisateur demande « Retire NVDA du tableau et ajoute une colonne bêta »
- **THEN** le flux annonce l'intention `canvas_edit` sans agent, renvoie la carte en `card_ready` avec le même `id`, sans NVDA et avec la colonne `beta`, et la réponse décrit ces changements

#### Scenario: Modification et nouvelle question
- **WHEN** la demande retire une carte et pose une nouvelle question d'analyse
- **THEN** la carte est retirée (`card_pruned`), puis le tour se poursuit normalement avec agents et nouvelles cartes

#### Scenario: Tableau vidé
- **WHEN** une modification retire toutes les lignes d'un tableau
- **THEN** la carte est retirée du canvas

### Requirement: Catalogue GenUI typé (Option A)
Le backend SHALL valider chaque carte avant envoi via un schéma Pydantic strict (union discriminée par `type`) couvrant : `KpiStripCard`, `FundamentalsTableCard`, `PriceChartCard`, `ConsensusCard`, `FinancialStatementsCard`, `MacroContextCard`, `RiskProfileCard`, `NewsImpactCard`, `DropScreenCard`, `ThesisSynthesisCard` et `MentorCritiqueCard`. Le frontend SHALL les rendre conformément à `DESIGN.md`.

#### Scenario: Validation stricte d'une carte
- **WHEN** le backend assemble un payload GenUI contenant une carte `FundamentalsTableCard`
- **THEN** le modèle Pydantic valide ses champs typés et le frontend TypeScript le rend via son composant dédié sans code ni HTML dynamique

### Requirement: Sélection optimale des cartes par Jev
Après exécution des outils et synthèse des agents, **Jev** SHALL évaluer en parallèle les types de cartes candidats (`Noul`), leur ordre de priorité (`Score`) et leur densité (`Choice` : `compact`, `standard`, `expanded`) afin d'afficher uniquement les cartes optimales pour la requête.

#### Scenario: Sélection optimale de densité
- **WHEN** l'utilisateur demande une simple vérification de valorisation sur un titre
- **THEN** Jev privilégie un jeu resserré de cartes (`KpiStripCard`, `ConsensusCard`, `ThesisSynthesisCard`) plutôt que tout le catalogue

### Requirement: Canvas conversationnel et élagage intelligent
À l'ouverture sans vue chargée, `/terminal` SHALL présenter un canvas vide avec champ de prompt et suggestions. L'utilisateur peut épingler ou supprimer toute carte. Lors d'un tour de suivi, toute carte non épinglée jugée non pertinente par Jev (`noul < 0.45`) SHALL être retirée automatiquement (`card_pruned`), tandis que les cartes épinglées restent intactes.

#### Scenario: Élagage automatique sur changement de sujet
- **WHEN** l'utilisateur épingle `MacroContextCard`, laisse `FundamentalsTableCard` sur `AAPL` non épinglée, puis demande « Analyse maintenant ASML et sa croissance »
- **THEN** Jev conserve `MacroContextCard` épinglée, retire la carte `AAPL` (`card_pruned`), et ajoute les cartes d'`ASML`

### Requirement: Vues sauvegardées en SQLite
L'utilisateur SHALL pouvoir sauvegarder la vue Terminal courante (titre, fil de conversation, cartes et épinglages) en SQLite (`POST /api/terminal/views`), lister (`GET /api/terminal/views`), rouvrir, renommer (`PATCH`) et supprimer (`DELETE`) ses vues sauvegardées.

#### Scenario: Sauvegarde et réouverture d'une vue
- **WHEN** l'utilisateur sauvegarde son canvas sous « Thèse Semis EU », quitte l'onglet puis rouvre la vue depuis le menu
- **THEN** le canvas et le fil de conversation exacts sont restaurés depuis SQLite

### Requirement: Streaming SSE et retour visuel progressif
`POST /api/terminal/stream` SHALL renvoyer un flux `text/event-stream` émettant `routing`, `data_fetching`, `agent_started`, `agent_completed`, `ui_selecting`, `card_pruned`, `card_ready`, `message_delta`, `done` et `error`. Le frontend SHALL afficher la télémétrie des agents actifs et des squelettes Graphite avant l'arrivée des cartes.

#### Scenario: Retour progressif avant la fin de l'analyse
- **WHEN** l'utilisateur soumet une requête impliquant `economist` et `analyst`
- **THEN** la barre de télémétrie affiche immédiatement l'étape de routage Jev, puis l'avancement des agents et des squelettes Graphite avant les événements `card_ready`

### Requirement: Passerelles inter-onglets vers Terminal
Les onglets existants SHALL proposer des raccourcis contextuels vers `/terminal` :
- sur la page d'une valeur (`/valeur/{ticker}`) : « Analyser dans Terminal » ;
- sur `Screener` (`/screener`) : « Analyser la sélection dans Terminal » ;
- sur `Macro` (`/macro`) : « Interpréter le régime macro » ;
- sur `News` (`/news`) : `"Analyze in Terminal"`.

#### Scenario: Ouverture depuis une fiche valeur
- **WHEN** l'utilisateur clique sur « Analyser dans Terminal » depuis `/valeur/NVDA`
- **THEN** l'application navigue vers `/terminal` avec le contexte `NVDA` préchargé et prêt à exécuter

### Requirement: Adaptateurs déterministes pour les tests automatisés
Le backend SHALL abstraire les appels externes via des protocoles injectables (`JevDecisionClient`, `LLMProvider`) afin que les suites `pytest` et `vitest` exécutent le routage, l'élagage, la validation GenUI et le flux SSE avec des adaptateurs simulés/rejoués, sans appel réseau ni consommation de crédits API.

#### Scenario: Suite de tests hors ligne
- **WHEN** la suite `pytest` est exécutée sans `ANTHROPIC_API_KEY` ni `TYPESAFE_API_KEY`
- **THEN** tous les tests du Terminal passent grâce aux adaptateurs déterministes injectés
