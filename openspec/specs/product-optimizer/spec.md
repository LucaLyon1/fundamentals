# product-optimizer Specification

## Purpose

Permet au structureur d'écrire en une phrase ce qu'il cherche pour son produit, puis de recevoir la meilleure combinaison de paramètres trouvée par une recherche sur le pricer, à appliquer au produit s'il le décide.

## Requirements

### Requirement: Sous-onglet Optimisation
L'onglet Structuration SHALL proposer, après « Produit », le sous-onglet « Optimisation » à l'URL `/structuration/optimisation`. Il affiche un champ « Objectif » de plusieurs lignes et un bouton « Optimiser ». Le bouton SHALL être inactif sur un champ vide, pendant le calcul (« Optimisation… ») et pour un produit incalculable, avec une infobulle qui dit pourquoi.

#### Scenario: Ouverture du sous-onglet
- **WHEN** l'utilisateur ouvre le sous-onglet Optimisation pour la première fois
- **THEN** le champ Objectif est vide, avec un exemple en texte indicatif, et aucun calcul n'est lancé

### Requirement: Traduction de l'objectif
L'IA SHALL traduire la phrase en un objectif (maximiser ou minimiser un indicateur parmi la mesure au pair du mécanisme, la probabilité de perte, la probabilité de rappel anticipé et la durée de vie espérée), un à trois paramètres libres choisis parmi ceux de la matrice de sensibilité du mécanisme, avec leurs bornes, et des contraintes « au moins » ou « au plus » sur ces indicateurs. Elle SHALL rendre aussi une phrase de compréhension et les parties non couvertes.

#### Scenario: Coupon sous contraintes
- **WHEN** l'objectif d'un Phoenix est « maximiser le coupon avec une protection d'au moins 60 % et moins de 10 % de perte »
- **THEN** l'objectif est de maximiser le coupon au pair, la barrière de protection est libre de 60 à 100 %, et la contrainte est une probabilité de perte d'au plus 10 %

### Requirement: Objectif vérifié
Le code SHALL vérifier la traduction : paramètre libre permis pour le mécanisme, bornes ramenées aux bornes du formulaire, indicateur connu, rappel anticipé seulement pour un mécanisme qui a une barrière de rappel. Un élément invalide SHALL être écarté et nommé parmi les parties non couvertes. Sans objectif ou sans paramètre libre valide, l'optimisation SHALL être refusée avec la raison.

#### Scenario: Paramètre sans objet
- **WHEN** l'objectif d'un reverse convertible demande de faire varier la barrière de coupon
- **THEN** la barrière de coupon figure dans « Non couvert », et si aucun autre paramètre n'est libre, l'optimisation est refusée avec cette raison

### Requirement: Recherche sur grille
La recherche SHALL parcourir toutes les combinaisons des paramètres libres, de borne en borne, aux pas de la matrice de sensibilité, avec 9 valeurs au plus par paramètre (pas multiplié au-delà). Chaque combinaison SHALL être évaluée sur la simulation de référence du produit, au taux de sa maturité. Une combinaison impossible (coupon au-dessus du rappel, cap sous le bonus) est écartée.

#### Scenario: Même chiffre que le Diagnostic
- **WHEN** la combinaison retenue est celle du produit actuel
- **THEN** ses indicateurs sont exactement ceux du Diagnostic

#### Scenario: Pas élargi
- **WHEN** la barrière de protection est libre de 10 à 100 %
- **THEN** la recherche essaie 9 valeurs au plus, de 10 % à 100 %

### Requirement: Proposition et alternatives
Le résultat SHALL montrer la meilleure combinaison qui respecte toutes les contraintes : chaque paramètre changé avec sa valeur actuelle et la nouvelle, puis les quatre indicateurs face à ceux du produit actuel. Il SHALL lister jusqu'à quatre alternatives suivantes selon l'objectif, et dire combien de combinaisons ont été essayées et retenues. À égalité, la combinaison la plus proche du produit actuel l'emporte.

#### Scenario: Proposition
- **WHEN** la recherche trouve une protection de 65 % pour un coupon au pair de 9,1 % et 8,7 % de perte
- **THEN** le résultat affiche « Barrière de protection : 60 % → 65 % », le coupon au pair et la probabilité de perte proposés à côté de ceux du produit, puis les alternatives

### Requirement: Contraintes impossibles
Si aucune combinaison ne respecte toutes les contraintes, le résultat SHALL le dire et montrer la combinaison la plus proche, celle dont le dépassement total des contraintes est le plus faible, marquée « contraintes non respectées » avec l'écart de chaque contrainte.

#### Scenario: Perte inatteignable
- **WHEN** l'objectif demande moins de 1 % de perte et qu'aucune combinaison n'y arrive
- **THEN** le résultat dit qu'aucune combinaison ne respecte les contraintes, et montre la plus proche avec sa probabilité de perte

### Requirement: Application au produit
« Appliquer au produit » SHALL recopier les paramètres proposés (ou ceux d'une alternative choisie) dans le formulaire du sous-onglet Produit, puis confirmer avec un lien vers le sous-onglet Produit. Rien n'est appliqué sans ce clic. Un résultat dont le produit a changé depuis SHALL être marqué « Produit modifié depuis l'optimisation », avec le bouton « Relancer ».

#### Scenario: Application
- **WHEN** l'utilisateur clique sur « Appliquer au produit » pour une protection de 65 %
- **THEN** la barrière de protection du formulaire vaut 65 %, le résultat confirme l'application, et le Résultat du sous-onglet Produit est recalculé

### Requirement: Optimiseur indisponible
Sans clé API Anthropic, ou si l'IA échoue, le sous-onglet SHALL afficher « Agent IA indisponible » et la raison, sans calcul.

#### Scenario: Clé absente
- **WHEN** le backend n'a pas de clé Anthropic et l'utilisateur lance une optimisation
- **THEN** le sous-onglet affiche « Agent IA indisponible : clé API Anthropic absente »

### Requirement: Endpoint de l'optimiseur
`POST /api/products/optimize` SHALL recevoir le corps de `POST /api/products/price` et l'objectif (1 à 500 caractères), et rendre la traduction vérifiée, la proposition, les alternatives, les indicateurs du produit actuel et les décomptes, ou le motif d'un refus. Un objectif vide ou trop long SHALL donner une erreur 422. L'IA SHALL recevoir l'objectif, le mécanisme et les paramètres du produit avec leurs bornes, jamais de chiffre de résultat à inventer.

#### Scenario: Objectif vide
- **WHEN** la requête envoie un objectif vide
- **THEN** la réponse est une erreur 422
