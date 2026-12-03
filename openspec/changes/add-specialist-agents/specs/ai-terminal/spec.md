# Spec Delta

## MODIFIED Requirements

### Requirement: Configuration des clients IA hybrides
Le backend SHALL lire `ANTHROPIC_API_KEY` et `TYPESAFE_API_KEY` depuis l'environnement (`.env`) sans jamais les exposer au frontend. **Jev** (`JEV_MODEL`) ou Laya (voir « Moteur System One local Laya ») assure les décisions System One, et **Anthropic** utilise deux niveaux configurables : `TERMINAL_FAST_MODEL` (utilitaire) et `TERMINAL_REASONING_MODEL` (Market Strategist, Financial Analyst, Technical Analyst).

#### Scenario: Clés configurées dans .env
- **WHEN** `ANTHROPIC_API_KEY` et `TYPESAFE_API_KEY` sont présentes dans `.env`
- **THEN** `GET /api/terminal/status` retourne `anthropicConfigured: true` et `jevConfigured: true` sans exposer de secret

#### Scenario: Clé manquante au lancement d'une requête
- **WHEN** l'utilisateur soumet un prompt sans `ANTHROPIC_API_KEY` configurée
- **THEN** le flux renvoie un événement `error` explicite précisant la variable manquante

### Requirement: Routage et décision System One par Jev
À chaque tour sur `/terminal`, l'Orchestrator SHALL interroger Jev en un appel parallèle (`Choice`, `Noul`) sur le prompt, l'historique récent et les cartes du canvas pour décider l'intention principale, les spécialistes à activer (`market_strategist`, `financial_analyst`, `technical_analyst`) d'après leur profil, le besoin de fetch à la demande, le besoin de pairs, et le maintien de chaque carte non épinglée.

#### Scenario: Requête multi-agents
- **WHEN** l'utilisateur demande « Compare NVDA et AMD compte tenu des taux US actuels, et dis-moi où en sont leurs graphiques »
- **THEN** Jev active `market_strategist`, `financial_analyst` et `technical_analyst` en parallèle et classe l'intention

#### Scenario: Requête ciblée mono-agent
- **WHEN** l'utilisateur demande « Résume l'inflation US et la pente des taux »
- **THEN** Jev active uniquement `market_strategist`

#### Scenario: Idée de trade
- **WHEN** l'utilisateur présente une idée, par exemple « Je pense acheter Airbus avant les résultats, bonne idée ? »
- **THEN** l'intention n'est pas `thesis_critique`, qui n'existe plus, et les spécialistes utiles à la question sont activés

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

### Requirement: Catalogue GenUI typé (Option A)
Le backend SHALL valider chaque carte avant envoi via un schéma Pydantic strict (union discriminée par `type`) couvrant : `KpiStripCard`, `FundamentalsTableCard`, `PriceChartCard`, `ConsensusCard`, `FinancialStatementsCard`, `MacroContextCard`, `MarketBreadthCard`, `RiskProfileCard`, `TechnicalSnapshotCard`, `NewsImpactCard`, `DropScreenCard`, `ThesisSynthesisCard` et `MentorCritiqueCard`. Le frontend SHALL les rendre conformément à `DESIGN.md`.

#### Scenario: Validation stricte d'une carte
- **WHEN** le backend assemble un payload GenUI contenant une carte `FundamentalsTableCard`
- **THEN** le modèle Pydantic valide ses champs typés et le frontend TypeScript le rend via son composant dédié sans code ni HTML dynamique

## ADDED Requirements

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
Les tableaux de valeurs du dernier tour (`DropScreenCard`, puis `FundamentalsTableCard`) SHALL s'afficher au-dessus de toutes les autres cartes, opinions IA comprises, dans un groupe « Valeurs » en tête du canvas, quelle que soit la priorité que leur donne le moteur System One. Ils arrivent aussi les premiers dans le flux. Un tableau épinglé venu d'un tour précédent reste dans le groupe « Épinglées ».

#### Scenario: Comparaison de valeurs
- **WHEN** un tour renvoie une `ThesisSynthesisCard`, une `KpiStripCard` et une `FundamentalsTableCard`
- **THEN** le canvas affiche d'abord le groupe « Valeurs » avec la `FundamentalsTableCard`, puis « Synthèse IA », puis « Données vérifiées »

#### Scenario: Priorité basse donnée par le moteur
- **WHEN** le moteur System One donne à la `FundamentalsTableCard` une priorité plus basse qu'au graphique de cours
- **THEN** la `FundamentalsTableCard` est la première carte envoyée et la première affichée

#### Scenario: Screening et fondamentaux
- **WHEN** un tour renvoie une `DropScreenCard` et une `FundamentalsTableCard`
- **THEN** la `DropScreenCard` vient en premier dans le groupe « Valeurs »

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
Un tableau de valeurs recommandées ou analysées (`DropScreenCard`, `FundamentalsTableCard`) SHALL montrer la capitalisation en euros de chaque valeur, en première colonne d'indicateurs, au format compact du Screener.

#### Scenario: Panier du screening
- **WHEN** le Financial Analyst retient 5 valeurs lors d'un screening
- **THEN** la `DropScreenCard` montre la capitalisation de chacune, juste après son secteur
