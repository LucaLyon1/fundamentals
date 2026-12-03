# Spec Delta

## MODIFIED Requirements

### Requirement: Catalogue GenUI typé (Option A)
Le backend SHALL valider chaque carte avant envoi via un schéma Pydantic strict (union discriminée par `type`) couvrant : `KpiStripCard`, `FundamentalsTableCard`, `PriceChartCard`, `ConsensusCard`, `FinancialStatementsCard`, `MacroContextCard`, `MarketBreadthCard`, `RiskProfileCard`, `TechnicalSnapshotCard`, `NewsImpactCard`, `DropScreenCard`, `ThesisSynthesisCard`, `MentorCritiqueCard` et `AgentVisualCard` (spec `agent-visuals`). Le frontend SHALL les rendre conformément à `DESIGN.md`.

#### Scenario: Validation stricte d'une carte
- **WHEN** le backend assemble un payload GenUI contenant une carte `FundamentalsTableCard`
- **THEN** le modèle Pydantic valide ses champs typés et le frontend TypeScript le rend via son composant dédié sans code ni HTML dynamique

#### Scenario: Visuel d'un spécialiste
- **WHEN** le backend assemble une `AgentVisualCard` de type `scatter`
- **THEN** sa spécification et ses données résolues sont validées, et le frontend la rend avec son composant de nuage de points, sans code ni HTML venus du modèle

### Requirement: Streaming SSE et retour visuel progressif
`POST /api/terminal/stream` SHALL renvoyer un flux `text/event-stream` émettant `routing`, `data_fetching`, `agent_started`, `agent_completed`, `ui_selecting`, `card_pruned`, `visual_building`, `visual_failed`, `card_ready`, `message_delta`, `done` et `error`. Le frontend SHALL afficher la télémétrie des agents actifs et des squelettes Graphite avant l'arrivée des cartes.

#### Scenario: Retour progressif avant la fin de l'analyse
- **WHEN** l'utilisateur soumet une requête impliquant `economist` et `analyst`
- **THEN** la barre de télémétrie affiche immédiatement l'étape de routage Jev, puis l'avancement des agents et des squelettes Graphite avant les événements `card_ready`

#### Scenario: Visuel en construction
- **WHEN** un spécialiste crée un modèle de visuel à la volée
- **THEN** le flux émet `visual_building` avec un identifiant de construction et le spécialiste, puis `card_ready` avec la carte du même identifiant, ou `visual_failed` si la construction échoue
