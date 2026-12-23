# product-diagnosis Specification

## Purpose

Donne au structureur, dans l'ordre où il le lit, le diagnostic du produit composé : les agrégats du panier, les risques du worst-of, puis la durée de vie espérée et les probabilités du produit.

## Requirements

### Requirement: Sous-onglet Diagnostic
L'onglet Structuration SHALL proposer, après « Produit », le sous-onglet « Diagnostic » à l'URL `/structuration/diagnostic`. Il porte sur le produit en cours. Sans produit calculable, il renvoie au sous-onglet Produit avec la raison donnée par celui-ci.

#### Scenario: Produit sans sous-jacent
- **WHEN** l'utilisateur ouvre `/structuration/diagnostic` sans sous-jacent
- **THEN** le sous-onglet dit d'ajouter au moins un sous-jacent, avec un lien vers le sous-onglet Produit

### Requirement: Ordre du diagnostic
Le diagnostic SHALL présenter, sous le profil du produit, trois sections dans cet ordre : « Panier », « Risque worst-of » (panier worst-of de deux valeurs ou plus seulement), « Produit ».

#### Scenario: Panier équipondéré
- **WHEN** le produit porte sur un panier équipondéré de trois valeurs
- **THEN** le diagnostic montre les sections Panier et Produit, sans section Risque worst-of

### Requirement: Constat de chaque section
Sous son titre, chaque section du diagnostic SHALL donner son constat : une phrase tirée de ses chiffres, en fréquences sur 10 pour les probabilités. Panier : volatilité nommée par sa note, corrélation par sa valeur aux seuils du profil (« très corrélé » à 0,6 ou plus, « peu corrélé » sous 0,3). Risque worst-of : la fréquence à laquelle la moins performante finit sous la protection, face à celle d'une valeur prise seule. Produit : les fréquences de rappel anticipé et de perte en capital.

#### Scenario: Constat du worst-of
- **WHEN** la moins performante finit sous la protection dans 69,5 % des trajectoires, et une valeur prise seule dans 32,1 %
- **THEN** la section Risque worst-of dit « La moins performante finit sous la protection 7 fois sur 10 ; une valeur prise seule, 3 fois sur 10. »

#### Scenario: Constat du panier
- **WHEN** la volatilité est notée élevée et la corrélation risque élevé
- **THEN** la section Panier dit « Panier volatil et peu corrélé. »

### Requirement: Facteurs de risque du profil
Le diagnostic SHALL noter trois facteurs de risque, chacun calme (0), modéré (1) ou élevé (2), bornes modérées :
- volatilité 1 an moyenne : calme sous 25 %, élevée au-dessus de 35 % ;
- corrélation moyenne, dès deux valeurs : pour un worst-of, calme à 0,6 ou plus, élevée sous 0,3 ; pour un panier équipondéré, l'inverse, calme sous 0,3, élevée à 0,6 ou plus (forte, elle diversifie moins) ;
- probabilité de perte en capital : calme sous 10 %, élevée au-dessus de 25 %.

#### Scenario: Bornes des facteurs
- **WHEN** la volatilité moyenne vaut 25 %, la corrélation moyenne 0,3 et la probabilité de perte 25 %
- **THEN** les trois facteurs sont notés modérés

#### Scenario: Panier équipondéré corrélé
- **WHEN** le produit porte sur un panier équipondéré à la corrélation moyenne de 0,7
- **THEN** la corrélation est notée élevée, et sa barre est teintée en Favorable sous 0,3 et en Très défavorable à 0,6 et plus

### Requirement: Profil du produit
Le diagnostic SHALL commencer par le profil du produit, déduit de la somme des notes des facteurs : 0 ou 1, « Prudent » ; 2 ou 3, « Équilibré » ; 4 ou plus, « Agressif ». Une perte en capital élevée donne toujours « Agressif ».

#### Scenario: Facteurs nommés
- **WHEN** le profil d'un worst-of est affiché
- **THEN** il nomme chaque facteur avec sa valeur et sa note : « faible », « modérée » ou « élevée » pour la volatilité et la perte en capital, « risque faible », « risque modéré » ou « risque élevé » pour la corrélation

#### Scenario: Worst-of volatile et peu corrélé
- **WHEN** la volatilité moyenne vaut 39,8 %, la corrélation moyenne 0,04 et la probabilité de perte 56,4 %
- **THEN** le profil est « Agressif », et les trois facteurs sont notés élevés

#### Scenario: Produit prudent
- **WHEN** la volatilité moyenne vaut 20 %, la corrélation moyenne 0,7 et la probabilité de perte 6 %
- **THEN** le profil est « Prudent »

#### Scenario: Perte élevée seule
- **WHEN** la volatilité moyenne vaut 22 %, la corrélation moyenne 0,65 et la probabilité de perte 30 %
- **THEN** le profil est « Agressif »

### Requirement: Couleur des facteurs de risque
Partout où le diagnostic affiche la volatilité 1 an moyenne, la corrélation moyenne ou la probabilité de perte en capital, la valeur SHALL prendre la couleur de sa note : calme en Favorable, modérée en Neutre, élevée en Très défavorable (échelle de connotation de `DESIGN.md`). La volatilité 1 an de chaque sous-jacent prend la couleur des mêmes seuils. La couleur ne porte jamais seule le sens : le profil nomme la note de chaque facteur.

#### Scenario: Volatilité élevée colorée
- **WHEN** la volatilité 1 an moyenne vaut 39,8 %
- **THEN** elle s'affiche en Très défavorable, dans le profil comme dans la section Panier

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

### Requirement: Moyennes du panier
Les moyennes SHALL être équipondérées. Un dividende absent compte pour 0 %. Un potentiel inconnu est écarté de la moyenne, qui indique alors sur combien de valeurs elle porte. Une volatilité inconnue rend le produit incalculable (`product-builder`).

#### Scenario: Potentiel inconnu
- **WHEN** une valeur hors univers sur quatre n'a pas d'objectif de cours
- **THEN** le potentiel moyen porte sur trois valeurs et l'indique « sur 3 valeurs »

### Requirement: Lignes des sous-jacents du diagnostic
Sous les agrégats, chaque sous-jacent SHALL avoir une ligne : nom, ticker, secteur, volatilité 1 an, PEG avec le cran de couleur du tableau des valeurs, dividende retenu avec sa source, et potentiel. Un indice affiche « Indice » à la place du secteur, et « — » pour le PEG et le potentiel.

#### Scenario: Ligne d'une valeur
- **WHEN** le diagnostic d'un panier contenant AAPL est affiché
- **THEN** la ligne d'AAPL montre son secteur, sa volatilité 1 an, son PEG coloré, son dividende et son potentiel

#### Scenario: Ligne d'un indice
- **WHEN** le diagnostic d'un panier contenant ^FCHI avec un dividende saisi de 3 % est affiché
- **THEN** la ligne de ^FCHI montre « Indice », sa volatilité 1 an, « — » pour le PEG et le potentiel, et 3 % marqué « Saisi »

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
Après la durée de vie, la section Produit SHALL afficher la mesure de référence du mécanisme (coupon, participation ou prix juste), les probabilités de rappel anticipé, d'aller à l'échéance, de perte en capital et de franchissement de la protection, la perte moyenne en cas de perte, la part moyenne des coupons versés, et les quantiles P10, P50 et P90 du total remboursé. Un indicateur sans objet pour le mécanisme SHALL être omis : rappel et échéance sans barrière de rappel, part des coupons sans coupon, franchissement sans barrière de protection ni barrière du bonus. Le shark fin ajoute la probabilité que la barrière désactivante soit touchée.

#### Scenario: Probabilités complémentaires
- **WHEN** la probabilité de rappel anticipé vaut 72 %
- **THEN** la probabilité d'aller à l'échéance affichée vaut 28 %

#### Scenario: Indicateurs d'un shark fin
- **WHEN** le diagnostic d'un shark fin est affiché
- **THEN** la section Produit donne la participation de référence, la probabilité de perte en capital, la probabilité que la barrière désactivante soit touchée et les quantiles du total remboursé, sans rappel, coupons ni franchissement de la protection

#### Scenario: Barrière du bonus
- **WHEN** le diagnostic d'un bonus est affiché
- **THEN** la probabilité de franchissement donnée est celle que la barrière du bonus soit touchée

### Requirement: Échéancier des probabilités
La section Produit SHALL se terminer par l'échéancier : pour chaque observation, le mois, la barrière de rappel, la barrière de coupon (Phoenix), la probabilité de rappel à cette date et la probabilité de coupon ; à l'échéance, la probabilité d'y arriver. Il s'affiche en graphique à barres (rappel et coupon côte à côte, barre de l'échéance évidée), barrières et probabilités au survol, et le tableau reste ouvrable dessous. Un mécanisme observé à l'échéance seulement SHALL n'afficher que le tableau de son unique ligne, sans graphique.

#### Scenario: Somme des rappels
- **WHEN** l'échéancier d'un Phoenix trimestriel de 3 ans est affiché
- **THEN** les probabilités de rappel des 11 premières observations et celle d'arriver à l'échéance totalisent 100 %

#### Scenario: Survol d'une observation
- **WHEN** l'utilisateur survole la troisième observation du graphique d'un Phoenix
- **THEN** une infobulle donne « Observation 3 · mois 9 », les barrières de rappel et de coupon, et les deux probabilités

#### Scenario: Échéancier d'un discount
- **WHEN** le diagnostic d'un discount de 12 mois est affiché
- **THEN** l'échéancier est un tableau d'une ligne, l'échéance au mois 12 avec le cap, sans graphique

### Requirement: Simulation du diagnostic
Le diagnostic SHALL utiliser la simulation de référence du produit (5 000 trajectoires, graine 42), à la même mesure de référence que le sous-onglet Produit, et porter la mention de simulation indicative.

#### Scenario: Cohérence avec le sous-onglet Produit
- **WHEN** l'utilisateur passe du sous-onglet Produit au Diagnostic sans rien changer
- **THEN** le coupon de référence affiché est le même au centième près

#### Scenario: Prix juste identique
- **WHEN** le sous-onglet Produit affiche un prix juste de 92,00 % pour un discount, et que l'utilisateur ouvre le Diagnostic
- **THEN** le Diagnostic donne le même prix juste de 92,00 %

### Requirement: Endpoint du diagnostic
`POST /api/products/diagnosis` SHALL recevoir le même corps que `POST /api/products/price` et rendre le profil du produit avec ses facteurs notés, les agrégats du panier, les lignes des sous-jacents, les risques worst-of (ou `null`), les indicateurs du produit et l'échéancier des probabilités, avec leur `provenance`. Mêmes erreurs que le calcul du produit.

#### Scenario: Même produit, même diagnostic
- **WHEN** le même diagnostic est demandé deux fois sur le même cache
- **THEN** les deux réponses sont strictement identiques
