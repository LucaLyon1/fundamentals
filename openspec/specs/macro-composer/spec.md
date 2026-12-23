# macro-composer Specification

## Purpose

Laisser le structureur composer sa propre vue de l'onglet Macro, à la main ou d'une phrase, à côté du tableau de bord prédéfini.

## Requirements

### Requirement: Deux affichages
L'onglet Macro SHALL offrir « Tableau de bord », affiché par défaut et inchangé, et « Ma vue » ; le choix SHALL être gardé dans le navigateur.

#### Scenario: Retour sur l'onglet
- **WHEN** l'utilisateur a choisi « Ma vue » puis revient sur l'onglet
- **THEN** sa vue s'affiche avec ses cartes

### Requirement: Composition à la main
Ma vue SHALL partir des cartes du tableau de bord ; l'utilisateur SHALL pouvoir ajouter toute carte du catalogue (chaque série servie par l'API, et la courbe des taux) non encore affichée, et retirer chaque carte. Une série d'économie SHALL s'afficher en carte : dernière publication, période, historique, écart à la précédente.

#### Scenario: Ajout et retrait
- **WHEN** l'utilisateur ajoute « CPI » puis retire « Q de Tobin »
- **THEN** la vue montre le CAPE, la courbe des taux, l'écart high yield et le CPI, et « CPI » n'est plus proposé à l'ajout

### Requirement: Composition d'une phrase
Une phrase SHALL être traduite par l'IA en cartes du catalogue, douze au plus, qui remplacent la vue, avec la demande reformulée ; un identifiant inconnu et ce qui n'a pas de carte SHALL être dits « non couverts ». Sans carte retenue, la vue SHALL rester inchangée.

#### Scenario: Vue inflation
- **WHEN** l'utilisateur compose « inflation et politique monétaire des deux côtés de l'Atlantique »
- **THEN** la vue montre des cartes comme le CPI, le HICP, les Fed funds et le taux de dépôt BCE

#### Scenario: Carte inconnue
- **WHEN** l'IA rend un identifiant hors catalogue, ou la demande porte sur le PMI chinois
- **THEN** l'identifiant ou « PMI chinois » apparaît en « Non couvert », sans carte

### Requirement: Agent indisponible
Sans clé API ou si l'IA échoue, Ma vue SHALL dire « Agent IA indisponible » suivi de la raison, sans changer la vue ; la composition à la main SHALL rester utilisable.

#### Scenario: Sans clé
- **WHEN** la clé API Anthropic est absente et l'utilisateur compose une phrase
- **THEN** « Agent IA indisponible : clé API Anthropic absente » s'affiche et les cartes restent

### Requirement: Endpoint de la vue
`POST /api/macro/view` SHALL recevoir la phrase (1 à 500 caractères ; sinon 422) et rendre la disponibilité de l'agent (ou sa raison), la demande reformulée, les identifiants retenus et les parties non couvertes.

#### Scenario: Texte vide
- **WHEN** le texte est vide
- **THEN** la réponse est 422
