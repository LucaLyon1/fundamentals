# index-filters Specification

## Purpose

Permet de retrouver une valeur par son nom ou son ticker, et de restreindre les valeurs d'un indice par secteur, consensus et potentiel, sur tout l'indice et pas seulement sur les lignes chargées.

## Requirements

### Requirement: Recherche par nom ou ticker
L'endpoint `GET /api/markets/{market}/indices/{index}/stocks` SHALL accepter un paramètre `q` facultatif. Il ne retient que les valeurs dont le nom ou le ticker contient `q`, sans tenir compte de la casse, des accents ni des espaces en début et fin. Un `q` vide équivaut à son absence. Un `q` de plus de 100 caractères donne une erreur 422.

#### Scenario: Recherche sur le nom
- **WHEN** un client appelle l'endpoint du S&P 100 avec `q=apple`
- **THEN** la réponse contient la fiche d'Apple Inc. (`AAPL`)

#### Scenario: Recherche sur le ticker, sans casse
- **WHEN** un client appelle l'endpoint du S&P 100 avec `q=msft`
- **THEN** la réponse contient la fiche de `MSFT`

#### Scenario: Recherche sans accents
- **WHEN** un client appelle l'endpoint de l'Euro Stoxx 50 avec `q=societe`
- **THEN** la réponse contient les valeurs dont le nom contient « Société »

#### Scenario: Recherche trop longue
- **WHEN** un client envoie un `q` de 101 caractères
- **THEN** l'API répond 422

### Requirement: Filtre par secteur
L'endpoint SHALL accepter un paramètre `sector`, répétable. Il ne retient que les valeurs dont le `sector` est égal à l'un des secteurs demandés. Une valeur sans secteur connu n'est retenue par aucun filtre de secteur. Un secteur absent de l'indice ne donne pas d'erreur.

#### Scenario: Deux secteurs
- **WHEN** un client appelle l'endpoint avec `sector=Technology&sector=Healthcare`
- **THEN** la réponse ne contient que des valeurs du secteur Technology ou du secteur Healthcare

#### Scenario: Secteur inconnu
- **WHEN** un client appelle l'endpoint avec un `sector` qu'aucune valeur de l'indice ne porte
- **THEN** l'API répond 200, avec aucune fiche et `matchCount` = 0

### Requirement: Filtre par consensus
L'endpoint SHALL accepter un paramètre `consensus`, répétable, dont chaque valeur est une étiquette de consensus (`strong_buy`, `buy`, `hold`, `sell`, `strong_sell`). Il ne retient que les valeurs dont le `recommendationLabel` est l'une des étiquettes demandées. Une autre valeur donne une erreur 422.

#### Scenario: Valeurs à l'achat
- **WHEN** un client appelle l'endpoint avec `consensus=strong_buy&consensus=buy`
- **THEN** la réponse ne contient que des valeurs dont le `recommendationLabel` vaut `strong_buy` ou `buy`

#### Scenario: Étiquette invalide
- **WHEN** un client appelle l'endpoint avec `consensus=achat`
- **THEN** l'API répond 422

### Requirement: Filtre par potentiel positif
L'endpoint SHALL accepter un paramètre booléen `positiveUpside`, `false` par défaut. S'il vaut `true`, il ne retient que les valeurs dont l'`upsidePct` est strictement positif. Une valeur dont l'`upsidePct` est inconnu n'est pas retenue.

#### Scenario: Objectif au-dessus du cours
- **WHEN** un client appelle l'endpoint avec `positiveUpside=true`
- **THEN** chaque fiche de la réponse a un `upsidePct` strictement positif

#### Scenario: Potentiel inconnu
- **WHEN** une valeur a un `upsidePct` à `null` et que `positiveUpside=true`
- **THEN** elle n'est pas dans la réponse

### Requirement: Combinaison des filtres
L'endpoint SHALL ne retenir que les valeurs qui satisfont tous les filtres fournis. Au sein d'un même paramètre répété, une valeur est retenue si elle correspond à l'une des valeurs demandées. Le filtrage porte sur toute la liste de l'indice, avant le tri et la pagination.

#### Scenario: Secteur et consensus
- **WHEN** un client appelle l'endpoint avec `sector=Technology&consensus=buy`
- **THEN** la réponse ne contient que des valeurs du secteur Technology dont le consensus est `buy`

#### Scenario: Filtre sur tout l'indice
- **WHEN** un client appelle l'endpoint du S&P 100 avec `sector=Energy&sort=marketCap&order=desc&limit=20`
- **THEN** la réponse contient les valeurs Energy de plus forte capitalisation de tout l'indice, même si aucune ne figurait parmi les 20 premières sans filtre

### Requirement: Nombre de valeurs retenues
La réponse SHALL contenir `matchCount`, le nombre de valeurs de l'indice retenues par les filtres, quels que soient `offset` et `limit`. Sans filtre, `matchCount` est égal à `total`.

#### Scenario: Sans filtre
- **WHEN** un client appelle l'endpoint du S&P 100 sans paramètre de filtre
- **THEN** `matchCount` = `total` = 101

#### Scenario: Avec filtre
- **WHEN** 12 valeurs du S&P 100 sont du secteur Technology et qu'un client appelle l'endpoint avec `sector=Technology&limit=5`
- **THEN** la réponse contient 5 fiches, `matchCount` = 12 et `total` = 101

### Requirement: Métadonnées de l'indice indépendantes des filtres
Les champs `total`, `okCount`, `lastCloseDate` et `summary` de la réponse SHALL toujours porter sur toutes les valeurs de l'indice, quels que soient les filtres.

#### Scenario: Synthèse avec un filtre
- **WHEN** un client appelle l'endpoint du S&P 100 avec `sector=Utilities`
- **THEN** `summary` est identique à celui de la même requête sans filtre

### Requirement: Secteurs de l'indice
La réponse SHALL contenir `sectors`, la liste des secteurs portés par les valeurs de l'indice, chacun avec son nombre de valeurs, triée par nom. La liste porte sur tout l'indice, quels que soient les filtres. Les valeurs sans secteur connu n'y figurent pas.

#### Scenario: Liste des secteurs
- **WHEN** un client appelle l'endpoint du S&P 100 avec un cache complet
- **THEN** `sectors` contient par exemple `{ "name": "Technology", "count": 12 }`, et la somme des `count` est égale au nombre de valeurs dont le secteur est connu

#### Scenario: Premier chargement
- **WHEN** aucune valeur de l'indice n'a encore de données
- **THEN** `sectors` est une liste vide

### Requirement: Barre de filtres
Le frontend SHALL afficher, entre la navigation par onglets (spec `index-tabs`) et le contenu de l'onglet, une barre sur une seule rangée qui contient dans cet ordre : un champ de recherche, les menus déroulants Secteur, Consensus et Potentiel, puis le décompte des valeurs retenues. La barre est la même dans tous les onglets, et ses filtres s'appliquent à l'onglet affiché.

#### Scenario: Indice affiché
- **WHEN** le S&P 100 est affiché
- **THEN** la barre de filtres apparaît sous les onglets et au-dessus du tableau, avec le champ de recherche et les trois menus Secteur, Consensus et Potentiel

#### Scenario: Filtre dans l'onglet Secteurs
- **WHEN** l'utilisateur coche le consensus Buy dans l'onglet Secteurs
- **THEN** les agrégats des secteurs ne portent plus que sur les valeurs à Buy

### Requirement: Champ de recherche
Le champ de recherche SHALL envoyer sa saisie à l'API comme paramètre `q`, 300 ms après la dernière frappe. Son libellé accessible et son texte d'exemple sont « Rechercher une société ou un ticker ». La touche Échap vide le champ.

#### Scenario: Saisie
- **WHEN** l'utilisateur tape « nvi » dans le champ
- **THEN** 300 ms après la dernière frappe, le tableau n'affiche que les valeurs dont le nom ou le ticker contient « nvi »

#### Scenario: Échap
- **WHEN** le champ contient « nvi » et que l'utilisateur appuie sur Échap
- **THEN** le champ est vidé et le tableau affiche de nouveau toutes les valeurs

### Requirement: Menus déroulants
Chaque menu SHALL être un bouton qui ouvre, au clic ou au clavier, un panneau de choix placé sous lui. Le panneau reste ouvert pendant que l'utilisateur coche ses choix. Il se ferme au second clic sur le bouton, à la touche Échap, qui rend le focus au bouton, ou à un clic en dehors. Un seul menu est ouvert à la fois. Le bouton indique aux lecteurs d'écran si son panneau est ouvert.

#### Scenario: Ouverture
- **WHEN** l'utilisateur clique sur le menu Secteur
- **THEN** le panneau des secteurs s'ouvre, et le bouton est annoncé comme développé

#### Scenario: Plusieurs choix sans refermer
- **WHEN** le panneau Consensus est ouvert et que l'utilisateur coche Strong Buy puis Buy
- **THEN** le panneau reste ouvert, et les deux cases sont cochées

#### Scenario: Échap
- **WHEN** le panneau Secteur est ouvert et que l'utilisateur appuie sur Échap
- **THEN** le panneau se ferme, et le focus revient sur le bouton Secteur

#### Scenario: Clic en dehors
- **WHEN** le panneau Secteur est ouvert et que l'utilisateur clique dans le tableau
- **THEN** le panneau se ferme

#### Scenario: Un seul menu ouvert
- **WHEN** le panneau Secteur est ouvert et que l'utilisateur clique sur le menu Consensus
- **THEN** le panneau Secteur se ferme, et le panneau Consensus s'ouvre

### Requirement: Résumé de la sélection sur le bouton
Le bouton d'un menu SHALL résumer sa sélection : son seul nom sans sélection, « Nom : choix » pour un seul choix, et « Nom · N » pour N choix. Un bouton dont le menu a une sélection se distingue visuellement d'un bouton sans sélection.

#### Scenario: Aucun choix
- **WHEN** aucun secteur n'est coché
- **THEN** le bouton affiche « Secteur »

#### Scenario: Un choix
- **WHEN** seul le secteur Energy est coché
- **THEN** le bouton affiche « Secteur : Energy »

#### Scenario: Plusieurs choix
- **WHEN** les consensus Strong Buy et Buy sont cochés
- **THEN** le bouton affiche « Consensus · 2 »

### Requirement: Menu Consensus
Le panneau Consensus SHALL proposer cinq cases à cocher, Strong Buy, Buy, Hold, Sell et Strong Sell, dans cet ordre. Chaque libellé est posé dans la pastille de la couleur de son cran. Les cases cochées forment le paramètre `consensus`.

#### Scenario: Deux consensus cochés
- **WHEN** l'utilisateur coche Strong Buy puis Buy
- **THEN** le tableau n'affiche que les valeurs dont le consensus est Strong Buy ou Buy

#### Scenario: Accessibilité
- **WHEN** un lecteur d'écran atteint le choix Buy coché
- **THEN** il l'annonce comme une case cochée

### Requirement: Menu Potentiel
Le panneau Potentiel SHALL proposer deux choix exclusifs, « Tous » et « Positif », « Tous » étant le choix par défaut. « Positif » envoie `positiveUpside=true` à l'API. Le bouton affiche « Potentiel » pour « Tous » et « Potentiel : positif » pour « Positif ».

#### Scenario: Activation
- **WHEN** l'utilisateur choisit « Positif » dans le menu Potentiel
- **THEN** le tableau n'affiche que des valeurs dont le Potentiel est strictement positif, et le bouton affiche « Potentiel : positif »

### Requirement: Menu Secteur
Le panneau Secteur SHALL proposer une case à cocher par secteur de `sectors`, dans l'ordre de la liste, avec son nombre de valeurs en micro. Les cases cochées forment le paramètre `sector`. Un secteur coché reste proposé, avec un décompte de 0, s'il ne figure pas dans `sectors`.

#### Scenario: Sélection d'un secteur
- **WHEN** l'utilisateur coche Energy dans le menu Secteur
- **THEN** le tableau n'affiche que les valeurs du secteur Energy

#### Scenario: Secteur absent du nouvel indice
- **WHEN** le secteur Utilities est coché et que l'utilisateur passe à un indice qui n'en compte aucune valeur
- **THEN** le menu Secteur propose toujours Utilities, coché, avec un décompte de 0

### Requirement: Décompte et effacement
La barre SHALL afficher « N valeurs sur total », où N est `matchCount` et total est `total`. Quand au moins un filtre est actif, recherche comprise, elle SHALL afficher un bouton « Effacer les filtres », qui les désactive tous et vide le champ de recherche.

#### Scenario: Filtre actif
- **WHEN** 12 valeurs sur 101 sont retenues
- **THEN** la barre affiche « 12 valeurs sur 101 » et le bouton « Effacer les filtres »

#### Scenario: Effacement
- **WHEN** l'utilisateur clique sur « Effacer les filtres »
- **THEN** aucun filtre n'est actif, le champ de recherche est vide, et le tableau affiche de nouveau toutes les valeurs

### Requirement: Aucun résultat
Quand `matchCount` vaut 0, le frontend SHALL afficher à la place des lignes du tableau le message « Aucune valeur ne correspond à ces filtres », avec un bouton « Effacer les filtres ».

#### Scenario: Recherche sans résultat
- **WHEN** l'utilisateur cherche « zzzz »
- **THEN** le message « Aucune valeur ne correspond à ces filtres » s'affiche, avec le bouton « Effacer les filtres »

### Requirement: Conservation des filtres
Les filtres et la recherche SHALL être conservés au changement de marché ou d'indice, et au retour au tableau depuis la page d'une valeur. Ils sont aussi conservés entre deux mises à jour du chargement progressif, dont les requêtes portent les filtres en cours.

#### Scenario: Changement d'indice
- **WHEN** le consensus Buy est coché et que l'utilisateur passe du S&P 100 au Nasdaq 100
- **THEN** Buy reste coché dans le menu Consensus, et le tableau n'affiche que les valeurs du Nasdaq 100 dont le consensus est Buy

#### Scenario: Retour depuis une valeur
- **WHEN** l'utilisateur a cherché « micro », ouvert la page de `MSFT`, puis cliqué sur le lien de retour
- **THEN** le champ contient « micro » et le tableau est filtré comme avant

#### Scenario: Chargement en cours
- **WHEN** le secteur Energy est sélectionné et que `refreshing` vaut `true`
- **THEN** chaque requête périodique porte `sector=Energy`
