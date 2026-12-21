## MODIFIED Requirements

### Requirement: Onglets de l'écran d'un indice
L'écran SHALL proposer sept onglets dans cet ordre : « Dashboard », « Secteurs », « Calendrier corporate », « Screener », « Macro », « News » et « Structuration ». Ce sont les entrées de la barre latérale (`app-shell`). Dashboard, Secteurs et Calendrier corporate dépendent de l'indice choisi ; Screener, Macro, News et Structuration sont globaux. L'onglet courant est signalé visuellement et au clavier.

#### Scenario: Ouverture de l'application
- **WHEN** l'utilisateur ouvre l'application à l'adresse `/`
- **THEN** la barre latérale affiche Dashboard, Secteurs, Calendrier corporate, Screener, Macro, News et Structuration, sans onglet Terminal, Dashboard est l'onglet courant, et le tableau des valeurs est visible

#### Scenario: Changement d'onglet
- **WHEN** l'utilisateur clique sur Secteurs dans la barre latérale
- **THEN** le tableau des secteurs remplace le tableau des valeurs, et Secteurs devient l'onglet courant

### Requirement: Ordre des zones
Tout écran SHALL avoir la barre latérale à gauche, et à sa droite une colonne de contenu qui empile la barre supérieure puis l'en-tête d'écran (`app-shell`). Les onglets d'un indice empilent ensuite la synthèse, la barre de recherche et de filtres, puis leur contenu ; synthèse et filtres sont les mêmes dans les trois. Screener, Macro, News et Structuration empilent ensuite leur propre contenu. Aucune rangée d'onglets horizontale ne s'affiche.

#### Scenario: Onglet Secteurs
- **WHEN** l'onglet Secteurs est affiché
- **THEN** l'en-tête d'écran est au-dessus de la synthèse de l'indice, et la barre de filtres entre la synthèse et le tableau des secteurs

#### Scenario: Onglet Screener
- **WHEN** l'onglet Screener est affiché
- **THEN** ni la synthèse de l'indice ni la barre de filtres simples ne sont affichées, et l'en-tête d'écran suit directement la barre supérieure

#### Scenario: Onglet Macro
- **WHEN** l'onglet Macro est affiché
- **THEN** ni la synthèse de l'indice ni la barre de filtres ne sont affichées, et l'en-tête d'écran suit directement la barre supérieure

#### Scenario: Onglet News
- **WHEN** l'onglet News est affiché
- **THEN** ni la synthèse de l'indice ni la barre de filtres simples ne sont affichées, et l'en-tête d'écran suit directement la barre supérieure

#### Scenario: Onglet Terminal
- **WHEN** l'utilisateur ouvre `/terminal`
- **THEN** le Dashboard s'affiche avec ses zones d'onglet d'indice : en-tête d'écran, synthèse, barre de filtres et tableau

#### Scenario: Onglet Structuration
- **WHEN** l'onglet Structuration est affiché
- **THEN** ni la synthèse de l'indice ni la barre de filtres ne sont affichées, et l'en-tête d'écran suit directement la barre supérieure, puis les sous-onglets
