# Spec Delta

## MODIFIED Requirements

### Requirement: Onglets de l'écran d'un indice
L'écran SHALL proposer une navigation par onglets : « Dashboard », « Screener », « Secteurs » et « Calendrier corporate », dans cet ordre. Dashboard, Secteurs et Calendrier corporate sont les onglets de l'indice choisi ; le Screener couvre tous les marchés (spec `stock-screener`). L'onglet affiché est signalé visuellement et annoncé comme la page courante aux lecteurs d'écran. Les onglets sont atteignables et activables au clavier.

#### Scenario: Ouverture de l'application
- **WHEN** l'utilisateur ouvre l'application à l'adresse `/`
- **THEN** les onglets Dashboard, Screener, Secteurs et Calendrier corporate sont affichés, Dashboard est l'onglet courant, et le tableau des valeurs est visible

#### Scenario: Changement d'onglet
- **WHEN** l'utilisateur clique sur l'onglet Secteurs
- **THEN** le tableau des secteurs remplace le tableau des valeurs, et Secteurs devient l'onglet courant

### Requirement: URL des onglets
Chaque onglet SHALL avoir sa propre URL : `/` pour le Dashboard, `/screener` pour le Screener, `/secteurs` pour Secteurs et `/calendrier` pour Calendrier corporate. Changer d'onglet ajoute une entrée à l'historique, sans recharger la page. Ouvrir ou recharger une de ces URL affiche l'onglet correspondant.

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

### Requirement: Ordre des zones
Les onglets d'un indice (Dashboard, Secteurs, Calendrier corporate) SHALL empiler, de haut en bas : la barre supérieure, la synthèse, la navigation par onglets, la barre de recherche et de filtres, puis le contenu de l'onglet. La synthèse, les onglets et la barre de filtres sont les mêmes dans ces trois onglets. L'onglet Screener empile la barre supérieure, la navigation par onglets, puis son propre contenu.

#### Scenario: Onglet Secteurs
- **WHEN** l'onglet Secteurs est affiché
- **THEN** la synthèse de l'indice est au-dessus des onglets, et la barre de filtres entre les onglets et le tableau des secteurs

#### Scenario: Onglet Screener
- **WHEN** l'onglet Screener est affiché
- **THEN** ni la synthèse de l'indice ni la barre de filtres simples ne sont affichées, et les onglets suivent directement la barre supérieure

### Requirement: Synthèse commune aux onglets
La synthèse SHALL porter sur toutes les valeurs de l'indice, quel que soit l'onglet d'indice affiché, et ne dépend pas des filtres.

#### Scenario: Passage d'un onglet à l'autre
- **WHEN** l'utilisateur passe du Dashboard à Secteurs
- **THEN** les tuiles de la synthèse ne changent pas
