## ADDED Requirements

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
