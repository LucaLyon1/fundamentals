## Purpose

Donne au structureur, dans l'ordre où il le lit, le diagnostic du produit composé : les agrégats du panier, les risques du worst-of, puis la durée de vie espérée et les probabilités du produit.

## ADDED Requirements

### Requirement: Sous-onglet Diagnostic
L'onglet Structuration SHALL proposer, après « Produit », le sous-onglet « Diagnostic » à l'URL `/structuration/diagnostic`. Il porte sur le produit en cours. Sans produit calculable, il renvoie au sous-onglet Produit avec la raison donnée par celui-ci.

#### Scenario: Produit sans sous-jacent
- **WHEN** l'utilisateur ouvre `/structuration/diagnostic` sans sous-jacent
- **THEN** le sous-onglet dit d'ajouter au moins un sous-jacent, avec un lien vers le sous-onglet Produit

### Requirement: Ordre du diagnostic
Le diagnostic SHALL présenter trois sections, dans cet ordre : « Panier », « Risque worst-of » (panier worst-of de deux valeurs ou plus seulement), « Produit ».

#### Scenario: Panier équipondéré
- **WHEN** le produit porte sur un panier équipondéré de trois valeurs
- **THEN** le diagnostic montre les sections Panier et Produit, sans section Risque worst-of

### Requirement: Agrégats du panier
La section Panier SHALL afficher, dans cet ordre : la volatilité 1 an moyenne, la corrélation moyenne des paires, le rendement du dividende moyen, le potentiel moyen d'après les analystes, et le nombre de secteurs avec leur liste. La corrélation suit la méthode de `basket-analytics` et affiche sa fenêtre.

#### Scenario: Panier de trois valeurs
- **WHEN** le panier compte ASML.AS (Technology), SAP.DE (Technology) et MC.PA (Consumer Cyclical)
- **THEN** la section affiche « 2 secteurs : Technology, Consumer Cyclical », et la corrélation moyenne des trois paires avec « Rendements quotidiens · 1 an »

#### Scenario: Un seul sous-jacent
- **WHEN** le produit porte sur une seule valeur
- **THEN** la corrélation moyenne s'affiche « — » et le nombre de secteurs vaut 1

### Requirement: Moyennes du panier
Les moyennes SHALL être équipondérées. Un dividende absent compte pour 0 %. Un potentiel inconnu est écarté de la moyenne, qui indique alors sur combien de valeurs elle porte. Une volatilité inconnue rend le produit incalculable (`product-builder`).

#### Scenario: Potentiel inconnu
- **WHEN** une valeur hors univers sur quatre n'a pas d'objectif de cours
- **THEN** le potentiel moyen porte sur trois valeurs et l'indique « sur 3 valeurs »

### Requirement: Lignes des sous-jacents du diagnostic
Sous les agrégats, chaque sous-jacent SHALL avoir une ligne : nom, ticker, secteur, volatilité 1 an, PEG avec le cran de couleur du tableau des valeurs, rendement du dividende et potentiel.

#### Scenario: Ligne d'une valeur
- **WHEN** le diagnostic d'un panier contenant AAPL est affiché
- **THEN** la ligne d'AAPL montre son secteur, sa volatilité 1 an, son PEG coloré, son dividende et son potentiel

### Requirement: Risque de chaque valeur du worst-of
Pour un panier worst-of, la section Risque worst-of SHALL donner, pour chaque valeur, la probabilité simulée que sa performance à l'échéance soit sous la barrière de protection, et la probabilité qu'elle soit la moins performante du panier à la fin de vie du produit (rappel ou échéance). Ces dernières totalisent 100 %.

#### Scenario: Valeur la plus volatile
- **WHEN** un worst-of associe une valeur de volatilité 45 % à deux valeurs de volatilité 20 %
- **THEN** la valeur à 45 % a la plus forte probabilité d'être la moins performante, et les trois probabilités totalisent 100 %

### Requirement: Risque moyen face au risque du panier
La section Risque worst-of SHALL comparer le risque moyen des valeurs, moyenne de leurs probabilités de finir sous la protection à l'échéance, à la probabilité que la moins performante y finisse, et à la probabilité de perte en capital du produit.

#### Scenario: Effet du worst-of
- **WHEN** trois valeurs ont chacune 10 % de probabilité de finir sous la protection, avec une corrélation moyenne de 0,5
- **THEN** le risque moyen affiché vaut 10 %, et la probabilité que la moins performante finisse sous la protection est plus élevée

### Requirement: Durée de vie espérée
La section Produit SHALL commencer par la durée de vie espérée, moyenne simulée de la durée de vie du produit (rappel ou échéance), en années à une décimale et en mois, mise en avant comme chiffre clé.

#### Scenario: Phoenix souvent rappelé
- **WHEN** la durée de vie moyenne simulée d'un Phoenix de 36 mois vaut 1,42 an
- **THEN** la section affiche « 1,4 an » et « 17 mois » en chiffre clé

### Requirement: Indicateurs du produit
Après la durée de vie, la section Produit SHALL afficher le coupon de référence, les probabilités de rappel anticipé, d'aller à l'échéance, de perte en capital et de franchissement de la protection, la perte moyenne en cas de perte, la part moyenne des coupons versés, et les quantiles P10, P50 et P90 du total remboursé.

#### Scenario: Probabilités complémentaires
- **WHEN** la probabilité de rappel anticipé vaut 72 %
- **THEN** la probabilité d'aller à l'échéance affichée vaut 28 %

### Requirement: Échéancier des probabilités
La section Produit SHALL se terminer par l'échéancier : pour chaque observation, le mois, la barrière de rappel, la barrière de coupon (Phoenix), la probabilité de rappel à cette date et la probabilité de coupon ; à l'échéance, la probabilité d'y arriver.

#### Scenario: Somme des rappels
- **WHEN** l'échéancier d'un Phoenix trimestriel de 3 ans est affiché
- **THEN** les probabilités de rappel des 11 premières observations et celle d'arriver à l'échéance totalisent 100 %

### Requirement: Simulation du diagnostic
Le diagnostic SHALL utiliser la simulation de référence du produit (5 000 trajectoires, graine 42), au même coupon de référence que le sous-onglet Produit, et porter la mention de simulation indicative.

#### Scenario: Cohérence avec le sous-onglet Produit
- **WHEN** l'utilisateur passe du sous-onglet Produit au Diagnostic sans rien changer
- **THEN** le coupon de référence affiché est le même au centième près

### Requirement: Endpoint du diagnostic
`POST /api/products/diagnosis` SHALL recevoir le même corps que `POST /api/products/price` et rendre les agrégats du panier, les lignes des sous-jacents, les risques worst-of (ou `null`), les indicateurs du produit et l'échéancier des probabilités, avec leur `provenance`. Mêmes erreurs que le calcul du produit.

#### Scenario: Même produit, même diagnostic
- **WHEN** le même diagnostic est demandé deux fois sur le même cache
- **THEN** les deux réponses sont strictement identiques
