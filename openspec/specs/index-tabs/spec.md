# index-tabs Specification

## Purpose

Organise l'écran d'un indice en onglets, qui offrent plusieurs vues sur le même indice et les mêmes filtres, sous une synthèse commune.

## Requirements

### Requirement: Onglets de l'écran d'un indice
L'écran SHALL proposer sept onglets dans cet ordre : « Dashboard », « Secteurs », « Calendrier corporate », « Screener », « Macro », « News » et « Structuration ». Ce sont les entrées de la barre latérale (`app-shell`). Dashboard, Secteurs et Calendrier corporate dépendent de l'indice choisi ; Screener, Macro, News et Structuration sont globaux. L'onglet courant est signalé visuellement et au clavier.

#### Scenario: Ouverture de l'application
- **WHEN** l'utilisateur ouvre l'application à l'adresse `/`
- **THEN** la barre latérale affiche Dashboard, Secteurs, Calendrier corporate, Screener, Macro, News et Structuration, sans onglet Terminal, Dashboard est l'onglet courant, et le tableau des valeurs est visible

#### Scenario: Changement d'onglet
- **WHEN** l'utilisateur clique sur Secteurs dans la barre latérale
- **THEN** le tableau des secteurs remplace le tableau des valeurs, et Secteurs devient l'onglet courant

### Requirement: URL des onglets
Chaque onglet SHALL avoir sa propre URL : `/` pour le Dashboard, `/screener` pour le Screener, `/secteurs` pour Secteurs, `/calendrier` pour Calendrier corporate, `/macro` pour Macro, `/news` pour News et `/structuration` pour Structuration, dont les sous-onglets ont des URL sous `/structuration/`. Changer d'onglet ajoute une entrée à l'historique, sans recharger la page. Ouvrir ou recharger une de ces URL affiche l'onglet correspondant.

#### Scenario: Rechargement
- **WHEN** l'utilisateur recharge la page alors que l'onglet Secteurs est affiché
- **THEN** l'onglet Secteurs s'affiche de nouveau

#### Scenario: Bouton retour du navigateur
- **WHEN** l'utilisateur passe du Dashboard à Secteurs, puis utilise le bouton retour du navigateur
- **THEN** l'onglet Dashboard s'affiche

#### Scenario: Ouverture directe du calendrier
- **WHEN** l'utilisateur ouvre `/calendrier` dans un nouvel onglet du navigateur
- **THEN** l'onglet Calendrier corporate du S&P 100 s'affiche

#### Scenario: Ouverture directe du Screener
- **WHEN** l'utilisateur ouvre `/screener` dans un nouvel onglet du navigateur
- **THEN** l'onglet Screener s'affiche, sur tous les marchés

#### Scenario: Ouverture directe de Macro
- **WHEN** l'utilisateur ouvre `/macro` dans un nouvel onglet du navigateur
- **THEN** l'onglet Macro s'affiche

#### Scenario: Ouverture directe de News
- **WHEN** l'utilisateur ouvre `/news` dans un nouvel onglet du navigateur
- **THEN** l'onglet News s'affiche

#### Scenario: Ouverture directe du Terminal
- **WHEN** l'utilisateur ouvre `/terminal` dans un nouvel onglet du navigateur
- **THEN** le Dashboard s'affiche, comme pour tout chemin inconnu

#### Scenario: Ouverture directe de Structuration
- **WHEN** l'utilisateur ouvre `/structuration` dans un nouvel onglet du navigateur
- **THEN** l'onglet Structuration s'affiche, sur son sous-onglet Produit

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

### Requirement: Synthèse commune aux onglets
La synthèse SHALL porter sur toutes les valeurs de l'indice, quel que soit l'onglet d'indice affiché, et ne dépend pas des filtres.

#### Scenario: Passage d'un onglet à l'autre
- **WHEN** l'utilisateur passe du Dashboard à Secteurs
- **THEN** les tuiles de la synthèse ne changent pas

### Requirement: État conservé entre les onglets
Les filtres, le marché et l'indice SHALL être conservés au changement d'onglet. Le tri et le nombre de lignes chargées du Dashboard sont conservés quand on revient à cet onglet.

#### Scenario: Aller-retour entre onglets
- **WHEN** l'utilisateur a chargé 40 lignes triées par PER et filtré sur Consensus BUY, passe à Secteurs, puis revient au Dashboard
- **THEN** le Dashboard affiche 40 lignes, triées par PER, filtrées sur BUY

#### Scenario: Aller-retour par Macro
- **WHEN** l'utilisateur a choisi le FTSE 100 et filtré sur Consensus BUY, passe à Macro, puis revient au Dashboard
- **THEN** le Dashboard affiche le FTSE 100, filtré sur BUY

#### Scenario: Aller-retour par News
- **WHEN** l'utilisateur a choisi le FTSE 100 et filtré sur Consensus BUY, passe à News, puis revient au Dashboard
- **THEN** le Dashboard affiche le FTSE 100, filtré sur BUY

#### Scenario: Aller-retour par Terminal
- **WHEN** l'utilisateur a choisi le Nasdaq 100 et filtré sur Consensus BUY, puis cherche l'onglet Terminal dans la navigation
- **THEN** aucun onglet Terminal n'est proposé, et le Dashboard reste sur le Nasdaq 100, filtré sur BUY

#### Scenario: Aller-retour par Structuration
- **WHEN** l'utilisateur a choisi le Nasdaq 100 et filtré sur Consensus BUY, passe à Structuration, puis revient au Dashboard
- **THEN** le Dashboard affiche le Nasdaq 100, filtré sur BUY

### Requirement: Changement d'indice dans un onglet
Changer de marché ou d'indice dans la barre supérieure SHALL garder l'onglet affiché.

#### Scenario: Indice changé depuis Secteurs
- **WHEN** l'onglet Secteurs du S&P 100 est affiché et l'utilisateur choisit le Nasdaq 100
- **THEN** l'onglet Secteurs du Nasdaq 100 s'affiche
