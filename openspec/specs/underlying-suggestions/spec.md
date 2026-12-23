# underlying-suggestions Specification

## Purpose

Aider le structureur à compléter le panier d'un produit : proposer des valeurs de l'univers classées selon leur corrélation avec le panier, leur volatilité et leurs fondamentaux, et montrer l'effet de chacune sur le coupon au pair.

## Requirements

### Requirement: Panneau des suggestions
Le sous-onglet Produit SHALL afficher les suggestions dans une zone « Suggestions pour ce panier » du panneau Sous-jacents, sous son tableau, et non dans un panneau à part. Ouverte, la zone montre neuf valeurs au plus, recalculées à chaque changement du panier, trois par trois : « Voir plus » en ajoute trois, une nouvelle liste repart de trois. Sans sous-jacent, elle SHALL dire d'en ajouter un ; à dix, que le panier est complet.

#### Scenario: Panier de deux valeurs
- **WHEN** le panier compte ASML et SAP et la zone des suggestions est ouverte
- **THEN** la zone, dans le panneau Sous-jacents, affiche trois valeurs de l'univers, ni ASML ni SAP, et « Voir plus »

#### Scenario: Pas un second panneau
- **WHEN** le sous-onglet Produit est affiché
- **THEN** « Sous-jacents » est le seul titre de section au-dessus des panneaux Mécanisme et Résultat, et les suggestions sont titrées en libellé de groupe à l'intérieur de son panneau

#### Scenario: Trois par trois
- **WHEN** cinq suggestions sont rendues et le structureur clique « Voir plus »
- **THEN** les cinq sont affichées et « Voir plus » disparaît ; un changement de tri en réaffiche trois

#### Scenario: Panier vide
- **WHEN** aucun sous-jacent n'est choisi et la zone des suggestions est ouverte
- **THEN** la zone dit « Ajoutez une valeur pour recevoir des suggestions »

### Requirement: Mesures d'une suggestion
Chaque suggestion SHALL donner son nom, son ticker, son secteur, sa devise, sa corrélation moyenne avec les sous-jacents du panier, sa volatilité historique annualisée sur la durée du produit, son PEG coloré et son potentiel.

#### Scenario: Corrélation moyenne
- **WHEN** une valeur a une corrélation de 0,20 avec ASML et de 0,40 avec SAP
- **THEN** sa corrélation moyenne avec le panier est de 0,30

### Requirement: Corrélation d'une suggestion
La corrélation affichée SHALL être calculée comme celle du Diagnostic (`basket-analytics`), sur l'historique complet. Les valeurs SHALL être présélectionnées sur les rendements quotidiens des 6 mois des fiches, puis reclassées sur la corrélation affichée. Une valeur sans corrélation connue avec au moins un sous-jacent SHALL être écartée.

#### Scenario: Même corrélation que le Diagnostic
- **WHEN** Netflix est suggérée pour un panier Walt Disney, corrélée à 0,59 sur 6 mois et à 0,37 sur 1 an
- **THEN** sa corrélation affichée est 0,37, celle du Diagnostic une fois Netflix ajoutée

### Requirement: Tri et filtre
Les suggestions SHALL être triées au choix par corrélation moyenne croissante (par défaut) ou décroissante (un worst-of moins risqué), PEG croissant ou potentiel décroissant, une donnée inconnue en dernier. La volatilité, connue des seules valeurs affichées, n'est pas un critère de tri. Le filtre « Fondamentaux solides », actif par défaut, SHALL ne garder que les valeurs au PEG connu, strictement positif et d'au plus 2, et au potentiel positif.

#### Scenario: Filtre actif
- **WHEN** une valeur peu corrélée a un PEG de 3,1
- **THEN** elle n'est pas proposée tant que « Fondamentaux solides » est actif, et l'est une fois le filtre désactivé

#### Scenario: Tri par potentiel
- **WHEN** le structureur choisit le tri « Potentiel le plus haut »
- **THEN** les suggestions sont celles de plus fort potentiel parmi les valeurs retenues, du plus fort au plus faible

#### Scenario: Fenêtre de la volatilité
- **WHEN** le produit a une maturité de 5 ans
- **THEN** la volatilité de chaque suggestion porte sur ses 5 dernières années de rendements quotidiens, et l'en-tête dit « Vol. 5 ans »

#### Scenario: Historique trop court
- **WHEN** une suggestion cotée depuis 3 ans est proposée pour un produit de 5 ans, ou son historique n'a pas pu être récupéré
- **THEN** sa volatilité affiche « — »

### Requirement: Filtre des grandes capitalisations
Le filtre « Grandes capitalisations », actif par défaut, SHALL ne garder que les valeurs de plus de 100 milliards de dollars de capitalisation (au taux de change de l'univers), une capitalisation inconnue étant écartée.

#### Scenario: Petite capitalisation
- **WHEN** une valeur peu corrélée pèse 88 milliards de dollars
- **THEN** elle n'est pas proposée tant que « Grandes capitalisations » est actif

### Requirement: Coupon si ajoutée
Chaque suggestion SHALL proposer le calcul de la mesure au pair du produit en cours (`product-mechanisms`) avec cette valeur en dernier sous-jacent : « Coupon si ajoutée », « Participation si ajoutée » ou « Prix si ajoutée ». Le résultat s'affiche avec son écart en points à la mesure au pair en cours. Il SHALL rester affiché tant que le produit en cours ne change pas. Un calcul impossible SHALL en donner la raison sur la ligne.

#### Scenario: Effet sur le coupon
- **WHEN** le coupon au pair en cours vaut 9,21 % et celui avec Thales en plus 11,02 %
- **THEN** la ligne de Thales affiche « 11,02 % (+1,81 pt) »

#### Scenario: Effet sur le prix d'un discount
- **WHEN** le produit en cours est un discount au prix juste de 92,00 % et que ce prix vaut 89,50 % avec Thales en plus
- **THEN** le bouton de la ligne de Thales s'appelle « Prix si ajoutée » et la ligne affiche « 89,50 % (−2,50 pt) »

### Requirement: Ajouter une suggestion
Chaque ligne de suggestion SHALL commencer par son bouton « Ajouter ». « Ajouter » SHALL ajouter la valeur à la fin des sous-jacents, comme le champ de recherche ; la valeur quitte alors les suggestions, qui sont recalculées. La nouvelle ligne du tableau des sous-jacents SHALL être mise en évidence pendant deux secondes, sans animation si l'utilisateur a réduit les animations.

#### Scenario: Ajout
- **WHEN** le structureur ajoute Thales depuis les suggestions
- **THEN** Thales apparaît en dernière ligne des sous-jacents, mise en évidence deux secondes, et n'est plus suggérée

#### Scenario: Bouton en tête de ligne
- **WHEN** la zone des suggestions affiche Thales
- **THEN** la première cellule de la ligne de Thales est le bouton « Ajouter », avant le nom de la société

### Requirement: Endpoint des suggestions
`POST /api/products/suggestions` SHALL recevoir les tickers du panier, la maturité du produit, le tri et les deux filtres, et rendre neuf suggestions au plus avec leurs mesures. Corrélations, tri et filtre SHALL être calculés sur le cache, sans appel réseau ; seul l'historique long des neuf valeurs rendues SHALL être récupéré s'il manque (24 h de cache), pour leur volatilité. Une requête sans ticker, à plus de neuf tickers ou au tri inconnu SHALL donner une erreur 422.

#### Scenario: Requête refusée
- **WHEN** la requête porte dix tickers
- **THEN** la réponse est une erreur 422 sur le champ des tickers

### Requirement: Suggestions repliées
La zone des suggestions SHALL être repliée par défaut, réduite à la ligne « Suggestions pour ce panier · Afficher ». « Afficher » l'ouvre et devient « Masquer ». Repliée, la zone SHALL ne demander aucune suggestion au serveur. Le choix ouvert ou replié SHALL être gardé dans le navigateur.

#### Scenario: Première ouverture du sous-onglet
- **WHEN** le structureur ouvre le sous-onglet Produit pour la première fois, avec ASML et SAP en sous-jacents
- **THEN** la ligne « Suggestions pour ce panier · Afficher » est visible sous le tableau des sous-jacents, sans tableau de suggestions, et aucune suggestion n'est demandée

#### Scenario: Ouverture
- **WHEN** le structureur clique « Afficher »
- **THEN** les suggestions sont demandées puis affichées, et le bouton devient « Masquer »

#### Scenario: Choix gardé
- **WHEN** le structureur a ouvert les suggestions puis recharge la page
- **THEN** la zone des suggestions est ouverte

### Requirement: Suggestions d'indices
Quand tous les sous-jacents du panier sont des indices, les suggestions SHALL être des indices, pris dans une liste fixe de grands indices hors ceux du panier, avec leur corrélation moyenne au panier et leur volatilité calculées comme celles d'une action. Un panier qui compte au moins une action SHALL recevoir des actions de l'univers.

#### Scenario: Panier d'indices
- **WHEN** le panier compte ^STOXX50E et ^GSPC
- **THEN** les suggestions sont des indices de la liste, sans ^STOXX50E ni ^GSPC, classées par corrélation

#### Scenario: Panier mêlé
- **WHEN** le panier compte ^STOXX50E et ASML.AS
- **THEN** les suggestions sont des actions de l'univers, comme pour un panier d'actions

### Requirement: Affichage des suggestions d'indices
Pour des suggestions d'indices, seuls les tris par corrélation SHALL être proposés, et les filtres « Fondamentaux solides » et « Grandes capitalisations » et les colonnes Secteur, PEG et Potentiel SHALL être omis. Une suggestion SHALL porter son type, et un indice ajouté depuis les suggestions SHALL entrer au panier comme indice.

#### Scenario: Contrôles d'un panier d'indices
- **WHEN** les suggestions d'un panier d'indices s'affichent
- **THEN** le tri ne propose que « Corrélation la plus faible » et « Corrélation la plus élevée », sans filtre de fondamentaux ni de capitalisation, ni colonne PEG

#### Scenario: Indice ajouté
- **WHEN** l'utilisateur ajoute ^N225 depuis les suggestions
- **THEN** la ligne de ^N225 porte la marque « Indice »
