# app-shell Specification

## Purpose

Donner à tous les écrans la même charpente : une barre latérale de navigation principale, qu'on ne confond avec aucune autre navigation, et un en-tête qui dit où l'on est et à quoi sert l'écran.

## Requirements

### Requirement: Barre latérale de navigation
L'application SHALL afficher, à gauche de tout écran et sur toute la hauteur de la fenêtre, une barre latérale de navigation principale, qui reste en place quand le contenu défile. Elle porte en tête le nom de l'application, puis les onglets (`index-tabs`) en trois groupes titrés : « Indice · <nom de l'indice choisi> » (Dashboard, Secteurs, Calendrier corporate), « Tous marchés » (Screener, Macro, News) et « Produits » (Structuration). Chaque entrée est un lien vers l'URL de son onglet.

#### Scenario: Ouverture de l'application
- **WHEN** l'utilisateur ouvre `/` avec le S&P 100 choisi
- **THEN** la barre latérale affiche le groupe « Indice · S&P 100 » avec Dashboard, Secteurs et Calendrier corporate, puis « Tous marchés » avec Screener, Macro et News, puis « Produits » avec Structuration, et Dashboard est l'entrée courante

#### Scenario: Changement d'indice
- **WHEN** l'utilisateur choisit l'Euro Stoxx 50 dans la barre supérieure
- **THEN** le titre du premier groupe devient « Indice · Euro Stoxx 50 »

#### Scenario: Défilement
- **WHEN** l'utilisateur fait défiler le tableau des valeurs jusqu'en bas
- **THEN** la barre latérale reste visible en entier

### Requirement: Entrée courante de la barre latérale
L'entrée de l'onglet affiché SHALL être signalée visuellement et annoncée comme page courante ; Structuration l'est sur tous ses sous-onglets. Sur la page d'une valeur, aucune entrée n'est courante.

#### Scenario: Entrée courante
- **WHEN** l'utilisateur est sur `/screener`
- **THEN** Screener est la seule entrée annoncée comme page courante

#### Scenario: Sous-onglet de Structuration
- **WHEN** l'utilisateur est sur `/structuration/monte-carlo`
- **THEN** Structuration est l'entrée courante de la barre latérale

#### Scenario: Page d'une valeur
- **WHEN** l'utilisateur ouvre la page d'AAPL depuis le Dashboard
- **THEN** aucune entrée de la barre latérale n'est annoncée comme page courante

### Requirement: Barre latérale repliée
Un bouton en pied de barre latérale SHALL la replier en un rail qui ne montre que l'icône de chaque entrée, et la déplier. Repliée, chaque entrée garde son nom comme nom accessible et l'affiche en infobulle au survol et au focus ; les titres de groupe sont remplacés par un filet. Le choix SHALL être gardé dans le navigateur. Sans choix enregistré, la barre est dépliée à partir de 1 100 px de large et repliée en dessous.

#### Scenario: Replier
- **WHEN** l'utilisateur clique sur « Replier la barre »
- **THEN** la barre ne montre plus que les icônes, le contenu gagne la largeur libérée, et le bouton devient « Déplier la barre »

#### Scenario: Choix gardé
- **WHEN** l'utilisateur a replié la barre puis recharge la page
- **THEN** la barre est toujours repliée

#### Scenario: Fenêtre étroite
- **WHEN** l'utilisateur ouvre l'application pour la première fois dans une fenêtre de 1 000 px de large
- **THEN** la barre latérale est repliée

#### Scenario: Entrée repliée au clavier
- **WHEN** la barre est repliée et l'entrée Screener reçoit le focus au clavier
- **THEN** l'infobulle « Screener » s'affiche, et l'entrée est annoncée « Screener »

### Requirement: En-tête d'écran
Chaque onglet SHALL ouvrir son contenu sur un en-tête d'écran : le nom de l'onglet en titre d'écran, puis la phrase qui dit à quoi il sert (« Phrase de chaque écran »). Les onglets d'un indice SHALL nommer l'indice dans le titre (« Dashboard · S&P 100 »).

#### Scenario: En-tête d'un onglet d'indice
- **WHEN** l'utilisateur ouvre Secteurs avec le FTSE 100 choisi
- **THEN** le contenu commence par le titre « Secteurs · FTSE 100 »

### Requirement: Phrase de chaque écran
Chaque onglet SHALL avoir sa phrase d'en-tête, fixe, qui dit en une ligne ce qu'on y fait, à la deuxième personne pour un écran d'action (Screener, Structuration).

#### Scenario: Phrase de Dashboard
- **WHEN** l'utilisateur ouvre `/`
- **THEN** l'en-tête d'écran affiche la phrase « Les valeurs de l'indice : leurs fondamentaux, l'avis des analystes et leur risque. »

#### Scenario: Phrase de Secteurs
- **WHEN** l'utilisateur ouvre `/secteurs`
- **THEN** l'en-tête d'écran affiche la phrase « L'indice secteur par secteur. »

#### Scenario: Phrase de Calendrier corporate
- **WHEN** l'utilisateur ouvre `/calendrier`
- **THEN** l'en-tête d'écran affiche la phrase « Les publications de résultats et les détachements de dividende à venir. »

#### Scenario: Phrase de Screener
- **WHEN** l'utilisateur ouvre `/screener`
- **THEN** l'en-tête d'écran affiche la phrase « Cherchez des sous-jacents parmi les valeurs des trois marchés. »

#### Scenario: Phrase de Macro
- **WHEN** l'utilisateur ouvre `/macro`
- **THEN** l'en-tête d'écran affiche la phrase « Valorisation, cycle et stress du marché. »

#### Scenario: Phrase de News
- **WHEN** l'utilisateur ouvre `/news`
- **THEN** l'en-tête d'écran affiche la phrase « L'actualité financière, classée par importance. »

#### Scenario: Phrase de Structuration
- **WHEN** l'utilisateur ouvre `/structuration`
- **THEN** l'en-tête d'écran affiche la phrase « Composez un produit, diagnostiquez-le, simulez-le, puis générez le rapport client. »
