# basket-analytics Specification

## Purpose

Permet à un structureur de composer dans le Terminal un panier de sous-jacents de l'univers et d'en lire les données utiles à un produit structuré : volatilités, corrélations, solidité des fondamentaux, position technique, dividende et prochaines publications. Les visuels du panier passent par la bibliothèque des spécialistes (spec `agent-visuals`).

## Requirements

### Requirement: Panier à partir de valeurs citées
Quand l'intention du tour est `basket` et que la demande cite au moins deux valeurs de l'univers, le Terminal SHALL construire un panier équipondéré de ces valeurs, dans l'ordre de citation, et afficher une `BasketCard`. Un panier compte de 2 à 10 valeurs ; les valeurs citées hors univers sont ignorées et signalées dans la réponse.

#### Scenario: Panier de quatre valeurs européennes
- **WHEN** l'utilisateur demande « Montre-moi le panier ASML, SAP, LVMH, TotalEnergies »
- **THEN** le flux annonce l'intention `basket`, puis une `BasketCard` de ces quatre valeurs, dans cet ordre, et le visuel « Corrélations du panier » du Financial Analyst

#### Scenario: Valeur hors univers
- **WHEN** l'utilisateur demande un panier « ASML, SAP, Tesla », Tesla n'étant pas dans l'univers
- **THEN** le panier compte ASML et SAP, et la réponse indique que Tesla n'a pas été retenue faute de données

#### Scenario: Trop de valeurs
- **WHEN** l'utilisateur cite douze valeurs pour un panier
- **THEN** le panier retient les dix premières citées et la réponse le signale

### Requirement: Panier proposé par critères
Quand l'intention est `basket` et que la demande ne cite pas au moins deux valeurs, le modèle léger SHALL en lire les critères : nombre de valeurs (4 par défaut), marchés, secteurs, bornes de volatilité 30 jours, exigence de fondamentaux « Solides », préférence de corrélation (faible, forte ou indifférente), valeurs imposées et valeurs exclues. Un outil déterministe SHALL composer le panier à partir de l'univers en cache.

#### Scenario: Panier peu corrélé sous contrainte de volatilité
- **WHEN** l'utilisateur demande « 4 valeurs européennes peu corrélées, vol < 30 %, fondamentaux solides »
- **THEN** le flux affiche une `BasketCard` de 4 valeurs européennes dont la volatilité 30 jours est inférieure à 30 % et le verdict « Solides », avec les critères en clair

#### Scenario: Valeur imposée
- **WHEN** l'utilisateur demande « Construis un panier de 3 valeurs autour d'ASML, peu corrélées entre elles »
- **THEN** ASML fait partie du panier et les deux autres valeurs sont choisies par l'outil

#### Scenario: Pas assez de candidates
- **WHEN** les critères ne retiennent que deux valeurs pour un panier de quatre demandé
- **THEN** le panier compte ces deux valeurs et la réponse indique que les critères n'en retiennent pas davantage

#### Scenario: Aucune candidate
- **WHEN** aucun titre de l'univers ne satisfait les critères
- **THEN** aucune `BasketCard` n'est ajoutée et la réponse dit quels critères écarter

### Requirement: Sélection déterministe des valeurs d'un panier par critères
L'outil SHALL filtrer l'univers par les critères, garder au plus les 15 plus grandes capitalisations en euros, puis partir des valeurs imposées, ou à défaut de la plus grande capitalisation. Il ajoute une à une la candidate de corrélation moyenne la plus faible (préférence faible) ou la plus forte (préférence forte) avec les valeurs déjà retenues, ou la plus grande capitalisation (indifférente). À entrées égales, le panier est identique.

#### Scenario: Reproductibilité
- **WHEN** la même demande par critères est posée deux fois sur le même cache
- **THEN** les deux paniers comptent les mêmes valeurs dans le même ordre

#### Scenario: Préférence de corrélation forte
- **WHEN** l'utilisateur demande « un panier de 3 valeurs du luxe très corrélées »
- **THEN** chaque valeur ajoutée après la première est la candidate dont la corrélation moyenne avec les valeurs déjà retenues est la plus forte

### Requirement: Priorité du screening des baisses
Une demande de valeurs en baisse sans justification économique SHALL rester un screening des baisses (`drop_screen`), même si elle parle de panier. Son panier reste celui que retient le Financial Analyst (spec `ai-terminal`, « Panier retenu avant les autres spécialistes »), avec 1 an de clôtures.

#### Scenario: Panier de baisses injustifiées
- **WHEN** l'utilisateur demande « un panier de valeurs qui ont baissé sans raison »
- **THEN** le flux annonce l'intention `drop_screen` et affiche une `DropScreenCard`, pas une `BasketCard`

### Requirement: Panier transmis aux spécialistes
Pour un panier construit, le Terminal SHALL composer le panier avant les spécialistes et toujours activer le Financial Analyst. Chaque spécialiste activé reçoit dans ses faits le panier, ses agrégats et sa matrice de corrélation ; le Technical Analyst reçoit aussi les indicateurs techniques de ses valeurs. Les jeux de données `basket` et `correlation` des visuels portent ce panier.

#### Scenario: Financial Analyst non choisi par le moteur
- **WHEN** l'intention est `basket` et que System One n'active que le Market Strategist
- **THEN** le Financial Analyst est activé lui aussi, et les deux reçoivent le panier dans leurs faits

#### Scenario: Technical Analyst activé
- **WHEN** le Technical Analyst est activé pour un panier de 4 valeurs
- **THEN** ses faits contiennent les indicateurs techniques de ces 4 valeurs, calculés sur leur historique en cache

### Requirement: Modification d'un panier affiché
Une demande qui ajoute, retire ou remplace des valeurs d'un panier affiché SHALL recalculer toutes ses données, renvoyer la `BasketCard` avec son identifiant inchangé, et résoudre de nouveau les visuels de ce panier sur le canvas (même modèle, même identifiant), sans lancer d'agent. Un panier ramené à moins de deux valeurs est retiré avec ses visuels ; au-delà de dix, les ajouts en trop sont refusés et signalés.

#### Scenario: Remplacer une valeur
- **WHEN** le canvas montre un panier ASML, SAP, LVMH et son visuel « Corrélations du panier », et l'utilisateur demande « remplace SAP par Siemens »
- **THEN** le flux annonce l'intention `canvas_edit`, renvoie la `BasketCard` et le visuel avec les mêmes `id`, pour ASML, Siemens et LVMH, et la réponse décrit le remplacement

#### Scenario: Valeur ajoutée sans historique en cache
- **WHEN** l'utilisateur ajoute au panier une valeur dont l'historique complet n'est pas en cache
- **THEN** le flux émet `data_fetching` pour cet historique avant de renvoyer les cartes recalculées

#### Scenario: Panier réduit à une valeur
- **WHEN** l'utilisateur retire deux valeurs d'un panier de trois
- **THEN** la `BasketCard` et les visuels de ce panier sont retirés (`card_pruned`)

### Requirement: Volatilités réalisées
Pour chaque valeur du panier, le Terminal SHALL calculer la volatilité réalisée annualisée sur 30, 90 et 252 séances : écart-type des N derniers rendements logarithmiques quotidiens multiplié par √252, en %. Une fenêtre plus longue que l'historique donne `null`.

#### Scenario: Valeur cotée depuis six mois
- **WHEN** une valeur du panier ne compte que 130 séances d'historique
- **THEN** ses volatilités 30 et 90 jours sont affichées et sa volatilité 1 an vaut `null`, affichée « — »

### Requirement: Corrélations du panier
Le Terminal SHALL calculer la corrélation de chaque paire de valeurs sur des rendements logarithmiques alignés aux dates communes : quotidiens sur les 252 dernières séances communes, ou hebdomadaires sur 2 ans si le panier mêle l'Asie à l'Europe ou aux États-Unis (clôtures non simultanées). Une paire de moins de 60 rendements communs vaut `null`. La matrice porte sa méthode et sa fenêtre, que le visuel affiche.

#### Scenario: Panier mono-zone
- **WHEN** le panier ne compte que des valeurs européennes
- **THEN** le visuel « Corrélations du panier » indique « Rendements quotidiens · 1 an » et sa diagonale vaut 1

#### Scenario: Panier mêlant Japon et États-Unis
- **WHEN** le panier compte Toyota (7203.T) et Apple (AAPL)
- **THEN** la matrice est calculée sur des rendements hebdomadaires, et le visuel indique « Rendements hebdomadaires · 2 ans »

#### Scenario: Historique commun trop court
- **WHEN** deux valeurs n'ont que 40 rendements communs
- **THEN** leur corrélation vaut `null` et la case affiche « — »

### Requirement: Agrégats du panier
La `BasketCard` SHALL afficher : nombre de valeurs, devises (mention « Devises multiples » si elles diffèrent), volatilité 1 an moyenne, volatilité 1 an du panier équipondéré (issue des volatilités et corrélations ci-dessus), corrélation moyenne, paires la moins et la plus corrélées, rendement du dividende moyen, prochaine publication de résultats du panier, et nombre de valeurs aux fondamentaux « Solides » et « Fragiles ».

#### Scenario: Panier en euros et en livres
- **WHEN** le panier compte ASML (EUR) et Shell (GBp)
- **THEN** la `BasketCard` affiche « Devises multiples » avec la liste des devises

#### Scenario: Volatilité du panier
- **WHEN** toutes les volatilités 1 an et corrélations du panier sont connues
- **THEN** la volatilité du panier équipondéré est affichée et ne dépasse pas la volatilité 1 an moyenne

### Requirement: Verdict de fondamentaux
Chaque valeur SHALL recevoir un verdict issu de six tests : croissance du chiffre d'affaires > 0, croissance des bénéfices > 0, marge opérationnelle ≥ 10 %, ROE ≥ 10 %, free cash flow > 0, dette / fonds propres < 150 %. Avec moins de 4 tests connus, le verdict est « Inconnus » ; sinon « Solides » si au moins 80 % des tests connus passent, « Fragiles » si au plus 40 % passent, « Mixtes » entre les deux. Le détail des tests est consultable.

#### Scenario: Société solide
- **WHEN** une valeur passe 5 de ses 6 tests
- **THEN** son verdict est « Solides » et le détail montre le test échoué

#### Scenario: Données insuffisantes
- **WHEN** seuls 3 tests d'une valeur sont connus
- **THEN** son verdict est « Inconnus »

### Requirement: Position technique
Pour chaque valeur, le Terminal SHALL calculer sur l'historique complet de clôtures : le plus haut historique et sa date, l'écart au plus haut historique, le drawdown maximal sur 252 et 1 260 séances, et la position dans le range 52 semaines (0 % au plus bas, 100 % au plus haut). Repères : « Proche du plus haut historique » à −5 % ou moins d'écart, « Forte baisse » à −30 % ou plus.

#### Scenario: Valeur à son plus haut
- **WHEN** la dernière clôture d'une valeur est à 2 % sous son plus haut historique
- **THEN** la ligne affiche l'écart −2 % et le repère « Proche du plus haut historique »

#### Scenario: Historique de moins de 5 ans
- **WHEN** une valeur n'est cotée que depuis 3 ans
- **THEN** son drawdown 5 ans porte sur ses 3 ans d'historique et la ligne indique la date de début de l'historique

### Requirement: Dividende et publications
Chaque ligne de la `BasketCard` SHALL afficher la devise, le rendement du dividende et la prochaine date de publication de résultats issus du cache de l'univers.

#### Scenario: Valeur sans dividende
- **WHEN** une valeur du panier ne verse pas de dividende
- **THEN** son rendement affiche 0 %, et non « — »

### Requirement: Données manquantes et provenance du panier
Une donnée qui ne peut être calculée SHALL valoir `null` sans faire échouer le panier. La `BasketCard` et les visuels du panier portent une `provenance` dont `asOf` est la plus ancienne des données utilisées et `stale` vaut vrai si l'une est périmée. Si l'historique d'une valeur ne peut être récupéré, ses métriques d'historique valent `null` et la réponse le signale.

#### Scenario: Échec du fetch d'historique
- **WHEN** Yahoo ne répond pas pour l'historique complet d'une valeur du panier, sans historique en cache
- **THEN** le panier est affiché, cette valeur a ses volatilités, corrélations et repères techniques à « — », et la réponse le signale

### Requirement: Carte du panier
La `BasketCard` SHALL porter le panier (identifiant, valeurs, critères éventuels), ses agrégats et une ligne par valeur. C'est une carte de faits et un tableau de valeurs (spec `ai-terminal`) : elle s'affiche dans le groupe « Valeurs », avec la capitalisation, et est rendue conformément à `DESIGN.md`. Les visuels qui lisent le panier portent son identifiant.

#### Scenario: Visuel lié au panier
- **WHEN** le Terminal affiche un panier et le visuel « Corrélations du panier »
- **THEN** le visuel porte l'identifiant du panier de la `BasketCard`, et ses lignes et colonnes suivent l'ordre des valeurs du panier

### Requirement: Commentaire du Financial Analyst sur un panier
Pour un panier construit, le Financial Analyst SHALL recevoir les faits du panier et rédiger une `ThesisSynthesisCard` sur sa cohérence pour un produit structuré (dispersion, risque worst-of, niveau de volatilité, fondamentaux faibles, publications proches), sans produire de chiffre absent des faits.

#### Scenario: Panier avec une valeur fragile
- **WHEN** une valeur du panier a le verdict « Fragiles »
- **THEN** la `ThesisSynthesisCard` du Financial Analyst la nomme parmi les risques du panier
