## ADDED Requirements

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

## MODIFIED Requirements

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

### Requirement: Ajouter une suggestion
Chaque ligne de suggestion SHALL commencer par son bouton « Ajouter ». « Ajouter » SHALL ajouter la valeur à la fin des sous-jacents, comme le champ de recherche ; la valeur quitte alors les suggestions, qui sont recalculées. La nouvelle ligne du tableau des sous-jacents SHALL être mise en évidence pendant deux secondes, sans animation si l'utilisateur a réduit les animations.

#### Scenario: Ajout
- **WHEN** le structureur ajoute Thales depuis les suggestions
- **THEN** Thales apparaît en dernière ligne des sous-jacents, mise en évidence deux secondes, et n'est plus suggérée

#### Scenario: Bouton en tête de ligne
- **WHEN** la zone des suggestions affiche Thales
- **THEN** la première cellule de la ligne de Thales est le bouton « Ajouter », avant le nom de la société
