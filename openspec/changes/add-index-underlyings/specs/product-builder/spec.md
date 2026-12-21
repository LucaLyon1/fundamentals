## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Ligne d'un sous-jacent
Chaque sous-jacent SHALL afficher son nom, son ticker, sa place, sa devise, son secteur, sa dernière clôture (le niveau initial du produit), son PEG avec le cran de couleur du tableau des valeurs, sa volatilité 1 an, son dividende retenu avec sa source, et son potentiel d'après les analystes. Une donnée inconnue s'affiche « — ». Un indice affiche « Indice » à la place du secteur, et « — » pour le PEG et le potentiel.

#### Scenario: Valeur de l'univers
- **WHEN** l'utilisateur ajoute AAPL, présente dans le S&P 100
- **THEN** sa ligne affiche les données de sa ligne du Screener, sans nouvelle récupération de fiche, et la volatilité 1 an calculée sur les 252 dernières séances de l'historique complet qui sert au pricing

#### Scenario: Ligne d'un indice
- **WHEN** l'utilisateur ajoute ^GSPC
- **THEN** sa ligne affiche « S&P 500 », « Indice » à la place du secteur, sa devise USD, sa dernière clôture, sa volatilité 1 an, et « — » pour le PEG et le potentiel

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
