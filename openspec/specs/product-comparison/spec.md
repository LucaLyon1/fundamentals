# product-comparison Specification

## Purpose

Permettre au structureur de garder des variantes du produit en cours et de les comparer côte à côte, paramètres et résultats simulés, pour choisir la structure à proposer.

## Requirements

### Requirement: Garder une variante
Le sous-onglet Produit SHALL proposer « Garder comme variante », qui fige les sous-jacents et les paramètres du produit en cours dans une variante nommée par la première lettre libre parmi B, C et D. Le bouton SHALL être inactif quand le produit est incalculable ou que trois variantes sont gardées, avec une infobulle qui dit pourquoi. Garder une variante SHALL le confirmer avec un lien vers la Comparaison.

#### Scenario: Première variante
- **WHEN** le produit est calculé et aucune variante n'est gardée
- **THEN** « Garder comme variante » crée la variante B et affiche « Variante B gardée · Comparer »

#### Scenario: Limite de trois
- **WHEN** les variantes B, C et D sont gardées
- **THEN** le bouton est inactif et son infobulle dit « Trois variantes au plus : retirez-en une dans la Comparaison »

### Requirement: Conservation des variantes
Les variantes SHALL être conservées dans le navigateur, au changement d'onglet et au rechargement, indépendamment du produit en cours : « Nouveau produit » ne les retire pas. Une variante enregistrée illisible SHALL être ignorée sans bloquer les autres.

#### Scenario: Rechargement
- **WHEN** deux variantes sont gardées et la page est rechargée
- **THEN** la Comparaison montre toujours les variantes B et C

### Requirement: Sous-onglet Comparaison
Le sous-onglet « Comparaison » (`/structuration/comparaison`) SHALL mettre en colonnes le produit en cours (A, « En cours ») puis les variantes dans leur ordre de lettre. Sans variante, il SHALL dire comment en garder une, sans tableau. Les paramètres SHALL être : sous-jacents, mécanisme, mode de panier, maturité, fréquence d'observation, barrière de rappel, dégressivité, barrière de coupon et effet mémoire (Phoenix), barrière de protection et son observation, coupon saisi.

#### Scenario: Valeur différente du produit en cours
- **WHEN** la variante B a une barrière de protection de 55 % et le produit en cours de 60 %
- **THEN** la cellule de B affiche « 55 % » marquée comme différente, la cellule de A (« 60 % ») est marquée aussi, et les paramètres identiques ne sont pas marqués

#### Scenario: Aucune variante
- **WHEN** aucune variante n'est gardée
- **THEN** le sous-onglet dit « Gardez une variante depuis le sous-onglet Produit pour la comparer au produit en cours »

### Requirement: Résultats comparés
Chaque colonne SHALL donner, sur la simulation de référence de son produit (`product-diagnosis`) : son mécanisme, sa mesure au pair, la valeur au coupon saisi s'il y en a un, la probabilité de rappel anticipé, la probabilité de perte en capital, la perte moyenne en cas de perte, la durée de vie espérée et la part des coupons versés, puis son échéancier en graphique. La ligne « Au pair » SHALL nommer la mesure de chaque colonne : « 9,21 % par an », « participation 62,00 % » ou « prix 96,40 % ». Un indicateur sans objet pour le mécanisme d'une colonne s'affiche « — ». Une colonne incalculable SHALL en donner la raison sans empêcher les autres.

#### Scenario: Coupons comparés
- **WHEN** le produit en cours a un coupon au pair de 9,21 % et la variante B de 8,40 %
- **THEN** la ligne « Au pair » affiche 9,21 % par an sous A et 8,40 % par an sous B

#### Scenario: Mécanismes différents
- **WHEN** le produit en cours est un Phoenix et la variante B un shark fin
- **THEN** la ligne « Au pair » affiche le coupon sous A et « participation » suivi de sa valeur sous B, et la probabilité de rappel anticipé de B s'affiche « — »

#### Scenario: Colonne incalculable
- **WHEN** les données d'un sous-jacent de la variante C manquent
- **THEN** la colonne C dit que la valeur est indisponible, et les colonnes A et B restent affichées

### Requirement: Profils comparés
Sous le tableau, la Comparaison SHALL reprendre le Profil du produit (`product-diagnosis`) de chaque produit, dans l'ordre des colonnes : une rangée par produit, titrée de sa lettre, avec les mêmes cartes que le Diagnostic (verdict, puis chaque facteur avec sa valeur, sa note et sa barre), pour que les facteurs s'alignent d'un produit à l'autre ; la corrélation d'un produit à une seule valeur SHALL garder sa carte, sans valeur, « non notée : valeur seule ». Un produit incalculable SHALL n'afficher aucune carte, sans empêcher les autres.

#### Scenario: Profils de deux produits
- **WHEN** le produit en cours est Équilibré et la variante B Prudente
- **THEN** la rangée A affiche « Équilibré » et la rangée B « Prudent » avec « 1 point sur 4 », chacun dans la couleur de son verdict

#### Scenario: Valeur seule
- **WHEN** la variante C n'a qu'un sous-jacent
- **THEN** sa rangée garde, entre la volatilité et la perte en capital, une carte « Corrélation moyenne » non notée

### Requirement: Reprendre ou retirer une variante
Chaque variante SHALL proposer « Reprendre », qui remplace le produit en cours par la variante (sous-jacents et paramètres) et ouvre le sous-onglet Produit, la variante restant gardée, et « Retirer », qui la supprime ; sa lettre redevient libre.

#### Scenario: Reprendre
- **WHEN** le structureur clique « Reprendre » sur la variante B
- **THEN** le sous-onglet Produit s'ouvre sur les sous-jacents et les paramètres de B

#### Scenario: Retirer
- **WHEN** le structureur retire la variante B alors que C est gardée
- **THEN** il reste la colonne C, et la prochaine variante gardée s'appelle B
