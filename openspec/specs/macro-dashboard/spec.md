# macro-dashboard Specification

## Purpose

Donne une vue d'ensemble du contexte macroéconomique et des marchés suivis par les analystes : indices, taux, devises, matières premières, risque, croissance, inflation et politique monétaire. Les données sont rafraîchies une fois par jour et servies depuis le cache.

## Requirements

### Requirement: Séries de marché
Les données macro SHALL comprendre 30 séries de marché en cinq groupes, dans cet ordre : « Indices actions », « Taux américains », « Devises et crypto », « Matières premières » et « Risque ». Dans chaque groupe, les séries suivent l'ordre fixé par les scénarios ci-dessous. Chaque série porte sa source : Yahoo Finance ou FRED (Réserve fédérale de Saint-Louis).

#### Scenario: Indices actions
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Indices actions » liste S&P 500, Nasdaq 100, Euro Stoxx 50, CAC 40, DAX, FTSE 100 et Nikkei 225, tous de source Yahoo Finance

#### Scenario: Taux américains
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Taux américains » liste les taux à 3 mois, 2 ans, 5 ans, 10 ans et 30 ans, la pente 10 ans – 2 ans, la pente 10 ans – 3 mois, le taux réel à 10 ans (TIPS) et le point mort d'inflation à 10 ans ; le taux à 2 ans, les deux pentes, le taux réel et le point mort viennent de FRED, les autres de Yahoo Finance

#### Scenario: Devises et crypto
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Devises et crypto » liste Dollar Index, EUR/USD, GBP/USD, USD/JPY et Bitcoin (en dollars), tous de source Yahoo Finance

#### Scenario: Matières premières
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Matières premières » liste pétrole WTI, pétrole Brent, gaz naturel, or, argent et cuivre, tous de source Yahoo Finance (contrats à terme de première échéance)

#### Scenario: Risque
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Risque » liste le VIX, de source Yahoo Finance, puis l'écart de crédit high yield américain et l'écart de crédit investment grade américain, de source FRED

### Requirement: Indicateurs économiques
Les données macro SHALL comprendre 14 indicateurs économiques de source FRED, en quatre groupes, dans cet ordre : « Croissance et emploi », « Inflation », « Politique monétaire » et « Liquidité ». Chaque indicateur porte sa zone : États-Unis ou zone euro.

#### Scenario: Croissance et emploi
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Croissance et emploi » liste, pour les États-Unis : PIB réel (trimestriel, en rythme annualisé), créations d'emplois non agricoles (mensuelles), taux de chômage, règle de Sahm (mensuelle, en temps réel) et confiance des consommateurs de l'université du Michigan

#### Scenario: Inflation
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Inflation » liste CPI, CPI sous-jacent et PCE sous-jacent pour les États-Unis, puis HICP pour la zone euro, chacun en glissement sur 1 an

#### Scenario: Politique monétaire
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Politique monétaire » liste le taux des Fed funds (borne haute de la fourchette cible), pour les États-Unis, puis le taux de la facilité de dépôt de la BCE, pour la zone euro

#### Scenario: Liquidité
- **WHEN** un client lit `GET /api/macro`
- **THEN** le groupe « Liquidité » liste, pour les États-Unis : la liquidité nette de la Fed (hebdomadaire), M2 en glissement sur 1 an (mensuel) et l'indice des conditions financières de la Fed de Chicago, NFCI (hebdomadaire)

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
Les variations des cours, des indices et du VIX SHALL être exprimées en %, rapportées à la référence. Celles des taux (nominaux, réel, point mort) et des écarts de taux (pentes, high yield, investment grade) sont des différences, exprimées en points de base (pb). Les niveaux des taux sont affichés en %, ceux des écarts en pb.

#### Scenario: Taux à 10 ans
- **WHEN** le taux à 10 ans vaut 4,92 % et valait 4,95 % à la séance précédente
- **THEN** sa variation sur 1 jour vaut −3 pb

#### Scenario: Écart high yield
- **WHEN** l'écart high yield vaut 3,68 points de pourcentage
- **THEN** son niveau s'affiche « 368 pb »

#### Scenario: Pente 10 ans – 3 mois inversée
- **WHEN** la pente 10 ans – 3 mois vaut −0,42 point de pourcentage
- **THEN** son niveau s'affiche « −42 pb »

### Requirement: Transformations des indicateurs économiques
Chaque indicateur économique SHALL être calculé à partir de sa série FRED :
- inflation et M2 : glissement sur 1 an de la série, en % ;
- créations d'emplois : variation mensuelle de l'emploi salarié, en milliers ;
- liquidité nette de la Fed : selon l'exigence « Liquidité nette de la Fed », en milliards de dollars ;
- PIB, chômage, règle de Sahm, confiance, NFCI et taux directeurs : la valeur publiée, telle quelle.

#### Scenario: Glissement annuel du CPI
- **WHEN** l'indice CPI vaut 337,476 en octobre 2026 et 327,000 en octobre 2025
- **THEN** l'inflation CPI d'octobre 2026 vaut 3,20 %

#### Scenario: Créations d'emplois
- **WHEN** l'emploi salarié non agricole vaut 159 293 milliers en octobre 2026 et 159 128 milliers en septembre 2026
- **THEN** les créations d'emplois d'octobre 2026 valent +165 milliers

#### Scenario: Glissement annuel de M2
- **WHEN** M2 vaut 23 532,8 milliards de dollars en octobre 2026 et 22 400,0 en octobre 2025
- **THEN** M2 sur 1 an vaut 5,06 % en octobre 2026

### Requirement: Publication précédente et comparaison sur un an
Chaque indicateur mensuel ou trimestriel SHALL porter sa dernière valeur et sa période, la valeur de la période précédente, l'écart entre les deux et la valeur d'il y a un an (12 mois ou 4 trimestres plus tôt). L'écart est dans l'unité de l'indicateur : points de %, milliers (emplois), points (confiance, Sahm, NFCI) ou milliards de dollars (liquidité). Une valeur dont la période manque vaut `null`.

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
Chaque série de marché SHALL porter son historique sur 1 an, jusqu'à son dernier niveau. Chaque indicateur économique porte ses valeurs calculées sur les 2 dernières années (24 mois, 8 trimestres, les observations hebdomadaires de 2 ans, ou le niveau de fin de mois pour un taux directeur). Chaque indicateur de valorisation porte tout son historique. L'onglet trace l'historique de chaque carte en une courbe sans axe, sur la hauteur libre de la carte.

#### Scenario: Courbe du chômage
- **WHEN** le chômage américain est connu jusqu'en octobre 2026
- **THEN** sa courbe trace les 24 valeurs mensuelles de novembre 2024 à octobre 2026

#### Scenario: Courbe du CAPE
- **WHEN** le CAPE est connu de janvier 1881 à novembre 2026
- **THEN** sa courbe trace toutes les valeurs mensuelles de cette période

### Requirement: Récupération auprès de Yahoo
Le rafraîchissement macro SHALL obtenir les séries Yahoo uniquement par appels groupés : au plus une requête de cotation et des requêtes d'historiques de 20 séries au plus, envoyées l'une après l'autre. Chaque requête est retentée avec un délai croissant en cas de limitation de débit ou d'erreur transitoire.

#### Scenario: Nombre de requêtes Yahoo
- **WHEN** les 23 séries Yahoo sont rafraîchies
- **THEN** le rafraîchissement envoie au plus 3 requêtes à Yahoo, hors nouvelles tentatives

### Requirement: Récupération auprès de FRED
Le rafraîchissement macro SHALL obtenir chaque série FRED par le fichier CSV public de la série, sans clé d'API, une seule fois par rafraîchissement même si plusieurs indicateurs l'utilisent. Les requêtes sont envoyées l'une après l'autre, avec au moins une seconde entre deux requêtes. Chacune est retentée avec un délai croissant en cas d'erreur réseau, de limitation de débit ou d'erreur serveur.

#### Scenario: Requêtes FRED espacées
- **WHEN** les 26 séries FRED sont rafraîchies
- **THEN** 26 requêtes sont envoyées, une seule à la fois, espacées d'au moins une seconde

#### Scenario: Série partagée
- **WHEN** M2 sert à l'indicateur « M2 sur 1 an » et à S&P 500 / M2
- **THEN** le CSV de M2 n'est demandé qu'une fois

### Requirement: Fraîcheur des données macro
Les données macro SHALL être périmées quand leur dernier rafraîchissement remonte à plus de 24 heures, ou quand il n'y en a jamais eu. Une requête sur des données périmées lance un rafraîchissement en arrière-plan et répond aussitôt avec le cache, accompagné de `refreshing` = `true`. Un seul rafraîchissement macro s'exécute à la fois, et chaque série est visible dès qu'elle est récupérée.

#### Scenario: Premier appel
- **WHEN** les données macro n'ont jamais été rafraîchies et qu'un client appelle `GET /api/macro`
- **THEN** la réponse arrive aussitôt, avec les 49 séries, sans valeurs, au statut `unavailable`, et `refreshing` = `true`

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
L'API SHALL exposer `GET /api/macro`, qui renvoie `{ lastRefreshedAt, refreshing, valuation, markets, economy }`. `valuation`, `markets` et `economy` listent leurs groupes dans l'ordre de l'onglet, chacun avec son identifiant, son libellé et ses séries. Chaque série porte son identifiant, son libellé, sa source, son unité, ses valeurs, son historique, `dataStatus` et `asOf`.

#### Scenario: Réponse complète
- **WHEN** un client appelle `GET /api/macro` avec des données fraîches
- **THEN** la réponse contient 1 groupe de valorisation de 5 indicateurs, 5 groupes de marché totalisant 30 séries, et 4 groupes économiques totalisant 14 indicateurs, chacun au statut `ok`

### Requirement: Rafraîchissement manuel
La commande `python -m app.cli refresh macro` SHALL rafraîchir immédiatement les données macro, quelle que soit leur fraîcheur, et afficher le nombre de séries réussies et en échec.

#### Scenario: Commande manuelle
- **WHEN** l'utilisateur lance `python -m app.cli refresh macro` et que toutes les séries sont récupérées
- **THEN** la commande affiche « macro : 49 séries réussies, 0 en échec » et se termine avec le code 0

### Requirement: Séries sans données
Une série au statut `unavailable` SHALL afficher « — » à la place de chaque valeur de sa carte, sans courbe ni jauge ni ton. Pendant un rafraîchissement, les valeurs, la courbe et la jauge de sa carte s'affichent en chargement. Une série au statut `stale` affiche ses valeurs précédentes, avec leur date.

#### Scenario: Premier chargement
- **WHEN** l'onglet Macro est ouvert pendant le premier rafraîchissement, et que seules les séries Yahoo sont déjà récupérées
- **THEN** la courbe des taux trace les maturités à 3 mois, 5, 10 et 30 ans, sans point à 2 ans, et les cartes du CAPE et de l'écart high yield affichent des valeurs en chargement

#### Scenario: Série indisponible hors rafraîchissement
- **WHEN** l'écart high yield est au statut `unavailable` et qu'aucun rafraîchissement n'est en cours
- **THEN** sa carte affiche « — » pour son niveau, sa variation sur 1 jour et sa variation sur 1 an, sans courbe

### Requirement: Mise à jour pendant un rafraîchissement
Tant que `refreshing` vaut `true`, l'onglet Macro SHALL interroger de nouveau `GET /api/macro` toutes les 2,5 s, et cesse dès que `refreshing` vaut `false` ou que l'utilisateur quitte l'onglet.

#### Scenario: Fin du rafraîchissement
- **WHEN** l'onglet Macro est affiché pendant un rafraîchissement, puis que `refreshing` passe à `false`
- **THEN** l'onglet affiche les dernières valeurs et n'interroge plus l'API

### Requirement: Mention des sources
L'onglet Macro SHALL afficher sous ses cartes la mention « Sources : Yahoo Finance, FRED (Réserve fédérale de Saint-Louis) et Robert Shiller (shillerdata.com). Données de clôture, rafraîchies une fois par jour. »

#### Scenario: Pied de l'onglet
- **WHEN** l'onglet Macro est affiché
- **THEN** la mention des sources apparaît sous les cartes

### Requirement: Tableau de bord de l'onglet Macro
L'onglet Macro SHALL afficher quatre cartes, sur une grille qui occupe la hauteur de l'écran, dans cet ordre : CAPE de Shiller, Q de Tobin, courbe des taux américains et écart high yield US. Il n'affiche aucune autre série des données macro, ni titre de section ou de groupe, et aucune série en ligne de tableau. Les autres séries restent servies par l'API.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/macro` avec des données fraîches
- **THEN** l'onglet affiche les quatre cartes dans l'ordre, puis la mention des sources, et rien d'autre : pas de bouton « Interpréter le régime macro »

#### Scenario: Écran de bureau
- **WHEN** l'onglet est affiché sur un écran de 1 440 × 900 px
- **THEN** les quatre cartes tiennent sur l'écran, sans défilement : le CAPE et le Q de Tobin côte à côte sur la première rangée, la courbe des taux et l'écart high yield côte à côte sur la seconde, à parts égales

#### Scenario: Séries retirées de l'onglet
- **WHEN** l'utilisateur ouvre `/macro`, et qu'un client lit `GET /api/macro`
- **THEN** l'onglet n'a aucune carte pour l'indicateur de Buffett, S&P 500 / M2 ou le VIX, et l'API sert toujours ces trois séries

### Requirement: Indicateurs de valorisation
Les données macro SHALL comprendre cinq indicateurs de valorisation du marché américain, dans cet ordre : CAPE de Shiller (mensuel), Excess CAPE Yield (mensuel, en %), indicateur de Buffett (trimestriel, en %), Q de Tobin (trimestriel) et S&P 500 / M2 (mensuel). Le CAPE et l'Excess CAPE Yield sont lus tels quels dans le fichier de Robert Shiller : cours rapporté à la moyenne des bénéfices réels sur 10 ans, et inverse du CAPE diminué du taux réel à 10 ans.

#### Scenario: Ordre des indicateurs
- **WHEN** un client lit `valuation` dans `GET /api/macro`
- **THEN** ses indicateurs sont, dans l'ordre, CAPE de Shiller, Excess CAPE Yield, Indicateur de Buffett, Q de Tobin et S&P 500 / M2

### Requirement: Rapports de valorisation
Les rapports SHALL être calculés sur les périodes où leurs deux termes sont connus :
- Buffett : actions des sociétés non financières (FRED `NCBEILQ027S`, millions de dollars) / PIB nominal (FRED `GDP`, milliards de dollars), en % ;
- Tobin : les mêmes actions / actif net de ces sociétés (FRED `TNWMVBSNNCB`) ;
- S&P 500 / M2 : cours mensuel moyen (fichier de Shiller) / M2 (FRED `M2SL`, milliards de dollars).

#### Scenario: Indicateur de Buffett
- **WHEN** les actions des sociétés non financières valent 83 050 847 millions de dollars au 2e trimestre 2026 et le PIB 32 900 milliards de dollars au même trimestre
- **THEN** l'indicateur de Buffett du 2e trimestre 2026 vaut 252,4 %

#### Scenario: PIB plus récent que les actions
- **WHEN** le PIB est connu jusqu'au 3e trimestre 2026 et les actions jusqu'au 2e
- **THEN** la dernière valeur de l'indicateur de Buffett est celle du 2e trimestre 2026

### Requirement: Centile et médiane historiques
Chaque indicateur de valorisation SHALL porter tout son historique, depuis sa première période connue, sa médiane sur cet historique, ses quartiles et déciles extrêmes (exigence « Quartiles et déciles extrêmes des indicateurs de valorisation ») et le centile de sa dernière valeur : la part, en %, arrondie à l'unité, des valeurs antérieures strictement inférieures à la dernière. La carte indique la première année de l'historique.

#### Scenario: CAPE très élevé
- **WHEN** le CAPE de novembre 2026 vaut 39,4 et que 97 % des valeurs mensuelles depuis janvier 1881 lui sont inférieures
- **THEN** la carte affiche « 39,4 », « nov 26 », le centile « 97e centile depuis 1881 » et la médiane historique en repère sur sa courbe

#### Scenario: Plus haut historique
- **WHEN** la dernière valeur dépasse toutes les valeurs antérieures
- **THEN** son centile vaut 100

### Requirement: Estimation à date de Buffett et de Tobin
L'indicateur de Buffett et le Q de Tobin SHALL porter, en plus de leur dernière valeur officielle, une estimation à date : la valeur officielle multipliée par le rapport entre la dernière clôture du S&P 500 et sa dernière clôture au plus tard à la fin du trimestre de cette valeur. L'estimation est datée de la clôture du S&P 500 utilisée, et servie par l'API pour le Terminal ; l'onglet Macro ne l'affiche pas. Sans clôture du S&P 500 à l'une des deux dates, il n'y a pas d'estimation.

#### Scenario: Marché en hausse depuis la fin du trimestre
- **WHEN** l'indicateur de Buffett vaut 252,4 % au 2e trimestre 2026, le S&P 500 clôturait à 6 900 le 30/06/2026 et à 7 344,73 le 30/11/2026
- **THEN** son `estimate` dans `GET /api/macro` vaut environ 268,7 %, daté du 30/11/2026

#### Scenario: S&P 500 indisponible
- **WHEN** le S&P 500 est au statut `unavailable`
- **THEN** l'indicateur de Buffett porte sa valeur officielle, et `estimate` = `null`

### Requirement: Ton des cartes macro
La carte du CAPE et celle de l'écart high yield SHALL porter un ton, sur cinq crans (très favorable, favorable, neutre, défavorable, très défavorable), qui colore son chiffre, sa courbe et un liseré en haut de la carte. Les tons favorables et défavorables prennent les couleurs de connotation de DESIGN.md ; le neutre prend le bleu d'identité. Une carte sans valeur n'a pas de ton.

#### Scenario: Valorisation très chère
- **WHEN** le CAPE est au 98e centile
- **THEN** son chiffre, sa courbe et son liseré sont au ton très défavorable

#### Scenario: Marché calme
- **WHEN** l'écart high yield vaut 348 pb
- **THEN** la carte de l'écart high yield est au ton favorable

### Requirement: Indicateur de valorisation dans l'API
Chaque indicateur de `valuation` SHALL porter, en plus des champs communs, sa fréquence, sa période, sa médiane, ses seuils `decile1`, `quartile1`, `quartile3` et `decile9`, son centile, la première période de son historique et son estimation à date : `{ value, date }`, ou `null`. Sans historique, les seuils valent `null`.

#### Scenario: CAPE sans estimation
- **WHEN** un client lit le CAPE dans `valuation`
- **THEN** il porte `frequency` = `monthly`, sa médiane, ses seuils `decile1`, `quartile1`, `quartile3` et `decile9`, son centile, `since` en janvier 1881 et `estimate` = `null`

### Requirement: Récupération auprès de Robert Shiller
Le rafraîchissement macro SHALL obtenir le fichier de Robert Shiller en deux requêtes : la page d'accueil de shillerdata.com, qui donne le lien du fichier `ie_data.xls`, puis ce fichier. Chacune est retentée avec un délai croissant en cas d'erreur réseau, de limitation de débit ou d'erreur serveur. Les valeurs « NA » ou vides sont ignorées. Une page sans lien, ou un fichier sans date, cours, CAPE ou Excess CAPE Yield, ne fait échouer que les indicateurs qui en dépendent.

#### Scenario: Fichier mis à jour
- **WHEN** le fichier de Shiller est publié sous une nouvelle adresse
- **THEN** le rafraîchissement suivant le trouve par la page d'accueil et récupère le CAPE du dernier mois publié

#### Scenario: Format inattendu
- **WHEN** le fichier ne contient plus de colonne CAPE
- **THEN** le CAPE, l'Excess CAPE Yield et S&P 500 / M2 gardent leurs valeurs précédentes au statut `stale`, et les autres séries sont rafraîchies

### Requirement: Indicateurs hebdomadaires
Un indicateur hebdomadaire SHALL avoir pour période la date de sa dernière observation, pour valeur précédente l'observation précédente, et pour valeur d'il y a un an la dernière observation datée au plus tard 52 semaines avant (même jour de la semaine). Sa courbe porte ses observations des 2 dernières années.

#### Scenario: NFCI
- **WHEN** le NFCI vaut −0,407 au 27/11/2026, −0,421 au 20/11/2026 et −0,520 au 28/11/2025
- **THEN** l'indicateur affiche −0,41 pour le « 27 nov 26 », un écart de +0,01 face à −0,42 et −0,52 il y a un an

### Requirement: Liquidité nette de la Fed
La liquidité nette de la Fed SHALL valoir, à chaque date du bilan hebdomadaire de la Fed (FRED `WALCL`, millions de dollars) : le bilan, moins le compte général du Trésor à la même date (FRED `WTREGEN`, millions de dollars), moins l'encours de reverse repo de la dernière observation au plus tard à cette date (FRED `RRPONTSYD`, milliards de dollars). Elle est exprimée en milliards de dollars, et son écart aussi.

#### Scenario: Calcul hebdomadaire
- **WHEN** le 02/12/2026, le bilan vaut 6 737 773 millions, le compte du Trésor 962 700 millions, et le reverse repo 0,94 milliard au 02/12/2026
- **THEN** la liquidité nette du 02/12/2026 vaut 5 774,1 milliards de dollars

### Requirement: Courbe des taux américains
La carte « Courbe des taux américains » SHALL tracer, sur toute sa surface, la courbe des taux à 3 mois, 2, 5, 10 et 30 ans, avec les maturités en abscisse dans cet ordre. Il trace trois courbes : aujourd'hui (le niveau de chaque taux), il y a 1 mois et il y a 1 an. Le niveau passé d'un taux est son niveau actuel diminué de sa variation sur la période, convertie de pb en %. Une maturité sans niveau ou sans variation n'a pas de point sur la courbe concernée.

#### Scenario: Taux à 10 ans il y a un an
- **WHEN** le taux à 10 ans vaut 4,92 % et sa variation sur 1 an vaut +91 pb
- **THEN** la courbe d'il y a 1 an place le 10 ans à 4,01 %, et celle d'aujourd'hui à 4,92 %

#### Scenario: Variation inconnue
- **WHEN** la variation sur 1 mois du taux à 30 ans vaut `null`
- **THEN** la courbe d'il y a 1 mois n'a pas de point à 30 ans, et les deux autres courbes en ont un

### Requirement: Lecture de la courbe des taux
La courbe des taux SHALL nommer ses courbes par une légende, aux couleurs d'identité (bleu, violet, orange), celle d'il y a 1 an en tirets. Au survol, ou au clavier avec les flèches, Début et Fin, elle se cale sur la maturité la plus proche et affiche une infobulle qui la nomme, avec la valeur de chaque courbe ; Échap la ferme. Elle propose aussi « Voir les données », qui déplie le tableau de ses valeurs et devient « Masquer les données ».

#### Scenario: Données de la courbe des taux
- **WHEN** l'utilisateur clique sur « Voir les données » sous la courbe des taux
- **THEN** un tableau s'affiche, une ligne par maturité, avec les colonnes Aujourd'hui, Il y a 1 mois et Il y a 1 an, et le bouton devient « Masquer les données »

#### Scenario: Navigation au clavier
- **WHEN** la courbe des taux a le focus et que l'utilisateur appuie sur la flèche gauche
- **THEN** le réticule passe du 30 ans au 10 ans, et l'infobulle affiche « 10 ans » puis la valeur de chaque courbe

### Requirement: Infobulles des cartes macro
Chaque carte de série de l'onglet Macro SHALL porter, sur son libellé, une infobulle atteignable au clavier, qui explique pourquoi les analystes suivent la série, comment elle est calculée et quelle est sa source. L'infobulle du CAPE SHALL aussi expliquer ses quartiles et ses déciles extrêmes.

#### Scenario: Infobulle du CAPE
- **WHEN** l'utilisateur survole ou focalise le libellé du CAPE de Shiller
- **THEN** l'infobulle explique que le CAPE lisse le cycle des bénéfices sur 10 ans, comment il est calculé, que la source est Robert Shiller, et que les quartiles et les déciles D1 et D9 sont calculés sur tout l'historique depuis 1881

### Requirement: Crans du ton du CAPE et de l'écart high yield
Les crans favorable, neutre, défavorable et très défavorable SHALL commencer : pour la valorisation, aux centiles 10, 25, 75 et 90 (plus haut = plus cher) ; pour l'écart high yield, à 250, 350, 500 et 700 pb. En dessous du premier seuil, le ton est très favorable.

#### Scenario: Seuils de l'écart high yield
- **WHEN** l'écart high yield vaut 240, 300, 400, 600 puis 800 pb
- **THEN** sa carte est au ton très favorable, favorable, neutre, défavorable puis très défavorable

### Requirement: Carte de l'écart high yield
La carte de l'écart high yield SHALL afficher le libellé de la série avec son infobulle, son niveau en chiffre clé et sa variation sur 1 jour à côté, sa courbe sur 1 an, puis sa variation sur 1 an, précédée de « 1 an ». La date du niveau n'est affichée que pour une série au statut `stale`. Formats et unités sont ceux des exigences existantes ; le ton suit l'exigence « Ton des cartes macro ».

#### Scenario: Carte de l'écart high yield
- **WHEN** l'écart high yield vaut 3,48 points de pourcentage, a baissé de 3 pb sur un jour et monté de 40 pb sur un an
- **THEN** sa carte affiche « 348 pb », « −3 pb », sa courbe sur 1 an et « 1 an +40 pb », sans date

### Requirement: Variations sans couleur de l'écart high yield
Les variations de l'écart high yield SHALL rester sans couleur de hausse ni de baisse : leur hausse n'est ni bonne ni mauvaise en soi. Elles gardent leur signe. Le niveau de la série, lui, porte le ton de sa carte.

#### Scenario: Hausse de l'écart high yield
- **WHEN** l'écart high yield monte de 12 pb sur un jour
- **THEN** sa variation s'affiche « +12 pb », sans couleur de hausse ni de baisse

### Requirement: Carte du CAPE
La carte du CAPE SHALL afficher le libellé avec son infobulle, la dernière valeur en chiffre clé avec sa période, une jauge de 0 à 100 qui place le centile sur un dégradé du vert (bon marché) au rouge (cher), le centile avec la première année de l'historique, sa position dans les quartiles, et la courbe de tout l'historique avec les repères de ses seuils. Son ton suit l'exigence « Ton des cartes macro ».

#### Scenario: Carte du CAPE
- **WHEN** le CAPE vaut 39,4 en novembre 2026, au 97e centile depuis 1881, avec une médiane de 16,0
- **THEN** sa carte affiche « 39,4 » avec une décimale, « nov 26 », « 97e centile depuis 1881 », « 4e quartile · décile supérieur » et sa courbe depuis 1881 avec la médiane en tirets, au ton très défavorable, sans ligne d'estimation

### Requirement: Quartiles et déciles extrêmes des indicateurs de valorisation
Chaque indicateur de valorisation SHALL porter le premier décile (D1), le premier quartile (Q1), le troisième quartile (Q3) et le neuvième décile (D9) de tout son historique, dernière valeur comprise, par interpolation linéaire entre les valeurs triées, comme la médiane.

#### Scenario: Seuils d'un historique simple
- **WHEN** l'historique d'un indicateur compte les onze valeurs 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 et 20
- **THEN** D1 vaut 11, Q1 vaut 12,5, la médiane 15, Q3 vaut 17,5 et D9 vaut 19

### Requirement: Position de la dernière valeur dans les quartiles
La position de la dernière valeur SHALL être son quartile : « 1er quartile » sous Q1, « 2e quartile » de Q1 inclus à la médiane exclue, « 3e quartile » de la médiane incluse à Q3 exclu, « 4e quartile » à partir de Q3. S'y ajoute « décile supérieur » à partir de D9 ou « décile inférieur » à D1 ou en dessous, après un point médian.

#### Scenario: CAPE très élevé
- **WHEN** le CAPE vaut 39,4 et que D9 vaut 27,0
- **THEN** sa position est « 4e quartile · décile supérieur »

#### Scenario: CAPE proche de la médiane
- **WHEN** le CAPE vaut 17,0, avec Q1 à 11,8, une médiane de 16,0 et Q3 à 20,4
- **THEN** sa position est « 3e quartile », sans mention de décile

### Requirement: Repères des seuils sur la courbe du CAPE
La courbe du CAPE SHALL porter en repères horizontaux D1, Q1, la médiane, Q3 et D9, chacun avec son libellé et sa valeur à une décimale, et des zones ombrées entre ces repères, pour que le quartile de chaque période se lise sur la courbe.

#### Scenario: Repères des seuils
- **WHEN** la carte du CAPE est affichée avec D1 à 9,6, Q1 à 11,8, une médiane de 16,0, Q3 à 20,4 et D9 à 27,0
- **THEN** la courbe porte cinq repères horizontaux libellés « D1 9,6 », « Q1 11,8 », « Médiane 16,0 », « Q3 20,4 » et « D9 27,0 », avec des zones ombrées entre eux

### Requirement: Échelle de temps des cartes de valorisation
Sous la courbe de chaque carte de valorisation, l'onglet SHALL afficher les années, au pas de 1, 2, 5, 10, 20, 25 ou 50 ans qui en garde sept au plus, chacune placée au point de sa date sur la courbe.

#### Scenario: Échelle de temps du CAPE
- **WHEN** la carte du CAPE affiche son historique mensuel depuis 1881
- **THEN** la courbe porte en dessous 1900, 1925, 1950, 1975, 2000 et 2025, chacune sous le point de sa date
