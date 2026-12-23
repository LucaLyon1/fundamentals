# theme-basket Specification

## Purpose

Proposer au structureur des valeurs de l'univers pour un thème écrit en texte libre, qu'il ajoute au panier une à une.

## Requirements

### Requirement: Valeurs d'un thème
Pour un thème en texte libre (1 à 200 caractères), le backend SHALL demander à l'IA au plus dix actions de l'univers, chacune avec son lien au thème, et SHALL écarter tout ticker hors univers ou en double, dans l'ordre rendu par l'IA.

#### Scenario: Thème pétrole
- **WHEN** l'utilisateur propose « pétrole »
- **THEN** la réponse donne des valeurs de l'univers comme TotalEnergies ou Shell, avec nom, secteur, capitalisation et lien avec le thème

#### Scenario: Ticker hors univers
- **WHEN** l'IA rend un ticker absent de l'univers, ou deux fois le même
- **THEN** ce ticker est écarté, ou gardé une seule fois

### Requirement: Zone Panier thématique
Le panneau Sous-jacents SHALL offrir, panier vide compris, un champ de thème et « Proposer », puis la reformulation du thème et une table des valeurs avec « Ajouter » ; une valeur déjà au panier SHALL l'indiquer, et « Ajouter » SHALL être désactivé panier plein.

#### Scenario: Ajout
- **WHEN** l'utilisateur clique sur « Ajouter » devant Shell
- **THEN** Shell rejoint les sous-jacents et sa ligne indique « Dans le panier »

### Requirement: Agent indisponible
Sans clé API ou si l'IA échoue, la zone SHALL dire « Agent IA indisponible » suivi de la raison ; le reste du panneau SHALL rester utilisable.

#### Scenario: Sans clé
- **WHEN** la clé API Anthropic est absente
- **THEN** la zone affiche « Agent IA indisponible : clé API Anthropic absente »

### Requirement: Endpoint du thème
`POST /api/products/theme` SHALL recevoir le texte du thème et rendre la disponibilité de l'agent (ou sa raison), le thème reformulé et les valeurs retenues ; un texte vide ou de plus de 200 caractères SHALL rendre 422.

#### Scenario: Texte trop long
- **WHEN** le texte fait 201 caractères
- **THEN** la réponse est 422
