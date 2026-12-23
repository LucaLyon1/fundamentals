## MODIFIED Requirements

### Requirement: Agrégats du panier
La section Panier SHALL afficher, dans cet ordre : la volatilité 1 an moyenne, la corrélation moyenne des paires, le rendement du dividende moyen, le potentiel moyen d'après les analystes, et le nombre de secteurs avec leur liste. La corrélation suit la méthode de `basket-analytics` et affiche sa fenêtre. Le dividende moyen porte sur les dividendes retenus (`product-builder`). Un indice ne compte pas dans le nombre de secteurs ; la section dit combien d'indices le panier contient.

#### Scenario: Panier de trois valeurs
- **WHEN** le panier compte ASML.AS (Technology), SAP.DE (Technology) et MC.PA (Consumer Cyclical)
- **THEN** la section affiche « 2 secteurs : Technology, Consumer Cyclical », et la corrélation moyenne des trois paires avec « Rendements quotidiens · 1 an »

#### Scenario: Un seul sous-jacent
- **WHEN** le produit porte sur une seule valeur
- **THEN** la corrélation moyenne s'affiche « — » et le nombre de secteurs vaut 1

#### Scenario: Panier avec un indice
- **WHEN** le panier compte ^STOXX50E et ASML.AS (Technology)
- **THEN** la section affiche « 1 secteur : Technology · 1 indice »

#### Scenario: Indice seul
- **WHEN** le produit porte sur ^GSPC seul
- **THEN** la section affiche « 1 indice » à la place du nombre de secteurs, et le potentiel moyen « — »

### Requirement: Lignes des sous-jacents du diagnostic
Sous les agrégats, chaque sous-jacent SHALL avoir une ligne : nom, ticker, secteur, volatilité 1 an, PEG avec le cran de couleur du tableau des valeurs, dividende retenu avec sa source, et potentiel. Un indice affiche « Indice » à la place du secteur, et « — » pour le PEG et le potentiel.

#### Scenario: Ligne d'une valeur
- **WHEN** le diagnostic d'un panier contenant AAPL est affiché
- **THEN** la ligne d'AAPL montre son secteur, sa volatilité 1 an, son PEG coloré, son dividende et son potentiel

#### Scenario: Ligne d'un indice
- **WHEN** le diagnostic d'un panier contenant ^FCHI avec un dividende saisi de 3 % est affiché
- **THEN** la ligne de ^FCHI montre « Indice », sa volatilité 1 an, « — » pour le PEG et le potentiel, et 3 % marqué « Saisi »
