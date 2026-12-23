# product-builder Specification

## Purpose

Permet au structureur de composer un produit structuré dans un formulaire (sous-jacents, mécanisme, paramètres), d'en obtenir le coupon au pair et l'échéancier, et de le garder sous la main pour le diagnostiquer puis en tirer un rapport.

## Requirements

### Requirement: Onglet Structuration
L'onglet global « Structuration » SHALL porter, sous son en-tête d'écran (`app-shell`), une navigation par sous-onglets. C'est la seule navigation horizontale de l'écran. Le sous-onglet « Produit » a l'URL `/structuration` ; un sous-onglet suivant a l'URL `/structuration/<sous-onglet>`. Changer de sous-onglet ajoute une entrée à l'historique, sans recharger la page.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur clique sur Structuration dans la barre latérale
- **THEN** l'URL devient `/structuration`, le sous-onglet « Produit » est le sous-onglet courant, et le formulaire du produit est affiché

#### Scenario: Une seule navigation horizontale
- **WHEN** le sous-onglet Diagnostic est affiché
- **THEN** l'écran montre la barre latérale et, sous l'en-tête « Structuration », une seule rangée de navigation : Produit, Diagnostic, Monte Carlo, Backtest, Comparaison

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
Chaque sous-jacent SHALL afficher son nom, son ticker, sa place, sa devise, son secteur, sa dernière clôture (le niveau initial du produit), son PEG avec le cran de couleur du tableau des valeurs, sa volatilité 1 an, son dividende retenu avec sa source, et son potentiel d'après les analystes. Une donnée inconnue s'affiche « — ». Un indice affiche « Indice » à la place du secteur, et « — » pour le PEG et le potentiel.

#### Scenario: Valeur de l'univers
- **WHEN** l'utilisateur ajoute AAPL, présente dans le S&P 100
- **THEN** sa ligne affiche les données de sa ligne du Screener, sans nouvelle récupération de fiche, et la volatilité 1 an calculée sur les 252 dernières séances de l'historique complet qui sert au pricing

#### Scenario: Ligne d'un indice
- **WHEN** l'utilisateur ajoute ^GSPC
- **THEN** sa ligne affiche « S&P 500 », « Indice » à la place du secteur, sa devise USD, sa dernière clôture, sa volatilité 1 an, et « — » pour le PEG et le potentiel

### Requirement: Sous-jacent hors univers
Une valeur absente des indices de l'application SHALL être acceptée : le backend récupère auprès de Yahoo sa fiche et son historique complet de clôtures, une valeur à la fois, et les garde en cache 24 h. Pendant la récupération, sa ligne est en chargement. Si la récupération échoue, la ligne le dit et le produit n'est pas calculé.

#### Scenario: Valeur cotée hors des indices
- **WHEN** l'utilisateur ajoute HO.PA, absente des cinq indices
- **THEN** sa ligne est en chargement, puis affiche les données de sa fiche Yahoo, et le produit est calculé

#### Scenario: Récupération en échec
- **WHEN** Yahoo ne répond pas pour la fiche d'une valeur hors univers absente du cache
- **THEN** sa ligne indique « Données indisponibles », un bouton permet de réessayer, et le résultat du produit dit qu'il manque les données de cette valeur

### Requirement: Mécanisme et mode de panier
Le formulaire SHALL proposer la famille du mécanisme, Rendement (par défaut), Protection ou Participation, puis le produit de cette famille (`product-mechanisms`), Autocall Phoenix par défaut. Changer de famille choisit le premier produit de la famille. Le formulaire SHALL aussi proposer le mode de panier, worst-of (par défaut) ou équipondéré. Avec un seul sous-jacent, le mode de panier n'est pas proposé et le produit porte sur la valeur seule.

#### Scenario: Un seul sous-jacent
- **WHEN** la liste ne compte que TTE.PA
- **THEN** le choix du mode de panier est masqué et le produit porte sur TTE.PA seule

#### Scenario: Passage en équipondéré
- **WHEN** l'utilisateur choisit « Équipondéré » sur un panier de trois valeurs
- **THEN** le produit est calculé sur la moyenne des performances des trois valeurs

#### Scenario: Changement de famille
- **WHEN** l'utilisateur passe de la famille Rendement à la famille Protection
- **THEN** le produit devient Capital protégé, avec ses paramètres par défaut

### Requirement: Paramètres du formulaire
Le formulaire SHALL proposer les paramètres du mécanisme choisi, préremplis de leurs valeurs par défaut (`product-mechanisms`) :
- Phoenix et Athena : maturité, fréquence d'observation, barrière de rappel, dégressivité et sa fréquence, barrière de protection et son observation, coupon annuel (facultatif). Le Phoenix ajoute la barrière de coupon et l'effet mémoire ;
- reverse convertible : maturité, fréquence du coupon, barrière de protection et son observation, coupon annuel (facultatif) ;
- capital protégé : maturité, plancher ;
- shark fin : maturité, plancher, barrière désactivante et son observation, rebate ;
- discount : maturité, cap ;
- bonus : maturité, barrière et son observation, bonus, cap.

Un paramètre déjà saisi et commun aux deux mécanismes SHALL être gardé quand on change de mécanisme. Un paramètre resté à la valeur par défaut du mécanisme quitté SHALL prendre celle du nouveau mécanisme.

#### Scenario: Formulaire d'un Phoenix
- **WHEN** l'utilisateur choisit Autocall Phoenix
- **THEN** le formulaire montre 36 mois, trimestrielle, rappel 100 %, dégressivité 0 par constat, coupon 70 % avec effet mémoire, protection 60 % européenne, et un coupon vide

#### Scenario: Passage à l'Athena
- **WHEN** l'utilisateur passe d'un Phoenix à une Athena
- **THEN** la barrière de coupon et l'effet mémoire disparaissent, la fréquence passe à annuelle, et les autres paramètres saisis sont gardés

#### Scenario: Défaut non saisi
- **WHEN** l'utilisateur passe d'un capital protégé à un shark fin sans avoir changé la maturité de 60 mois
- **THEN** la maturité passe à 24 mois, celle du shark fin

#### Scenario: Formulaire d'un discount
- **WHEN** l'utilisateur choisit Discount
- **THEN** le formulaire montre seulement la maturité de 12 mois et le cap de 100 %, sans fréquence d'observation ni coupon

### Requirement: Fréquence et versement du coupon
La fréquence d'observation SHALL être mensuelle, trimestrielle, semestrielle ou annuelle, pour les mécanismes qui en ont une (Phoenix, Athena, reverse convertible). Le formulaire SHALL dire comment le coupon est versé : pour le Phoenix, à chaque observation où il est dû ; pour l'Athena, in fine, cumulé, au rappel ou à l'échéance ; pour la reverse convertible, à chaque observation, quoi qu'il arrive.

#### Scenario: Libellé du coupon de l'Athena
- **WHEN** le mécanisme est l'Athena
- **THEN** le champ du coupon indique « Versé in fine, cumulé, au rappel ou à l'échéance »

#### Scenario: Libellé du coupon de la reverse convertible
- **WHEN** le mécanisme est la reverse convertible à barrière
- **THEN** le champ du coupon indique « Versé à chaque observation, quoi qu'il arrive »

### Requirement: Saisie de la dégressivité
La dégressivité SHALL se saisir en points de pourcentage, de 0 à 10, avec sa fréquence : « Par constat » (par défaut) ou « Annuelle ». Elle ne concerne que la barrière de rappel.

#### Scenario: Dégressivité annuelle
- **WHEN** l'utilisateur saisit une dégressivité de 5 points, annuelle, sur un Phoenix trimestriel de 3 ans au rappel de 100 %
- **THEN** l'échéancier montre une barrière de rappel de 100 % aux mois 3 à 12, 95 % aux mois 15 à 24 et 90 % aux mois 27 à 33, puis l'échéance au mois 36

### Requirement: Bornes et cohérence des paramètres
Une valeur hors de ses bornes SHALL être signalée sous son champ, et le produit n'est pas recalculé tant qu'elle n'est pas corrigée. Il en va de même pour une maturité qui n'est pas un multiple de la période d'observation, une barrière de coupon au-dessus de la barrière de rappel, ou un cap sous le bonus. Les bornes sont celles de `product-structurer`, plus : cap de 50 à 200 %, bonus de 100 à 200 %, barrière désactivante de 101 à 200 %, rebate de 0 à 30 %, dividende saisi de 0 à 15 %.

#### Scenario: Maturité incompatible
- **WHEN** l'utilisateur saisit 20 mois avec des observations semestrielles
- **THEN** le champ de la maturité indique qu'elle doit être un multiple de 6 mois, et le dernier résultat reste affiché comme périmé

#### Scenario: Barrière de coupon trop haute
- **WHEN** l'utilisateur saisit une barrière de coupon de 105 % avec un rappel à 100 %
- **THEN** le champ de la barrière de coupon indique qu'elle ne peut dépasser la barrière de rappel

#### Scenario: Barrière désactivante trop basse
- **WHEN** l'utilisateur saisit une barrière désactivante de 100 % pour un shark fin
- **THEN** le champ indique « barrière désactivante : de 101 à 200 % »

#### Scenario: Maturité libre sans fréquence
- **WHEN** l'utilisateur saisit 20 mois pour un discount
- **THEN** la maturité est acceptée, le discount n'ayant pas de période d'observation

#### Scenario: Dividende saisi trop haut
- **WHEN** l'utilisateur saisit un dividende de 20 % pour un sous-jacent
- **THEN** la cellule indique « dividende : de 0 à 15 % », et le dernier résultat reste affiché comme périmé

### Requirement: Calcul du produit
Le produit SHALL être recalculé après chaque modification valide, une fois la saisie arrêtée depuis 400 ms. Le résultat affiche la mesure au pair du mécanisme (`product-mechanisms`) et le taux sans risque retenu, puis l'échéancier. Pendant le calcul, l'ancien résultat est atténué. La mesure se lit selon le mécanisme :
- coupon : le coupon annuel au pair, le coupon par période et la valeur du produit au coupon saisi s'il y en a un ;
- participation : la participation au pair ;
- prix juste : le prix juste, sa décote ou sa prime, et le rendement maximal annualisé, celui d'un remboursement au cap.

#### Scenario: Coupon au pair mensuel
- **WHEN** un Phoenix mensuel est calculé avec un coupon au pair de 8,40 % par an
- **THEN** le résultat affiche « 8,40 % par an », « soit 0,70 % par mois »

#### Scenario: Coupon saisi
- **WHEN** l'utilisateur saisit un coupon de 8 % par an
- **THEN** le résultat affiche le coupon au pair et la valeur du produit avec un coupon de 8 %, en % du nominal

#### Scenario: Participation d'un shark fin
- **WHEN** un shark fin est calculé avec une participation au pair de 74 %
- **THEN** le résultat affiche « Participation au pair 74,00 % », sans coupon

#### Scenario: Prix juste d'un discount
- **WHEN** un discount d'un an au cap de 100 % est calculé avec un prix juste de 92,00 %
- **THEN** le résultat affiche le prix juste de 92,00 %, une décote de 8,00 % et un rendement maximal de 8,70 % par an

### Requirement: Échéancier du produit
L'échéancier SHALL lister chaque observation : son numéro, son mois, sa barrière de rappel (sauf à l'échéance) et, pour le Phoenix, sa barrière de coupon. La dernière ligne est l'échéance et rappelle les barrières du mécanisme à l'échéance : protection, barrière désactivante, barrière du bonus, avec leur observation, ou le cap. Un mécanisme observé à l'échéance seulement a une seule ligne.

#### Scenario: Échéancier d'une Athena annuelle de 3 ans
- **WHEN** une Athena annuelle de 36 mois au rappel de 100 % sans dégressivité est calculée
- **THEN** l'échéancier compte trois lignes : mois 12 et 24 avec un rappel à 100 %, puis l'échéance au mois 36 avec la protection de 60 % européenne

#### Scenario: Échéancier d'un bonus
- **WHEN** un bonus de 24 mois est calculé
- **THEN** l'échéancier compte une seule ligne, l'échéance au mois 24, avec la barrière de 70 % continue, le bonus de 115 % et le cap de 130 %

### Requirement: Produit impossible à calculer
Quand le produit ne peut être calculé, le résultat SHALL en donner la raison : aucun sous-jacent, données manquantes d'une valeur (nommée), paire de moins de 60 rendements communs (nommée), ou aucun coupon (ou aucune participation) positif ne ramène le produit au pair.

#### Scenario: Corrélation inconnue
- **WHEN** deux sous-jacents ont moins de 60 rendements communs
- **THEN** le résultat nomme la paire et dit que leur corrélation ne peut être estimée

#### Scenario: Pas de coupon au pair
- **WHEN** aucun coupon positif ne ramène le produit au pair
- **THEN** le résultat le dit, sans afficher de coupon

### Requirement: Endpoint de calcul d'un produit
`POST /api/products/price` SHALL recevoir les tickers dans l'ordre et les paramètres du produit, dividendes saisis compris, et rendre les données des sous-jacents (type, dividende retenu et sa source), les paramètres retenus, la mesure au pair (coupon, participation ou prix juste), la valeur au coupon saisi, le taux et l'échéancier, avec leur `provenance`. Des paramètres invalides donnent une erreur 422 qui nomme les champs en cause.

#### Scenario: Même produit, même résultat
- **WHEN** le même produit est demandé deux fois sur le même cache
- **THEN** les deux réponses sont strictement identiques

#### Scenario: Paramètre hors bornes
- **WHEN** la requête demande une maturité de 120 mois
- **THEN** la réponse est une erreur 422 qui nomme la maturité et ses bornes, de 12 à 96 mois

#### Scenario: Mécanisme inconnu
- **WHEN** la requête demande un mécanisme qui n'est pas l'un des sept du formulaire
- **THEN** la réponse est une erreur 422 qui nomme le mécanisme

#### Scenario: Dividende saisi hors bornes
- **WHEN** la requête saisit un dividende de 20 % pour ^STOXX50E
- **THEN** la réponse est une erreur 422 qui nomme le dividende de ^STOXX50E et ses bornes, de 0 à 15 %

### Requirement: Produit conservé
Le produit en cours (sous-jacents, dividendes saisis et paramètres) SHALL être conservé au changement d'onglet et au rechargement de la page, dans le navigateur. Un bouton « Nouveau produit » revient aux valeurs par défaut, sans sous-jacent.

#### Scenario: Rechargement
- **WHEN** l'utilisateur a composé un Phoenix sur ASML.AS, SAP.DE et MC.PA puis recharge la page
- **THEN** le sous-onglet Produit affiche les mêmes sous-jacents et paramètres, et le produit est recalculé

#### Scenario: Dividende saisi gardé
- **WHEN** l'utilisateur a saisi 5 % pour ^STOXX50E puis recharge la page
- **THEN** la ligne de ^STOXX50E affiche toujours 5 % marqué « Saisi »

### Requirement: Avertissement du produit
Le résultat SHALL porter, en Texte 3, la mention de simulation indicative de `product-structurer` : chiffres simulés sur paramètres historiques, ni cotation d'émetteur ni conseil, hors marge de structuration, volatilité implicite, coûts de financement et ajustement quanto.

#### Scenario: Mention présente
- **WHEN** un coupon au pair est affiché
- **THEN** la mention de simulation indicative est visible sous le résultat

### Requirement: Indice comme sous-jacent
Un indice trouvé par la recherche (`ticker-search`) SHALL s'ajouter aux sous-jacents comme une action, seul ou mêlé à des actions, dans la limite de dix. Il suit le chemin d'un sous-jacent hors univers : sa fiche et son historique complet de clôtures sont récupérés auprès de Yahoo et gardés 24 h. Son niveau initial est sa dernière clôture.

#### Scenario: Phoenix sur l'Euro Stoxx 50
- **WHEN** l'utilisateur ajoute ^STOXX50E seul
- **THEN** sa ligne est en chargement, puis affiche « EURO STOXX 50 », sa dernière clôture et sa volatilité 1 an, et le produit est calculé sur l'indice seul

#### Scenario: Panier mêlant indice et action
- **WHEN** l'utilisateur compose un worst-of sur ^STOXX50E et ASML.AS
- **THEN** le produit est calculé avec la corrélation entre l'indice et l'action, comme pour deux actions

### Requirement: Dividende retenu d'un sous-jacent
Chaque sous-jacent SHALL avoir un dividende retenu et sa source : « Saisi » s'il a été saisi ; sinon, pour un indice de l'application, « Constituants » ; sinon, pour une action, « Yahoo », un dividende absent valant 0 % ; sinon, pour un autre indice, 0 % « Inconnu ». La ligne affiche le dividende retenu et sa source.

#### Scenario: Indice de l'application
- **WHEN** l'utilisateur ajoute ^STOXX50E et que les constituants de l'Euro Stoxx 50 sont en cache
- **THEN** son dividende est la moyenne des rendements du dividende des constituants, pondérée par leur capitalisation, marquée « Constituants »

#### Scenario: Autre indice
- **WHEN** l'utilisateur ajoute ^FCHI
- **THEN** sa ligne affiche un dividende de 0 % marqué « Inconnu », et le résultat dit « Dividende de ^FCHI inconnu : 0 % retenu, saisissez-le »

### Requirement: Estimation du dividende par les constituants
Le dividende estimé d'un indice de l'application (S&P 100 `^OEX`, Nasdaq 100 `^NDX`, Euro Stoxx 50 `^STOXX50E`, FTSE 100 `^FTSE`, Nikkei 225 `^N225`) SHALL être la moyenne des rendements du dividende de ses constituants en cache, pondérée par leur capitalisation. Un constituant sans dividende compte pour 0 % ; un constituant sans capitalisation est écarté. Sans aucun constituant utilisable, le dividende est « Inconnu ».

#### Scenario: Constituant sans capitalisation
- **WHEN** un constituant du FTSE 100 n'a pas de capitalisation en cache
- **THEN** il est écarté de la moyenne du dividende de ^FTSE, et les autres constituants gardent leur poids relatif

### Requirement: Dividende saisi
La cellule du dividende de chaque sous-jacent, indice ou action, SHALL permettre de saisir un dividende annuel en %, de 0 à 15 %. Le dividende saisi remplace l'estimation dans le calcul, le Diagnostic, la sensibilité, le Monte Carlo, la Comparaison et le rapport. Vider le champ revient à l'estimation. Retirer le sous-jacent oublie son dividende saisi.

#### Scenario: Décrément saisi
- **WHEN** l'utilisateur saisit 5 % pour ^STOXX50E
- **THEN** la ligne affiche 5 % marqué « Saisi », et le produit est recalculé avec un dividende de 5 % pour l'indice

#### Scenario: Indice dividendes réinvestis
- **WHEN** l'utilisateur saisit 0 % pour ^GDAXI
- **THEN** la ligne affiche 0 % marqué « Saisi », et le résultat ne signale plus de dividende inconnu

#### Scenario: Retour à l'estimation
- **WHEN** l'utilisateur vide le dividende saisi de ^STOXX50E
- **THEN** la ligne revient à l'estimation marquée « Constituants », et le produit est recalculé

### Requirement: Dividende saisi d'un ticker absent
Un dividende saisi pour un ticker absent des sous-jacents de la requête SHALL être ignoré, sans erreur.

#### Scenario: Ticker retiré
- **WHEN** la requête porte sur ASML.AS seule avec un dividende saisi pour ^STOXX50E
- **THEN** le produit est calculé sur ASML.AS avec son dividende Yahoo, sans erreur 422
