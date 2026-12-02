# screener-presets Specification

## Purpose

Donne au Screener des points de départ éprouvés, les screens prédéfinis, et permet d'enregistrer ses propres screens dans le navigateur pour les rouvrir plus tard.

## Requirements

### Requirement: Menu des screens
L'onglet Screener SHALL proposer un menu déroulant « Screens », au-dessus du constructeur de critères. Il a deux sections : « Prédéfinis », avec chaque screen et sa description d'une ligne, et « Mes screens », avec les screens enregistrés, du plus récent au plus ancien. Le menu suit le comportement des menus déroulants de la spec `index-filters`.

#### Scenario: Ouverture du menu
- **WHEN** l'utilisateur ouvre le menu « Screens » sans avoir rien enregistré
- **THEN** la section « Prédéfinis » liste six screens, et la section « Mes screens » indique « Aucun screen enregistré »

### Requirement: Screens prédéfinis
Le menu SHALL proposer ces six screens prédéfinis, tous en « Toutes les conditions » et triés par capitalisation décroissante :
- Value, Rendement et Croissance raisonnable (GARP), pour la valorisation et le dividende ;
- Momentum, pour la tendance du cours ;
- Qualité et Plébiscitées, pour la solidité et l'avis des analystes.

Leurs critères sont donnés par les exigences « Critères des screens de valorisation » et « Critères des screens de tendance et de qualité ».

#### Scenario: Ouverture du screen Value
- **WHEN** l'utilisateur choisit « Value »
- **THEN** le constructeur contient trois critères : PER entre 0 et 15, cours / valeur comptable au plus 2, DIV% au moins 2, et le tableau se met à jour

### Requirement: Critères des screens de valorisation
Les screens prédéfinis Value, Rendement et Croissance raisonnable SHALL porter exactement ces critères, bornes incluses :

| Screen | Critères |
|---|---|
| Value | `pe` de 0 à 15 ; `priceToBook` ≤ 2 ; `dividendYield` ≥ 2 |
| Rendement | `dividendYield` ≥ 4 ; `debtToEquity` ≤ 1,5 ; `beta` ≤ 1 |
| Croissance raisonnable (GARP) | `peg` de 0 à 1,5 ; `earningsGrowth` ≥ 10 ; `pe` ≤ 25 |

#### Scenario: Screen Rendement
- **WHEN** l'utilisateur choisit « Rendement »
- **THEN** la requête du Screener porte `dividendYield` ≥ 4, `debtToEquity` ≤ 1,5 et `beta` ≤ 1

### Requirement: Critères des screens de tendance et de qualité
Les screens prédéfinis Momentum, Qualité et Plébiscitées SHALL porter exactement ces critères, bornes incluses :

| Screen | Critères |
|---|---|
| Momentum | `perf3m` ≥ 10 ; `fromMa200` ≥ 0 ; `fromHigh52w` ≥ −10 |
| Qualité | `returnOnEquity` ≥ 15 ; `operatingMargin` ≥ 15 ; `debtToEquity` ≤ 1 |
| Plébiscitées | `consensus` dans `strong_buy`, `buy` ; `upsidePct` ≥ 15 ; `analystCount` ≥ 10 |

#### Scenario: Screen Plébiscitées
- **WHEN** l'utilisateur choisit « Plébiscitées »
- **THEN** la requête du Screener porte un critère de liste sur `consensus` (`strong_buy`, `buy`) et deux critères numériques, `upsidePct` ≥ 15 et `analystCount` ≥ 10

### Requirement: Ouverture d'un screen
Ouvrir un screen, prédéfini ou enregistré, SHALL remplacer les critères, la combinaison et le tri du constructeur, et revenir à 20 lignes. Le nom du screen ouvert s'affiche au-dessus du constructeur. Il est suivi de « · modifié » dès que l'utilisateur change un critère, la combinaison ou le tri.

#### Scenario: Screen modifié
- **WHEN** l'utilisateur ouvre « Qualité » puis change le minimum du ROE de 15 à 20
- **THEN** l'en-tête du constructeur affiche « Qualité · modifié »

### Requirement: Enregistrement d'un screen
Le menu SHALL proposer « Enregistrer le screen actuel », qui demande un nom de 1 à 60 caractères et garde les critères, la combinaison et le tri dans le navigateur. Si le nom existe déjà parmi les screens enregistrés, une confirmation est demandée avant de le remplacer. On peut enregistrer au plus 50 screens.

#### Scenario: Nouveau screen
- **WHEN** l'utilisateur enregistre ses critères sous le nom « Banques européennes »
- **THEN** « Banques européennes » apparaît en tête de « Mes screens », devient le screen ouvert, et est toujours là après un rechargement de la page

#### Scenario: Nom déjà pris
- **WHEN** l'utilisateur enregistre sous un nom qui existe déjà
- **THEN** l'application demande « Remplacer le screen « … » ? », et ne remplace qu'après confirmation

#### Scenario: Limite atteinte
- **WHEN** 50 screens sont déjà enregistrés
- **THEN** l'enregistrement d'un nouveau nom est refusé, avec le message « 50 screens au plus : supprimez-en un pour enregistrer celui-ci »

### Requirement: Mise à jour d'un screen enregistré
Quand le screen ouvert est un screen enregistré et modifié, le menu SHALL proposer « Mettre à jour « nom » », qui remplace ses critères sans redemander de nom.

#### Scenario: Mise à jour
- **WHEN** l'utilisateur a ouvert « Banques européennes », ajouté un critère, puis choisi « Mettre à jour « Banques européennes » »
- **THEN** le screen enregistré contient le nouveau critère, et la mention « modifié » disparaît

### Requirement: Renommage et suppression
Chaque screen enregistré SHALL pouvoir être renommé, avec les mêmes règles de nom, ou supprimé depuis le menu. La suppression demande une confirmation. Les screens prédéfinis ne se renomment ni ne se suppriment.

#### Scenario: Suppression
- **WHEN** l'utilisateur supprime « Banques européennes » et confirme
- **THEN** le screen disparaît de « Mes screens », y compris après un rechargement ; si c'était le screen ouvert, ses critères restent dans le constructeur, sans nom

### Requirement: Robustesse des screens enregistrés
Des données enregistrées illisibles ou d'un format inconnu SHALL être ignorées, sans empêcher l'affichage du Screener. Un critère enregistré qui porte sur un indicateur ou un champ absent du catalogue est retiré à l'ouverture du screen, avec l'avertissement « N critère(s) ignoré(s) : indicateur(s) indisponible(s) ».

#### Scenario: Données corrompues
- **WHEN** le stockage du navigateur contient une valeur illisible pour les screens
- **THEN** le Screener s'affiche normalement, et « Mes screens » est vide

#### Scenario: Indicateur disparu
- **WHEN** un screen enregistré contient un critère sur un indicateur retiré du catalogue
- **THEN** ses autres critères s'ouvrent, et l'avertissement « 1 critère ignoré : indicateur indisponible » s'affiche
