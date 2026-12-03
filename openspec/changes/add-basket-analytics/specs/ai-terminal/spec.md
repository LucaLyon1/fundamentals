# Spec Delta

## MODIFIED Requirements

### Requirement: Routage et décision System One par Jev
À chaque tour sur `/terminal`, l'Orchestrator SHALL interroger Jev en un appel parallèle (`Choice`, `Noul`) sur le prompt, l'historique récent, les cartes du canvas et le profil structureur pour décider l'intention (dont `basket`, distincte de `comparison`), les spécialistes à activer (`market_strategist`, `financial_analyst`, `technical_analyst`), le besoin de fetch à la demande, le besoin de pairs, et le maintien de chaque carte non épinglée.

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

### Requirement: Fetch Yahoo à la demande
Lorsqu'une donnée critique manque ou est périmée (> 24 h) — états financiers pluriannuels (`income`, `balance`, `cashflow`), historique `2y`/`5y`, historique complet `max` d'une valeur d'un panier, ou fiche `unavailable` — le backend SHALL lancer un fetch Yahoo borné avec `with_retry` et verrou par clé, persister le résultat dans `on_demand_cache`, et émettre `data_fetching` (ou `stale`/`null` si échec).

#### Scenario: Fetch à la demande déclenché
- **WHEN** l'utilisateur demande l'évolution de la marge et du bilan sur 4 ans d'une société absente de `on_demand_cache`
- **THEN** le serveur émet `data_fetching`, récupère les états financiers auprès de Yahoo, les persiste en SQLite, et alimente la carte avec `asOf`

#### Scenario: Historique complet d'un panier
- **WHEN** l'utilisateur demande un panier de trois valeurs dont une seule a son historique complet de moins de 24 h en cache
- **THEN** le serveur émet `data_fetching` pour les deux autres historiques complets, les persiste, et ne refait pas l'appel pour la troisième

### Requirement: Catalogue GenUI typé (Option A)
Le backend SHALL valider chaque carte avant envoi via un schéma Pydantic strict (union discriminée par `type`) couvrant : `KpiStripCard`, `FundamentalsTableCard`, `PriceChartCard`, `ConsensusCard`, `FinancialStatementsCard`, `MacroContextCard`, `MarketBreadthCard`, `RiskProfileCard`, `TechnicalSnapshotCard`, `NewsImpactCard`, `DropScreenCard`, `BasketCard`, `CorrelationMatrixCard`, `ThesisSynthesisCard` et `MentorCritiqueCard`. Le frontend SHALL les rendre conformément à `DESIGN.md`.

#### Scenario: Validation stricte d'une carte
- **WHEN** le backend assemble un payload GenUI contenant une carte `FundamentalsTableCard`
- **THEN** le modèle Pydantic valide ses champs typés et le frontend TypeScript le rend via son composant dédié sans code ni HTML dynamique

#### Scenario: Matrice de corrélation invalide
- **WHEN** le backend assemble une `CorrelationMatrixCard` dont la matrice n'a pas autant de lignes que de valeurs
- **THEN** la validation échoue et la carte n'est pas envoyée

### Requirement: Sélection optimale des cartes par Jev
Après exécution des outils et synthèse des agents, **Jev** SHALL évaluer en parallèle, avec le profil de l'utilisateur, les types de cartes candidats (`Noul`), leur ordre de priorité (`Score`) et leur densité (`Choice` : `compact`, `standard`, `expanded`) afin d'afficher uniquement les cartes optimales pour la requête. Pour l'intention `basket`, la `BasketCard` est toujours retenue.

#### Scenario: Sélection optimale de densité
- **WHEN** l'utilisateur demande une simple vérification de valorisation sur un titre
- **THEN** Jev privilégie un jeu resserré de cartes (`KpiStripCard`, `ConsensusCard`, `ThesisSynthesisCard`) plutôt que tout le catalogue

#### Scenario: Panier toujours affiché
- **WHEN** l'intention est `basket` et que Jev juge la `BasketCard` non pertinente
- **THEN** la `BasketCard` est tout de même affichée

## ADDED Requirements

### Requirement: Jeu d'évaluation du routage System One
Le projet SHALL fournir un jeu d'au moins 30 demandes types de structureurs, chacune avec l'intention attendue et, pour un panier, le mode attendu (valeurs citées, critères ou modification), dans un format que `laya-train` sait lire. Une commande `python -m app.cli eval-routing` SHALL interroger le moteur System One configuré sur ce jeu et afficher le taux d'intentions correctes et la liste des erreurs.

#### Scenario: Évaluation avec Laya démarré
- **WHEN** l'utilisateur lance `python -m app.cli eval-routing` avec `laya-serve` joignable
- **THEN** la commande affiche le nombre de demandes, le taux d'intentions correctes et, pour chaque erreur, la demande, l'intention attendue et l'intention obtenue

#### Scenario: Moteur injoignable
- **WHEN** l'utilisateur lance la commande sans moteur System One joignable
- **THEN** la commande affiche un message lisible qui indique de lancer `laya-serve` et se termine avec un code non nul
