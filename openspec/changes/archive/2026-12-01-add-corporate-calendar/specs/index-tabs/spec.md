# Spec Delta

## MODIFIED Requirements

### Requirement: Onglets de l'écran d'un indice
L'écran d'un indice SHALL proposer une navigation par onglets : « Dashboard », « Secteurs » et « Calendrier corporate », dans cet ordre. L'onglet affiché est signalé visuellement et annoncé comme la page courante aux lecteurs d'écran. Les onglets sont atteignables et activables au clavier.

#### Scenario: Ouverture de l'application
- **WHEN** l'utilisateur ouvre l'application à l'adresse `/`
- **THEN** les onglets Dashboard, Secteurs et Calendrier corporate sont affichés, Dashboard est l'onglet courant, et le tableau des valeurs est visible

#### Scenario: Changement d'onglet
- **WHEN** l'utilisateur clique sur l'onglet Secteurs
- **THEN** le tableau des secteurs remplace le tableau des valeurs, et Secteurs devient l'onglet courant

### Requirement: URL des onglets
Chaque onglet SHALL avoir sa propre URL : `/` pour le Dashboard, `/secteurs` pour Secteurs et `/calendrier` pour Calendrier corporate. Changer d'onglet ajoute une entrée à l'historique, sans recharger la page. Ouvrir ou recharger une de ces URL affiche l'onglet correspondant.

#### Scenario: Rechargement
- **WHEN** l'utilisateur recharge la page alors que l'onglet Secteurs est affiché
- **THEN** l'onglet Secteurs s'affiche de nouveau

#### Scenario: Bouton retour du navigateur
- **WHEN** l'utilisateur passe du Dashboard à Secteurs, puis utilise le bouton retour du navigateur
- **THEN** l'onglet Dashboard s'affiche

#### Scenario: Ouverture directe du calendrier
- **WHEN** l'utilisateur ouvre `/calendrier` dans un nouvel onglet du navigateur
- **THEN** l'onglet Calendrier corporate du S&P 100 s'affiche
