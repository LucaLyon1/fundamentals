# macro-dashboard Specification

## Purpose

Donne une vue d'ensemble du contexte macroéconomique et des marchés suivis par les analystes : indices, taux, devises, matières premières, risque, croissance, inflation et politique monétaire. Les données sont rafraîchies une fois par jour et servies depuis le cache.

## Requirements

### Requirement: Séries de marché
L'onglet Macro SHALL présenter 26 séries de marché en cinq groupes, dans cet ordre : « Indices actions », « Taux américains », « Devises et crypto », « Matières premières » et « Risque ». Dans chaque groupe, les séries suivent l'ordre fixé par les scénarios ci-dessous. Chaque série porte sa source : Yahoo Finance ou FRED (Réserve fédérale de Saint-Louis).

#### Scenario: Indices actions
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Indices actions » liste S&P 500, Nasdaq 100, Euro Stoxx 50, CAC 40, DAX, FTSE 100 et Nikkei 225, tous de source Yahoo Finance

#### Scenario: Taux américains
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Taux américains » liste les taux à 3 mois, 2 ans, 5 ans, 10 ans et 30 ans, puis la pente 10 ans – 2 ans ; le taux à 2 ans et la pente viennent de FRED, les autres de Yahoo Finance

#### Scenario: Devises et crypto
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Devises et crypto » liste Dollar Index, EUR/USD, GBP/USD, USD/JPY et Bitcoin (en dollars), tous de source Yahoo Finance

#### Scenario: Matières premières
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Matières premières » liste pétrole WTI, pétrole Brent, gaz naturel, or, argent et cuivre, tous de source Yahoo Finance (contrats à terme de première échéance)

#### Scenario: Risque
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Risque » liste le VIX, de source Yahoo Finance, puis l'écart de crédit high yield américain, de source FRED

### Requirement: Indicateurs économiques
L'onglet Macro SHALL présenter 10 indicateurs économiques de source FRED, en trois groupes, dans cet ordre : « Croissance et emploi », « Inflation » et « Politique monétaire ». Chaque indicateur porte sa zone : États-Unis ou zone euro.

#### Scenario: Croissance et emploi
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Croissance et emploi » liste, pour les États-Unis : PIB réel (trimestriel, en rythme annualisé), créations d'emplois non agricoles (mensuelles), taux de chômage et confiance des consommateurs de l'université du Michigan

#### Scenario: Inflation
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Inflation » liste CPI, CPI sous-jacent et PCE sous-jacent pour les États-Unis, puis HICP pour la zone euro, chacun en glissement sur 1 an

#### Scenario: Politique monétaire
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Politique monétaire » liste le taux des Fed funds (borne haute de la fourchette cible), pour les États-Unis, puis le taux de la facilité de dépôt de la BCE, pour la zone euro

### Requirement: Niveau d'une série de marché
Chaque série de marché SHALL avoir pour niveau sa dernière observation, avec sa date. Pour une série Yahoo, c'est la clôture de la dernière séance terminée, selon la règle des séances closes de `stock-snapshot`. Pour les devises et le Bitcoin, cotés en continu, c'est la dernière journée terminée dans leur fuseau de cotation. Pour une série FRED, c'est la dernière observation renseignée ; les jours sans valeur sont ignorés.

#### Scenario: Séance en cours
- **WHEN** le rafraîchissement a lieu à 15:00 heure de New York, un jour de séance
- **THEN** le niveau du S&P 500 est la clôture de la veille, datée de la veille

#### Scenario: Observation FRED manquante
- **WHEN** le CSV FRED du taux à 2 ans contient une valeur vide au 26/11/2026, et 4,69 au 27/11/2026
- **THEN** le niveau du taux à 2 ans vaut 4,69, daté du 27/11/2026

### Requirement: Variations d'une série de marché
Chaque série de marché SHALL porter cinq variations de son niveau : 1 jour (contre l'observation précédente), 1 semaine, 1 mois et 1 an (contre la dernière observation datée au plus tard 7 jours, 1 mois ou 1 an avant), et YTD (contre la dernière observation de l'année précédente). Une variation dont la référence manque vaut `null`.

#### Scenario: Variation sur un mois
- **WHEN** l'or clôture à 3 700 le 30/11/2026, et sa dernière clôture au 30/10/2026 ou avant vaut 3 500
- **THEN** sa variation sur 1 mois vaut +5,71 %

#### Scenario: Variation depuis le 1er janvier
- **WHEN** le dernier niveau de l'Euro Stoxx 50 est 6 132,96, et sa dernière clôture de 2025 est 5 575,42
- **THEN** sa variation YTD vaut +10,0 %

### Requirement: Unités des séries de marché
Les variations des cours, des indices et du VIX SHALL être exprimées en %, rapportées à la référence. Celles des taux et des écarts de taux (pente, high yield) sont des différences, exprimées en points de base (pb). Les niveaux des taux sont affichés en %, ceux des écarts en pb.

#### Scenario: Taux à 10 ans
- **WHEN** le taux à 10 ans vaut 4,92 % et valait 4,95 % à la séance précédente
- **THEN** sa variation sur 1 jour vaut −3 pb

#### Scenario: Écart high yield
- **WHEN** l'écart high yield vaut 3,68 points de pourcentage
- **THEN** son niveau s'affiche « 368 pb »

### Requirement: Transformations des indicateurs économiques
Chaque indicateur économique SHALL être calculé à partir de sa série FRED :
- inflation : glissement sur 1 an de l'indice des prix, en % ;
- créations d'emplois : variation mensuelle de l'emploi salarié, en milliers ;
- PIB, chômage, confiance et taux directeurs : la valeur publiée, telle quelle.

#### Scenario: Glissement annuel du CPI
- **WHEN** l'indice CPI vaut 337,476 en octobre 2026 et 327,000 en octobre 2025
- **THEN** l'inflation CPI d'octobre 2026 vaut 3,20 %

#### Scenario: Créations d'emplois
- **WHEN** l'emploi salarié non agricole vaut 159 293 milliers en octobre 2026 et 159 128 milliers en septembre 2026
- **THEN** les créations d'emplois d'octobre 2026 valent +165 milliers

### Requirement: Publication précédente et comparaison sur un an
Chaque indicateur mensuel ou trimestriel SHALL porter sa dernière valeur et sa période, la valeur de la période précédente, l'écart entre les deux et la valeur d'il y a un an (12 mois ou 4 trimestres plus tôt). L'écart est en points de % pour un indicateur en %, en milliers pour les créations d'emplois, en points pour la confiance. Une valeur dont la période manque vaut `null`.

#### Scenario: Taux de chômage
- **WHEN** le chômage américain vaut 4,1 % en octobre 2026, 4,2 % en septembre 2026 et 4,0 % en octobre 2025
- **THEN** l'indicateur affiche 4,1 % pour octobre 2026, 4,2 % pour la période précédente, un écart de −0,1 pt et 4,0 % il y a un an

#### Scenario: PIB trimestriel
- **WHEN** la dernière observation du PIB réel est celle du 3e trimestre 2026
- **THEN** sa période s'affiche « T3 26 », la période précédente est le 2e trimestre 2026, et la valeur d'il y a un an celle du 3e trimestre 2025

### Requirement: Taux directeurs
Un taux directeur SHALL avoir pour valeur son niveau actuel, et pour période la date de son dernier changement. Sa valeur précédente est le niveau d'avant ce changement, et l'écart est exprimé en pb. La valeur d'il y a un an est le niveau en vigueur un an avant la dernière observation.

#### Scenario: Baisse des Fed funds
- **WHEN** la borne haute des Fed funds est passée de 4,25 % à 4,00 % le 29/10/2026, et n'a pas changé depuis
- **THEN** l'indicateur affiche 4,00 %, « depuis le 29 oct 26 », 4,25 % en valeur précédente et un écart de −25 pb

### Requirement: Courbes
Chaque série de marché SHALL porter son historique sur 1 an, jusqu'à son dernier niveau. Chaque indicateur économique porte ses valeurs calculées sur les 2 dernières années (24 mois, 8 trimestres, ou le niveau de fin de mois pour un taux directeur). L'onglet trace chaque historique en une petite courbe, sans axe.

#### Scenario: Courbe du chômage
- **WHEN** le chômage américain est connu jusqu'en octobre 2026
- **THEN** sa courbe trace les 24 valeurs mensuelles de novembre 2024 à octobre 2026

### Requirement: Récupération auprès de Yahoo
Le rafraîchissement macro SHALL obtenir les séries Yahoo uniquement par appels groupés : au plus une requête de cotation et des requêtes d'historiques de 20 séries au plus, envoyées l'une après l'autre. Chaque requête est retentée avec un délai croissant en cas de limitation de débit ou d'erreur transitoire.

#### Scenario: Nombre de requêtes Yahoo
- **WHEN** les 23 séries Yahoo sont rafraîchies
- **THEN** le rafraîchissement envoie au plus 3 requêtes à Yahoo, hors nouvelles tentatives

### Requirement: Récupération auprès de FRED
Le rafraîchissement macro SHALL obtenir chaque série FRED par le fichier CSV public de la série, sans clé d'API. Les requêtes sont envoyées l'une après l'autre, avec au moins une seconde entre deux requêtes. Chacune est retentée avec un délai croissant en cas d'erreur réseau, de limitation de débit ou d'erreur serveur.

#### Scenario: Requêtes FRED espacées
- **WHEN** les 13 séries FRED sont rafraîchies
- **THEN** 13 requêtes sont envoyées, une seule à la fois, espacées d'au moins une seconde

### Requirement: Fraîcheur des données macro
Les données macro SHALL être périmées quand leur dernier rafraîchissement remonte à plus de 24 heures, ou quand il n'y en a jamais eu. Une requête sur des données périmées lance un rafraîchissement en arrière-plan et répond aussitôt avec le cache, accompagné de `refreshing` = `true`. Un seul rafraîchissement macro s'exécute à la fois, et chaque série est visible dès qu'elle est récupérée.

#### Scenario: Premier appel
- **WHEN** les données macro n'ont jamais été rafraîchies et qu'un client appelle `GET /api/macro`
- **THEN** la réponse arrive aussitôt, avec les 36 séries, sans valeurs, au statut `unavailable`, et `refreshing` = `true`

#### Scenario: Données fraîches
- **WHEN** les données macro ont été rafraîchies il y a 3 heures
- **THEN** aucun rafraîchissement n'est lancé

### Requirement: Tolérance aux échecs des données macro
L'échec d'une série SHALL ne toucher qu'elle : elle garde ses valeurs précédentes, avec le statut `stale`, ou reste `unavailable` si elle n'en a jamais eu. La date du dernier rafraîchissement n'est mise à jour que si au moins une série a été récupérée.

#### Scenario: Série FRED en échec
- **WHEN** la requête du CPI échoue après ses nouvelles tentatives, et les autres séries sont récupérées
- **THEN** le CPI garde ses valeurs précédentes au statut `stale`, et les autres séries sont à jour au statut `ok`

#### Scenario: Réseau coupé
- **WHEN** toutes les requêtes d'un rafraîchissement échouent
- **THEN** la date du dernier rafraîchissement ne change pas, et la requête suivante relance un rafraîchissement

### Requirement: Endpoint macro
L'API SHALL exposer `GET /api/macro`, qui renvoie `{ lastRefreshedAt, refreshing, markets, economy }`. `markets` et `economy` listent leurs groupes dans l'ordre de l'onglet, chacun avec son identifiant, son libellé et ses séries. Chaque série porte son identifiant, son libellé, sa source, son unité, ses valeurs, son historique, `dataStatus` et `asOf`.

#### Scenario: Réponse complète
- **WHEN** un client appelle `GET /api/macro` avec des données fraîches
- **THEN** la réponse contient 5 groupes de marché totalisant 26 séries, et 3 groupes économiques totalisant 10 indicateurs, chacun au statut `ok`

### Requirement: Rafraîchissement manuel
La commande `python -m app.cli refresh macro` SHALL rafraîchir immédiatement les données macro, quelle que soit leur fraîcheur, et afficher le nombre de séries réussies et en échec.

#### Scenario: Commande manuelle
- **WHEN** l'utilisateur lance `python -m app.cli refresh macro` et que toutes les séries sont récupérées
- **THEN** la commande affiche « macro : 36 séries réussies, 0 en échec » et se termine avec le code 0

### Requirement: Tableaux de l'onglet Macro
L'onglet Macro SHALL afficher une section « Marchés » puis une section « Économie ». Chaque section est un tableau unique, où les séries sont regroupées sous l'en-tête de leur groupe, de sorte que les colonnes s'alignent d'un groupe à l'autre. Colonnes des marchés : Série, Dernier, Date, 1 j, 1 sem., 1 mois, YTD, 1 an, Tendance 1 an. Colonnes de l'économie : Indicateur, Zone, Dernier, Période, Précédent, Écart, Il y a 1 an, Tendance 2 ans.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/macro` avec des données fraîches
- **THEN** la section Marchés affiche ses cinq groupes, puis la section Économie ses trois groupes, avec leurs colonnes dans l'ordre indiqué

### Requirement: Couleurs des variations macro
Les variations des cours (indices actions, devises, Bitcoin, matières premières) SHALL suivre les couleurs de marché de DESIGN.md, avec signe et flèche. Les variations des taux, des écarts de taux et du VIX, et les écarts des indicateurs économiques, ne sont pas colorés : leur hausse n'est ni bonne ni mauvaise en soi. Ils gardent leur signe.

#### Scenario: Hausse du pétrole
- **WHEN** le WTI progresse de 1,2 % sur un jour
- **THEN** sa variation sur 1 jour s'affiche en vert, avec un signe + et une flèche ▲

#### Scenario: Hausse du VIX
- **WHEN** le VIX progresse de 7 % sur un jour
- **THEN** sa variation s'affiche « +7,0 % », sans couleur de hausse ni de baisse

### Requirement: Infobulles des séries macro
Chaque série et chaque indicateur de l'onglet Macro SHALL porter une infobulle, atteignable au clavier, qui explique pourquoi les analystes le suivent, comment il est calculé et quelle est sa source.

#### Scenario: Infobulle de la pente
- **WHEN** l'utilisateur survole ou focalise la pente 10 ans – 2 ans
- **THEN** l'infobulle explique qu'une pente négative (courbe inversée) a souvent précédé les récessions américaines, que la valeur est l'écart entre les taux à 10 ans et à 2 ans, et que la source est FRED

### Requirement: Séries sans données
Une série au statut `unavailable` SHALL afficher « — » dans chaque cellule de valeur. Pendant un rafraîchissement, ses cellules s'affichent en chargement. Une série au statut `stale` affiche ses valeurs précédentes, avec leur date.

#### Scenario: Premier chargement
- **WHEN** l'onglet Macro est ouvert pendant le premier rafraîchissement, et que seules les séries Yahoo sont déjà récupérées
- **THEN** les séries Yahoo affichent leurs valeurs, et les séries FRED des cellules en chargement

### Requirement: Mise à jour pendant un rafraîchissement
Tant que `refreshing` vaut `true`, l'onglet Macro SHALL interroger de nouveau `GET /api/macro` toutes les 2,5 s, et cesse dès que `refreshing` vaut `false` ou que l'utilisateur quitte l'onglet.

#### Scenario: Fin du rafraîchissement
- **WHEN** l'onglet Macro est affiché pendant un rafraîchissement, puis que `refreshing` passe à `false`
- **THEN** l'onglet affiche les dernières valeurs et n'interroge plus l'API

### Requirement: Mention des sources
L'onglet Macro SHALL afficher sous ses tableaux la mention « Sources : Yahoo Finance et FRED (Réserve fédérale de Saint-Louis). Données de clôture, rafraîchies une fois par jour. »

#### Scenario: Pied de l'onglet
- **WHEN** l'onglet Macro est affiché
- **THEN** la mention des sources apparaît sous le dernier tableau
