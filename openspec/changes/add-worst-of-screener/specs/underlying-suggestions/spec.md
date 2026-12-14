## Purpose

Aider le structureur à compléter le panier d'un produit : proposer des valeurs de l'univers classées selon leur corrélation avec le panier, leur volatilité et leurs fondamentaux, et montrer l'effet de chacune sur le coupon au pair.

## ADDED Requirements

### Requirement: Panneau des suggestions
Le sous-onglet Produit SHALL afficher, sous la liste des sous-jacents, un panneau « Suggestions » de dix valeurs au plus, recalculé à chaque changement du panier. Sans sous-jacent, il SHALL dire d'en ajouter un ; à dix sous-jacents, il SHALL dire que le panier est complet, sans suggestion.

#### Scenario: Panier de deux valeurs
- **WHEN** le panier compte ASML et SAP
- **THEN** le panneau propose dix valeurs de l'univers, ni ASML ni SAP

#### Scenario: Panier vide
- **WHEN** aucun sous-jacent n'est choisi
- **THEN** le panneau dit « Ajoutez une valeur pour recevoir des suggestions »

### Requirement: Mesures d'une suggestion
Chaque suggestion SHALL donner son nom, son ticker, son secteur, sa devise, sa corrélation moyenne avec les sous-jacents du panier, sa volatilité historique annualisée sur la durée du produit, son PEG coloré et son potentiel. La corrélation de chaque paire SHALL porter sur les rendements quotidiens communs des 6 derniers mois, 60 au moins ; une valeur sans corrélation connue avec au moins un sous-jacent SHALL être écartée.

#### Scenario: Corrélation moyenne
- **WHEN** une valeur a une corrélation de 0,20 avec ASML et de 0,40 avec SAP
- **THEN** sa corrélation moyenne avec le panier est de 0,30

### Requirement: Tri et filtre
Les suggestions SHALL être triées au choix par corrélation moyenne croissante (par défaut), volatilité décroissante, PEG croissant ou potentiel décroissant, une donnée inconnue en dernier. Le filtre « Fondamentaux solides », actif par défaut, SHALL ne garder que les valeurs au PEG connu, strictement positif et d'au plus 2, et au potentiel positif.

#### Scenario: Filtre actif
- **WHEN** une valeur peu corrélée a un PEG de 3,1
- **THEN** elle n'est pas proposée tant que « Fondamentaux solides » est actif, et l'est une fois le filtre désactivé

#### Scenario: Tri par volatilité
- **WHEN** le structureur choisit le tri « Volatilité la plus forte »
- **THEN** les dix suggestions sont celles de plus forte volatilité sur la durée du produit parmi les valeurs retenues, de la plus forte à la plus faible

#### Scenario: Fenêtre de la volatilité
- **WHEN** le produit a une maturité de 5 ans
- **THEN** la volatilité de chaque suggestion porte sur ses 5 dernières années de rendements quotidiens, et l'en-tête dit « Vol. 5 ans »

### Requirement: Coupon si ajoutée
Chaque suggestion SHALL proposer « Coupon si ajoutée », qui calcule le coupon au pair du produit en cours avec cette valeur en dernier sous-jacent, et l'affiche avec son écart en points au coupon au pair en cours. Le résultat SHALL rester affiché tant que le produit en cours ne change pas. Un calcul impossible SHALL en donner la raison sur la ligne.

#### Scenario: Effet sur le coupon
- **WHEN** le coupon au pair en cours vaut 9,21 % et celui avec Thales en plus 11,02 %
- **THEN** la ligne de Thales affiche « 11,02 % (+1,81 pt) »

### Requirement: Ajouter une suggestion
« Ajouter » SHALL ajouter la valeur à la fin des sous-jacents, comme le champ de recherche ; la valeur quitte alors les suggestions, qui sont recalculées.

#### Scenario: Ajout
- **WHEN** le structureur ajoute Thales depuis les suggestions
- **THEN** Thales apparaît en dernière ligne des sous-jacents et n'est plus suggérée

### Requirement: Endpoint des suggestions
`POST /api/products/suggestions` SHALL recevoir les tickers du panier, le tri et le filtre, et rendre dix suggestions au plus avec leurs mesures, calculées sur les historiques en cache, sans appel réseau. Une requête sans ticker, à plus de neuf tickers ou au tri inconnu SHALL donner une erreur 422.

#### Scenario: Requête refusée
- **WHEN** la requête porte dix tickers
- **THEN** la réponse est une erreur 422 sur le champ des tickers
