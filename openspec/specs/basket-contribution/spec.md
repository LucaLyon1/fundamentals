# basket-contribution Specification

## Purpose

Dire au structureur quelle valeur du panier n'apporte presque rien au produit, chiffres à l'appui, pour qu'il la retire s'il le décide.

## Requirements

### Requirement: Apport de chaque valeur
Pour un produit de deux valeurs ou plus, le backend SHALL recalculer la mesure au pair et la perte en capital sans chacune des valeurs, sur les mêmes tirages que la simulation de référence du produit entier.

#### Scenario: Mêmes tirages
- **WHEN** l'apport d'un worst-of de trois valeurs est demandé deux fois
- **THEN** la mesure au pair du produit entier est celle du Résultat, et chaque retrait donne les mêmes chiffres aux deux appels

### Requirement: Valeur sans apport
Une valeur SHALL être sans apport quand son retrait coûte à l'investisseur moins de 2 % de la mesure au pair (au moins 0,25 point de coupon par an ou 1 point de participation) ou moins de 0,25 point de prix juste, et n'accroît pas la perte en capital de plus d'un point.

#### Scenario: Valeur redondante
- **WHEN** un Phoenix sur TotalEnergies, Shell, BP et ENI a un coupon au pair de 17,62 %, et 17,35 % sans Shell, avec une perte en capital de 26,4 %, et 24,7 % sans Shell
- **THEN** Shell est sans apport

#### Scenario: Retrait qui rapporte
- **WHEN** retirer une valeur relève le coupon au pair et baisse la perte en capital
- **THEN** cette valeur est sans apport

### Requirement: Note des valeurs sans apport
Sous la table des sous-jacents, le sous-onglet Produit SHALL dire, pour chaque valeur sans apport, la mesure au pair et la perte en capital sans elle face à celles du produit, avec un bouton « Retirer » suivi de son nom. Rien ne SHALL s'afficher quand chaque valeur compte, ni pendant un recalcul.

#### Scenario: Note affichée
- **WHEN** Shell est sans apport
- **THEN** la note dit « Shell plc n'apporte presque rien au produit : sans cette valeur, coupon au pair 17,35 % au lieu de 17,62 % (−0,27 pt), perte en capital 24,7 % au lieu de 26,4 % », puis « Retirer Shell plc »

#### Scenario: Retrait
- **WHEN** l'utilisateur clique sur « Retirer Shell plc »
- **THEN** Shell quitte les sous-jacents et le produit est recalculé

### Requirement: Endpoint de l'apport
`POST /api/products/contribution` SHALL recevoir le corps de `POST /api/products/price` et rendre la mesure du mécanisme, la mesure au pair et la perte en capital du produit, puis une ligne par valeur (mesure au pair et perte sans elle, sans apport ou non), ou la raison d'un produit incalculable ; 422 comme le calcul. Une valeur seule SHALL rendre une liste vide.

#### Scenario: Valeur seule
- **WHEN** le produit n'a qu'une valeur
- **THEN** la réponse donne le produit et aucune ligne
