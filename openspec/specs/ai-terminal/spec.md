# ai-terminal Specification

## Purpose

Fournit un espace de travail conversationnel et génératif dans l'onglet « Terminal » (`/terminal`). Un moteur System One (**Laya** en local, ou **TypeSafe Jev**) pilote le routage, l'élagage et la sélection d'une interface générative typée (**Option A**), alimentée par trois spécialistes (**Market Strategist**, **Financial Analyst**, **Technical Analyst**, spec `terminal-specialists`) et ancrée sur des outils Python déterministes.

## Requirements

### Requirement: Configuration des clients IA hybrides
Le backend SHALL lire `ANTHROPIC_API_KEY` et `TYPESAFE_API_KEY` depuis l'environnement (`.env`) sans jamais les exposer au frontend. **Jev** (`JEV_MODEL`) ou Laya (voir « Moteur System One local Laya ») assure les décisions System One, et **Anthropic** utilise deux niveaux configurables : `TERMINAL_FAST_MODEL` (utilitaire) et `TERMINAL_REASONING_MODEL` (Market Strategist, Financial Analyst, Technical Analyst).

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
À chaque tour sur `/terminal`, l'Orchestrator SHALL interroger Jev en un appel parallèle (`Choice`, `Noul`) sur le prompt, l'historique récent, les cartes du canvas et le profil structureur pour décider l'intention principale (dont `basket`, distincte de `comparison`), les spécialistes à activer (`market_strategist`, `financial_analyst`, `technical_analyst`) d'après leur profil, le besoin de fetch à la demande, le besoin de pairs, et le maintien de chaque carte non épinglée.

#### Scenario: Requête multi-agents
- **WHEN** l'utilisateur demande « Compare NVDA et AMD compte tenu des taux US actuels, et dis-moi où en sont leurs graphiques »
- **THEN** Jev active `market_strategist`, `financial_analyst` et `technical_analyst` en parallèle et classe l'intention

#### Scenario: Requête ciblée mono-agent
- **WHEN** l'utilisateur demande « Résume l'inflation US et la pente des taux »
- **THEN** Jev active uniquement `market_strategist`

#### Scenario: Idée de trade
- **WHEN** l'utilisateur présente une idée, par exemple « Je pense acheter Airbus avant les résultats, bonne idée ? »
- **THEN** l'intention n'est pas `thesis_critique`, qui n'existe plus, et les spécialistes utiles à la question sont activés

#### Scenario: Panier plutôt que comparaison
- **WHEN** l'utilisateur demande « Fais-moi un panier NVDA, AMD, ASML »
- **THEN** l'intention décidée est `basket`

#### Scenario: Comparaison sans panier
- **WHEN** l'utilisateur demande « Compare NVDA et AMD sur la valorisation »
- **THEN** l'intention décidée est `comparison`

### Requirement: Outils déterministes et cache SQLite
Toutes les données chiffrées fournies aux agents et aux cartes UI SHALL provenir d'outils Python déterministes lisant en priorité le cache SQLite (`universe_quotes`, `snapshots`, `stock_details`, `macro_series`, `market_news`). Aucun LLM ne calcule ni n'invente de métrique financière.

#### Scenario: Données déjà en cache
- **WHEN** l'utilisateur analyse `AAPL` dont la fiche complète date de moins de 24 h et qu'aucun état pluriannuels n'est requis
- **THEN** aucun appel réseau Yahoo n'est déclenché

### Requirement: Fetch Yahoo à la demande
Lorsqu'une donnée critique manque ou est périmée (> 24 h) — états financiers pluriannuels (`income`, `balance`, `cashflow`), historique `1y`/`2y`/`5y`, historique complet `max` d'une valeur d'un panier construit, ou fiche `unavailable` — le backend SHALL lancer un fetch Yahoo borné avec `with_retry` et verrou par clé, persister le résultat dans `on_demand_cache`, et émettre `data_fetching` (ou `stale`/`null` si échec).

#### Scenario: Fetch à la demande déclenché
- **WHEN** l'utilisateur demande l'évolution de la marge et du bilan sur 4 ans d'une société absente de `on_demand_cache`
- **THEN** le serveur émet `data_fetching`, récupère les états financiers auprès de Yahoo, les persiste en SQLite, et alimente la carte avec `asOf`

#### Scenario: Historique complet d'un panier
- **WHEN** l'utilisateur demande un panier de trois valeurs dont une seule a son historique complet de moins de 24 h en cache
- **THEN** le serveur émet `data_fetching` pour les deux autres historiques complets, les persiste, et ne refait pas l'appel pour la troisième

### Requirement: Ancrage et séparation Faits / Opinion
Chaque carte GenUI SHALL injecter ses valeurs numériques exclusivement depuis les sorties d'outils Python, porter un bloc `provenance` (`sources`, `asOf`, `stale`), et distinguer visuellement les **Données vérifiées (Faits)** de l'**Analyse & Opinion IA** (`Market Strategist`, `Financial Analyst`, `Technical Analyst`).

#### Scenario: Traçabilité d'une métrique
- **WHEN** une carte affiche un PER de `28,4` pour `MSFT`
- **THEN** la valeur `28.4` provient de l'outil Python et la carte expose `provenance.asOf` et `provenance.sources`

#### Scenario: Séparation Faits / Opinion
- **WHEN** le Technical Analyst affiche sa tendance et ses niveaux clés
- **THEN** la carte affiche un badge explicite « Opinion IA · Technical Analyst » distinct des blocs de métriques vérifiées

### Requirement: Détection d'une demande de screening des baisses
Quand la demande ne cite aucune valeur, le modèle léger SHALL dire, en parallèle du routage, si elle cherche des valeurs en baisse sans justification économique, et en lire la période, la baisse minimale, les marchés, les secteurs et le nombre de valeurs voulu (de 1 à 10, 5 par défaut). Une demande qui cite une valeur n'est jamais traitée comme un screening.

#### Scenario: Valeur citée
- **WHEN** l'utilisateur cite une valeur, par exemple « Pourquoi NVDA a-t-elle baissé sans raison ? »
- **THEN** aucun screening n'est lancé et la valeur est analysée comme d'ordinaire

#### Scenario: Nombre de valeurs demandé
- **WHEN** l'utilisateur demande « 5 valeurs qui ont baissé sans raison »
- **THEN** le nombre de valeurs lu est 5

### Requirement: Screening des baisses sans justification visible
Un outil déterministe SHALL parcourir tout l'univers en cache et ne garder que les valeurs en baisse dont le chiffre d'affaires et les bénéfices croissent, la marge opérationnelle est positive et le consensus reste à l'achat avec un upside d'au moins 10 %. Une donnée manquante exclut la valeur. Le Financial Analyst SHALL en retenir exactement le nombre de valeurs demandé, ou toutes les candidates s'il y en a moins, en écartant celles dont la baisse a une cause visible.

#### Scenario: Panier de baisses injustifiées
- **WHEN** l'utilisateur demande un panier de 5 actions qui ont baissé sans justification économique, sans citer de valeur, et que 82 valeurs répondent aux critères
- **THEN** le flux annonce l'intention `drop_screen` et une étape « Screening de l'univers ». La `DropScreenCard` qui suit compte exactement 5 lignes, toutes choisies par le Financial Analyst, avec les critères en clair et « 5 retenues sur 82 candidates » en tête. La synthèse du Financial Analyst vient ensuite

#### Scenario: Moins de candidates que demandé
- **WHEN** l'utilisateur demande 5 valeurs et que seules 3 répondent aux critères
- **THEN** la `DropScreenCard` compte 3 lignes et la réponse indique que les critères n'en retiennent pas davantage

#### Scenario: Sélection indisponible
- **WHEN** le Financial Analyst échoue pendant un screening de 5 valeurs
- **THEN** la `DropScreenCard` montre les 5 premières candidates par ordre du screening, sans pastille « Panier IA »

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
Le backend SHALL valider chaque carte avant envoi via un schéma Pydantic strict (union discriminée par `type`) couvrant : `KpiStripCard`, `FundamentalsTableCard`, `PriceChartCard`, `ConsensusCard`, `FinancialStatementsCard`, `MacroContextCard`, `MarketBreadthCard`, `RiskProfileCard`, `TechnicalSnapshotCard`, `NewsImpactCard`, `DropScreenCard`, `BasketCard`, `ThesisSynthesisCard`, `MentorCritiqueCard` et `AgentVisualCard`. Le frontend SHALL les rendre conformément à `DESIGN.md`.

#### Scenario: Validation stricte d'une carte
- **WHEN** le backend assemble un payload GenUI contenant une carte `FundamentalsTableCard`
- **THEN** le modèle Pydantic valide ses champs typés et le frontend TypeScript le rend via son composant dédié sans code ni HTML dynamique

#### Scenario: Visuel d'un spécialiste
- **WHEN** le backend assemble une `AgentVisualCard` de type `scatter`
- **THEN** sa spécification et ses données résolues sont validées, et le frontend la rend avec son composant de nuage de points, sans code ni HTML venus du modèle

#### Scenario: Panier invalide
- **WHEN** le backend assemble une `BasketCard` dont un verdict de fondamentaux n'est ni « Solides », « Mixtes », « Fragiles » ni « Inconnus »
- **THEN** la validation échoue et la carte n'est pas envoyée

### Requirement: Sélection optimale des cartes par Jev
Après exécution des outils et synthèse des agents, **Jev** SHALL évaluer en parallèle, avec le profil structureur, les types de cartes candidats (`Noul`), leur ordre de priorité (`Score`) et leur densité (`Choice` : `compact`, `standard`, `expanded`) afin d'afficher uniquement les cartes optimales pour la requête. Pour l'intention `basket`, la `BasketCard` est toujours retenue.

#### Scenario: Sélection optimale de densité
- **WHEN** l'utilisateur demande une simple vérification de valorisation sur un titre
- **THEN** Jev privilégie un jeu resserré de cartes (`KpiStripCard`, `ConsensusCard`, `ThesisSynthesisCard`) plutôt que tout le catalogue

#### Scenario: Panier toujours affiché
- **WHEN** l'intention est `basket` et que Jev juge la `BasketCard` non pertinente
- **THEN** la `BasketCard` est tout de même affichée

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
`POST /api/terminal/stream` SHALL renvoyer un flux `text/event-stream` émettant `routing`, `data_fetching`, `agent_started`, `agent_completed`, `ui_selecting`, `card_pruned`, `visual_building`, `visual_failed`, `card_ready`, `message_delta`, `done` et `error`. Le frontend SHALL afficher la télémétrie des agents actifs et des squelettes Graphite avant l'arrivée des cartes.

#### Scenario: Retour progressif avant la fin de l'analyse
- **WHEN** l'utilisateur soumet une requête impliquant `economist` et `analyst`
- **THEN** la barre de télémétrie affiche immédiatement l'étape de routage Jev, puis l'avancement des agents et des squelettes Graphite avant les événements `card_ready`

#### Scenario: Visuel en construction
- **WHEN** un spécialiste crée un modèle de visuel à la volée
- **THEN** le flux émet `visual_building` avec un identifiant de construction et le spécialiste, puis `card_ready` avec la carte du même identifiant, ou `visual_failed` si la construction échoue

### Requirement: Adaptateurs déterministes pour les tests automatisés
Le backend SHALL abstraire les appels externes via des protocoles injectables (`JevDecisionClient`, `LLMProvider`) afin que les suites `pytest` et `vitest` exécutent le routage, l'élagage, la validation GenUI et le flux SSE avec des adaptateurs simulés/rejoués, sans appel réseau ni consommation de crédits API.

#### Scenario: Suite de tests hors ligne
- **WHEN** la suite `pytest` est exécutée sans `ANTHROPIC_API_KEY` ni `TYPESAFE_API_KEY`
- **THEN** tous les tests du Terminal passent grâce aux adaptateurs déterministes injectés

### Requirement: Cartes des anciens agents dans les vues sauvegardées
La `MentorCritiqueCard` et les `ThesisSynthesisCard` de l'Analyst et de l'Economist SHALL rester valides et rendues pour relire les vues sauvegardées, mais aucun tour ne les produit plus.

#### Scenario: Vue sauvegardée avant le changement d'agents
- **WHEN** l'utilisateur rouvre une vue sauvegardée qui contient une `MentorCritiqueCard` et une `ThesisSynthesisCard` de l'Economist
- **THEN** la vue s'ouvre sans erreur et les deux cartes s'affichent avec leurs badges d'origine

### Requirement: Tableaux limités aux valeurs demandées
Un tableau de valeurs produit par un tour SHALL ne montrer que les valeurs que la demande vise : citées, retenues pour un nombre demandé, ou issues du fil. Les pairs de secteur SHALL n'y être ajoutés que si la demande réclame une comparaison aux pairs ou au secteur. Les spécialistes reçoivent toujours les pairs dans leurs faits.

#### Scenario: Une valeur sans demande de pairs
- **WHEN** l'utilisateur demande « Analyse les fondamentaux de SAP »
- **THEN** la `FundamentalsTableCard` compte une seule ligne, SAP

#### Scenario: Comparaison aux pairs demandée
- **WHEN** l'utilisateur demande « SAP face à ses pairs »
- **THEN** la `FundamentalsTableCard` compte SAP et au plus 3 pairs de son secteur

#### Scenario: Cinq valeurs citées
- **WHEN** l'utilisateur cite cinq valeurs
- **THEN** chaque tableau de valeurs du tour compte exactement ces cinq lignes

### Requirement: Tableau des valeurs en tête du canvas
Les tableaux de valeurs du dernier tour (`DropScreenCard`, `BasketCard`, puis `FundamentalsTableCard`) SHALL s'afficher au-dessus de toutes les autres cartes, opinions IA comprises, dans un groupe « Valeurs » en tête du canvas, quelle que soit la priorité que leur donne le moteur System One. Ils arrivent aussi les premiers dans le flux. Un tableau épinglé venu d'un tour précédent reste dans le groupe « Épinglées ».

#### Scenario: Comparaison de valeurs
- **WHEN** un tour renvoie une `ThesisSynthesisCard`, une `KpiStripCard` et une `FundamentalsTableCard`
- **THEN** le canvas affiche d'abord le groupe « Valeurs » avec la `FundamentalsTableCard`, puis « Synthèse IA », puis « Données vérifiées »

#### Scenario: Priorité basse donnée par le moteur
- **WHEN** le moteur System One donne à la `FundamentalsTableCard` une priorité plus basse qu'au graphique de cours
- **THEN** la `FundamentalsTableCard` est la première carte envoyée et la première affichée

#### Scenario: Screening et fondamentaux
- **WHEN** un tour renvoie une `DropScreenCard` et une `FundamentalsTableCard`
- **THEN** la `DropScreenCard` vient en premier dans le groupe « Valeurs »

#### Scenario: Panier et fondamentaux
- **WHEN** un tour renvoie une `BasketCard` et une `FundamentalsTableCard`
- **THEN** la `BasketCard` vient en premier dans le groupe « Valeurs »

### Requirement: Coordination des spécialistes
Chaque spécialiste activé SHALL recevoir la composition de l'équipe du tour (les autres spécialistes et leur rôle) et ne traiter que sa part de la demande : il ne dit jamais qu'il ne peut pas faire ce qu'un autre spécialiste du tour traite, et ne le contredit pas sur son terrain. Un spécialiste seul au tour traite toute la demande dans les limites de son rôle.

#### Scenario: Strategist et screening
- **WHEN** l'utilisateur demande « 5 valeurs qui ont baissé sans raison » et que le Market Strategist est activé avec le Financial Analyst
- **THEN** la synthèse du Market Strategist ne dit pas qu'il ne peut pas recommander de valeurs : elle commente le contexte de marché du panier

#### Scenario: Équipe transmise
- **WHEN** le Market Strategist et le Technical Analyst sont activés pour une demande
- **THEN** le message de chacun nomme l'autre spécialiste et son rôle

### Requirement: Panier retenu avant les autres spécialistes
Lors d'un screening des baisses, le Financial Analyst SHALL s'exécuter d'abord. Le système récupère alors 1 an de clôtures de chaque valeur du panier (cache de 24 h). Les autres spécialistes s'exécutent ensuite, en parallèle, avec le panier dans leurs faits, pour le commenter sans en proposer un autre ; le Technical Analyst reçoit aussi ses indicateurs. Si le Financial Analyst échoue, le panier est fait des premières candidates.

#### Scenario: Panier transmis au Strategist
- **WHEN** le Financial Analyst retient NVDA, SAP, ASML, LVMH et TTE sur 82 candidates, et que le Market Strategist est activé
- **THEN** le Market Strategist s'exécute après lui, et ses faits contiennent `basket` avec ces cinq valeurs

#### Scenario: Historique du panier
- **WHEN** le Financial Analyst retient 5 valeurs et que le Technical Analyst est activé
- **THEN** le flux annonce la récupération de 1 an de clôtures de ces 5 valeurs (sauf celles déjà en cache), et les faits du Technical Analyst contiennent leurs indicateurs techniques

#### Scenario: Hors screening
- **WHEN** l'utilisateur demande « Analyse SAP » et que deux spécialistes sont activés
- **THEN** ils s'exécutent en parallèle, sans attendre l'un l'autre

### Requirement: Capitalisation des valeurs recommandées
Un tableau de valeurs recommandées ou analysées (`DropScreenCard`, `BasketCard`, `FundamentalsTableCard`) SHALL montrer la capitalisation en euros de chaque valeur, en première colonne d'indicateurs, au format compact du Screener.

#### Scenario: Panier du screening
- **WHEN** le Financial Analyst retient 5 valeurs lors d'un screening
- **THEN** la `DropScreenCard` montre la capitalisation de chacune, juste après son secteur

#### Scenario: Panier construit
- **WHEN** l'utilisateur demande le panier ASML, SAP, LVMH
- **THEN** la `BasketCard` montre la capitalisation de chaque valeur, en première colonne d'indicateurs

### Requirement: Jeu d'évaluation du routage System One
Le projet SHALL fournir un jeu d'au moins 30 demandes types de structureurs, chacune avec l'intention attendue et, pour un panier, le mode attendu (valeurs citées, critères ou modification), dans un format que `laya-train` sait lire. Une commande `python -m app.cli eval-routing` SHALL interroger le moteur System One configuré sur ce jeu et afficher le taux d'intentions correctes et la liste des erreurs.

#### Scenario: Évaluation avec Laya démarré
- **WHEN** l'utilisateur lance `python -m app.cli eval-routing` avec `laya-serve` joignable
- **THEN** la commande affiche le nombre de demandes, le taux d'intentions correctes et, pour chaque erreur, la demande, l'intention attendue et l'intention obtenue

#### Scenario: Moteur injoignable
- **WHEN** l'utilisateur lance la commande sans moteur System One joignable
- **THEN** la commande affiche un message lisible qui indique de lancer `laya-serve` et se termine avec un code non nul

### Requirement: Graphique agrandi
Chaque carte graphique du canvas (`PriceChartCard`, `AgentVisualCard`) et chaque tableau de valeurs (`FundamentalsTableCard`, `DropScreenCard`, `BasketCard`) SHALL porter un bouton « Agrandir » qui ouvre la carte dans une modale, à la largeur de la fenêtre, avec son badge, son titre et sa provenance. Un tableau agrandi montre toutes ses colonnes, même si la carte est compacte. La modale se ferme par « × », par Échap ou par un clic sur le fond, et le focus revient au bouton « Agrandir ». Les autres cartes n'ont pas ce bouton.

#### Scenario: Agrandir un visuel
- **WHEN** l'utilisateur clique « Agrandir » sur le visuel « Croissance et valorisation »
- **THEN** une modale nommée « Croissance et valorisation » montre le graphique en grand et sa source

#### Scenario: Agrandir un tableau compact
- **WHEN** l'utilisateur clique « Agrandir » sur un tableau de fondamentaux compact qui montre 5 de ses 13 colonnes
- **THEN** la modale montre les 13 colonnes

#### Scenario: Fermeture
- **WHEN** la modale est ouverte et que l'utilisateur clique sur le fond
- **THEN** la modale se ferme et le focus revient au bouton « Agrandir »

### Requirement: Sélection des valeurs d'un tableau
Les tableaux de valeurs `DropScreenCard` et `FundamentalsTableCard` du canvas SHALL porter une case à cocher par ligne et une case « tout cocher » dans l'en-tête. Dix valeurs au plus peuvent être cochées. La sélection reste locale à la carte : elle n'est ni envoyée au serveur, ni sauvegardée, ni montrée dans la carte agrandie.

#### Scenario: Tout cocher
- **WHEN** l'utilisateur coche la case d'en-tête d'un screening de 5 valeurs
- **THEN** les 5 lignes sont cochées

#### Scenario: Limite de dix
- **WHEN** dix valeurs d'un tableau de douze sont cochées
- **THEN** les cases des deux autres lignes sont inactives

### Requirement: Structuration depuis un tableau de valeurs
Ces tableaux SHALL porter un menu « Structurer » qui propose Autocall Phoenix, Athena, Reverse convertible à barrière et Note à capital protégé. Un choix SHALL envoyer au Terminal une demande de structuration sur les valeurs cochées, dans l'ordre du tableau et par leur ticker : worst-of dès deux valeurs (panier équipondéré pour la note), sur la valeur seule sinon. La demande apparaît dans le fil comme une demande tapée.

#### Scenario: Phoenix sur trois valeurs d'un screening
- **WHEN** l'utilisateur coche NKE, EL et PYPL dans un screening des baisses et choisit « Autocall Phoenix »
- **THEN** le Terminal reçoit « Structure-moi un Autocall Phoenix worst-of sur NKE, EL et PYPL », et le tour produit la term sheet de ce produit

#### Scenario: Reverse convertible sur une valeur
- **WHEN** une seule valeur, TTE.PA, est cochée et l'utilisateur choisit « Reverse convertible à barrière »
- **THEN** le Terminal reçoit « Structure-moi une reverse convertible à barrière sur TTE.PA »

#### Scenario: Aucune valeur cochée
- **WHEN** l'utilisateur ouvre le menu sans avoir coché de valeur
- **THEN** le menu dit de cocher de 1 à 10 valeurs du tableau, et ses choix sont inactifs

#### Scenario: Tour en cours
- **WHEN** un tour du Terminal est en cours
- **THEN** les choix du menu sont inactifs

### Requirement: Terminal en pause
Le Terminal SHALL être inaccessible depuis l'interface : pas d'onglet, pas de route `/terminal`, aucun bouton ni lien qui y mène, et aucun appel de l'interface à `/api/terminal/*`. Le backend du Terminal SHALL rester servi et couvert par ses tests, sans être appelé.

#### Scenario: Navigation sans Terminal
- **WHEN** l'utilisateur parcourt tous les onglets et la page d'une valeur
- **THEN** aucun onglet, bouton ni lien ne mène au Terminal, et le navigateur n'envoie aucune requête à `/api/terminal/*`

#### Scenario: Backend en sommeil
- **WHEN** un client appelle `GET /api/terminal/status`
- **THEN** le serveur répond comme avant la pause
