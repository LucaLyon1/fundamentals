# product-builder Specification

## Purpose

Permet au structureur de composer un produit structuré dans un formulaire (sous-jacents, mécanisme, paramètres), d'en obtenir le coupon au pair et l'échéancier, et de le garder sous la main pour le diagnostiquer puis en tirer un rapport.

## Requirements

### Requirement: Onglet Structuration
L'onglet global « Structuration » SHALL porter, sous la navigation par onglets, une navigation par sous-onglets. Le sous-onglet « Produit » a l'URL `/structuration` ; un sous-onglet suivant a l'URL `/structuration/<sous-onglet>`. Changer de sous-onglet ajoute une entrée à l'historique, sans recharger la page.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur clique sur l'onglet Structuration
- **THEN** l'URL devient `/structuration`, le sous-onglet « Produit » est le sous-onglet courant, et le formulaire du produit est affiché

#### Scenario: Sous-onglet inconnu
- **WHEN** l'utilisateur ouvre `/structuration/inconnu`
- **THEN** le sous-onglet « Produit » s'affiche

### Requirement: Saisie des sous-jacents
Le sous-onglet Produit SHALL proposer un champ de recherche de valeur (`ticker-search`). Choisir un résultat ajoute la valeur à la fin de la liste des sous-jacents. La liste compte de 1 à 10 valeurs, sans doublon ; chaque valeur a un bouton qui la retire.

#### Scenario: Ajout d'une valeur
- **WHEN** l'utilisateur tape « asml » puis choisit « ASML Holding N.V. · ASML.AS · Amsterdam »
- **THEN** ASML.AS est ajoutée en dernière ligne des sous-jacents

#### Scenario: Doublon
- **WHEN** l'utilisateur choisit une valeur déjà présente dans la liste
- **THEN** la liste ne change pas et le champ indique que la valeur y est déjà

#### Scenario: Dix valeurs
- **WHEN** la liste compte dix valeurs
- **THEN** le champ de recherche est inactif et indique la limite de dix sous-jacents

### Requirement: Ligne d'un sous-jacent
Chaque sous-jacent SHALL afficher son nom, son ticker, sa place, sa devise, son secteur, sa dernière clôture (le niveau initial du produit), son PEG avec le cran de couleur du tableau des valeurs, sa volatilité 1 an, son rendement du dividende et son potentiel d'après les analystes. Une donnée inconnue s'affiche « — », un dividende absent 0 %.

#### Scenario: Valeur de l'univers
- **WHEN** l'utilisateur ajoute AAPL, présente dans le S&P 100
- **THEN** sa ligne affiche les données de sa ligne du Screener, sans nouvelle récupération de fiche, et la volatilité 1 an calculée sur les 252 dernières séances de l'historique complet qui sert au pricing

### Requirement: Sous-jacent hors univers
Une valeur absente des indices de l'application SHALL être acceptée : le backend récupère auprès de Yahoo sa fiche et son historique complet de clôtures, une valeur à la fois, et les garde en cache 24 h. Pendant la récupération, sa ligne est en chargement. Si la récupération échoue, la ligne le dit et le produit n'est pas calculé.

#### Scenario: Valeur cotée hors des indices
- **WHEN** l'utilisateur ajoute HO.PA, absente des cinq indices
- **THEN** sa ligne est en chargement, puis affiche les données de sa fiche Yahoo, et le produit est calculé

#### Scenario: Récupération en échec
- **WHEN** Yahoo ne répond pas pour la fiche d'une valeur hors univers absente du cache
- **THEN** sa ligne indique « Données indisponibles », un bouton permet de réessayer, et le résultat du produit dit qu'il manque les données de cette valeur

### Requirement: Mécanisme et mode de panier
Le formulaire SHALL proposer le mécanisme, Autocall Phoenix (par défaut) ou Athena, et le mode de panier, worst-of (par défaut) ou équipondéré. Avec un seul sous-jacent, le mode de panier n'est pas proposé et le produit porte sur la valeur seule.

#### Scenario: Un seul sous-jacent
- **WHEN** la liste ne compte que TTE.PA
- **THEN** le choix du mode de panier est masqué et le produit porte sur TTE.PA seule

#### Scenario: Passage en équipondéré
- **WHEN** l'utilisateur choisit « Équipondéré » sur un panier de trois valeurs
- **THEN** le produit est calculé sur la moyenne des performances des trois valeurs

### Requirement: Paramètres du formulaire
Le formulaire SHALL proposer les paramètres du mécanisme de `product-structurer`, préremplis de leurs valeurs par défaut : maturité, fréquence d'observation, barrière de rappel, dégressivité et sa fréquence, barrière de protection et son observation, coupon annuel (facultatif). Le Phoenix ajoute la barrière de coupon et l'effet mémoire.

#### Scenario: Formulaire d'un Phoenix
- **WHEN** l'utilisateur choisit Autocall Phoenix
- **THEN** le formulaire montre 36 mois, trimestrielle, rappel 100 %, dégressivité 0 par constat, coupon 70 % avec effet mémoire, protection 60 % européenne, et un coupon vide

#### Scenario: Passage à l'Athena
- **WHEN** l'utilisateur passe d'un Phoenix à une Athena
- **THEN** la barrière de coupon et l'effet mémoire disparaissent, la fréquence passe à annuelle, et les autres paramètres saisis sont gardés

### Requirement: Fréquence et versement du coupon
La fréquence d'observation SHALL être mensuelle, trimestrielle, semestrielle ou annuelle. Le formulaire SHALL dire comment le coupon est versé : pour le Phoenix, à chaque observation où il est dû ; pour l'Athena, in fine, cumulé, au rappel ou à l'échéance.

#### Scenario: Libellé du coupon de l'Athena
- **WHEN** le mécanisme est l'Athena
- **THEN** le champ du coupon indique « Versé in fine, cumulé, au rappel ou à l'échéance »

### Requirement: Saisie de la dégressivité
La dégressivité SHALL se saisir en points de pourcentage, de 0 à 10, avec sa fréquence : « Par constat » (par défaut) ou « Annuelle ». Elle ne concerne que la barrière de rappel.

#### Scenario: Dégressivité annuelle
- **WHEN** l'utilisateur saisit une dégressivité de 5 points, annuelle, sur un Phoenix trimestriel de 3 ans au rappel de 100 %
- **THEN** l'échéancier montre une barrière de rappel de 100 % aux mois 3 à 12, 95 % aux mois 15 à 24 et 90 % aux mois 27 à 33, puis l'échéance au mois 36

### Requirement: Bornes et cohérence des paramètres
Une valeur hors de ses bornes (`product-structurer`), une maturité qui n'est pas un multiple de la période d'observation, ou une barrière de coupon au-dessus de la barrière de rappel SHALL être signalée sous son champ, et le produit n'est pas recalculé tant qu'elle n'est pas corrigée.

#### Scenario: Maturité incompatible
- **WHEN** l'utilisateur saisit 20 mois avec des observations semestrielles
- **THEN** le champ de la maturité indique qu'elle doit être un multiple de 6 mois, et le dernier résultat reste affiché comme périmé

#### Scenario: Barrière de coupon trop haute
- **WHEN** l'utilisateur saisit une barrière de coupon de 105 % avec un rappel à 100 %
- **THEN** le champ de la barrière de coupon indique qu'elle ne peut dépasser la barrière de rappel

### Requirement: Calcul du produit
Le produit SHALL être recalculé après chaque modification valide, une fois la saisie arrêtée depuis 400 ms. Le résultat affiche le coupon annuel au pair et le coupon par période, la valeur du produit au coupon saisi s'il y en a un, le taux sans risque retenu et l'échéancier. Pendant le calcul, l'ancien résultat est atténué.

#### Scenario: Coupon au pair mensuel
- **WHEN** un Phoenix mensuel est calculé avec un coupon au pair de 8,40 % par an
- **THEN** le résultat affiche « 8,40 % par an », « soit 0,70 % par mois »

#### Scenario: Coupon saisi
- **WHEN** l'utilisateur saisit un coupon de 8 % par an
- **THEN** le résultat affiche le coupon au pair et la valeur du produit avec un coupon de 8 %, en % du nominal

### Requirement: Échéancier du produit
L'échéancier SHALL lister chaque observation : son numéro, son mois, sa barrière de rappel (sauf à l'échéance) et, pour le Phoenix, sa barrière de coupon. La dernière ligne est l'échéance et rappelle la barrière de protection et son observation.

#### Scenario: Échéancier d'une Athena annuelle de 3 ans
- **WHEN** une Athena annuelle de 36 mois au rappel de 100 % sans dégressivité est calculée
- **THEN** l'échéancier compte trois lignes : mois 12 et 24 avec un rappel à 100 %, puis l'échéance au mois 36 avec la protection de 60 % européenne

### Requirement: Produit impossible à calculer
Quand le produit ne peut être calculé, le résultat SHALL en donner la raison : aucun sous-jacent, données manquantes d'une valeur (nommée), paire de moins de 60 rendements communs (nommée), ou aucun coupon positif ne ramène le produit au pair.

#### Scenario: Corrélation inconnue
- **WHEN** deux sous-jacents ont moins de 60 rendements communs
- **THEN** le résultat nomme la paire et dit que leur corrélation ne peut être estimée

#### Scenario: Pas de coupon au pair
- **WHEN** aucun coupon positif ne ramène le produit au pair
- **THEN** le résultat le dit, sans afficher de coupon

### Requirement: Endpoint de calcul d'un produit
`POST /api/products/price` SHALL recevoir les tickers dans l'ordre et les paramètres du produit, et rendre les données des sous-jacents, les paramètres retenus, le coupon au pair, la valeur au coupon saisi, le taux et l'échéancier, avec leur `provenance`. Des paramètres invalides donnent une erreur 422 qui nomme les champs en cause.

#### Scenario: Même produit, même résultat
- **WHEN** le même produit est demandé deux fois sur le même cache
- **THEN** les deux réponses sont strictement identiques

#### Scenario: Paramètre hors bornes
- **WHEN** la requête demande une maturité de 120 mois
- **THEN** la réponse est une erreur 422 qui nomme la maturité et ses bornes, de 12 à 96 mois

### Requirement: Produit conservé
Le produit en cours (sous-jacents et paramètres) SHALL être conservé au changement d'onglet et au rechargement de la page, dans le navigateur. Un bouton « Nouveau produit » revient aux valeurs par défaut, sans sous-jacent.

#### Scenario: Rechargement
- **WHEN** l'utilisateur a composé un Phoenix sur ASML.AS, SAP.DE et MC.PA puis recharge la page
- **THEN** le sous-onglet Produit affiche les mêmes sous-jacents et paramètres, et le produit est recalculé

### Requirement: Avertissement du produit
Le résultat SHALL porter, en Texte 3, la mention de simulation indicative de `product-structurer` : chiffres simulés sur paramètres historiques, ni cotation d'émetteur ni conseil, hors marge de structuration, volatilité implicite, coûts de financement et ajustement quanto.

#### Scenario: Mention présente
- **WHEN** un coupon au pair est affiché
- **THEN** la mention de simulation indicative est visible sous le résultat
