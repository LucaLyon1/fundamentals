# Spec Delta

## ADDED Requirements

### Requirement: Tableau de bord de l'onglet Macro
L'onglet Macro SHALL afficher une section « Valorisation », puis une section « Marchés », puis une section « Économie », chacune sous forme de panneaux. Chaque groupe est un panneau titré, dans l'ordre des groupes. Chaque série ou indicateur y est une tuile, dans l'ordre de son groupe. Aucune série n'est affichée en ligne de tableau.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/macro` avec des données fraîches
- **THEN** la section Valorisation affiche un panneau (Valorisation des actions) de 5 tuiles, la section Marchés cinq panneaux (Indices actions, Taux américains, Devises et crypto, Matières premières, Risque) avec 30 tuiles, puis la section Économie quatre panneaux (Croissance et emploi, Inflation, Politique monétaire, Liquidité) avec 14 tuiles

#### Scenario: Ordre des tuiles
- **WHEN** le panneau « Devises et crypto » est affiché
- **THEN** ses tuiles sont, dans l'ordre, Dollar Index, EUR/USD, GBP/USD, USD/JPY et Bitcoin

### Requirement: Indicateurs de valorisation
La section Valorisation SHALL présenter cinq indicateurs du marché américain, dans cet ordre : CAPE de Shiller (mensuel), Excess CAPE Yield (mensuel, en %), indicateur de Buffett (trimestriel, en %), Q de Tobin (trimestriel) et S&P 500 / M2 (mensuel). Le CAPE et l'Excess CAPE Yield sont lus tels quels dans le fichier de Robert Shiller : cours rapporté à la moyenne des bénéfices réels sur 10 ans, et inverse du CAPE diminué du taux réel à 10 ans.

#### Scenario: Ordre des indicateurs
- **WHEN** la section Valorisation est affichée
- **THEN** ses tuiles sont, dans l'ordre, CAPE de Shiller, Excess CAPE Yield, Indicateur de Buffett, Q de Tobin et S&P 500 / M2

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
Chaque indicateur de valorisation SHALL porter tout son historique, depuis sa première période connue, sa médiane sur cet historique et le centile de sa dernière valeur : la part, en %, arrondie à l'unité, des valeurs antérieures strictement inférieures à la dernière. La tuile indique la première année de l'historique.

#### Scenario: CAPE très élevé
- **WHEN** le CAPE de novembre 2026 vaut 39,4 et que 97 % des valeurs mensuelles depuis janvier 1881 lui sont inférieures
- **THEN** la tuile affiche « 39,4 », « nov 26 », le centile « 97e centile depuis 1881 » et la médiane historique

#### Scenario: Plus haut historique
- **WHEN** la dernière valeur dépasse toutes les valeurs antérieures
- **THEN** son centile vaut 100

### Requirement: Estimation à date de Buffett et de Tobin
L'indicateur de Buffett et le Q de Tobin SHALL porter, en plus de leur dernière valeur officielle, une estimation à date : la valeur officielle multipliée par le rapport entre la dernière clôture du S&P 500 et sa dernière clôture au plus tard à la fin du trimestre de cette valeur. L'estimation est datée de la clôture du S&P 500 utilisée et présentée comme une estimation. Sans clôture du S&P 500 à l'une des deux dates, il n'y a pas d'estimation.

#### Scenario: Marché en hausse depuis la fin du trimestre
- **WHEN** l'indicateur de Buffett vaut 252,4 % au 2e trimestre 2026, le S&P 500 clôturait à 6 900 le 30/06/2026 et à 7 344,73 le 30/11/2026
- **THEN** la tuile affiche aussi « ≈ 268,7 % au 30 nov 26 (estimation) »

#### Scenario: S&P 500 indisponible
- **WHEN** le S&P 500 est au statut `unavailable`
- **THEN** la tuile affiche la valeur officielle, sans estimation

### Requirement: Tuile d'un indicateur de valorisation
Chaque tuile de valorisation SHALL afficher le libellé avec son infobulle, la dernière valeur en chiffre clé avec sa période, l'estimation à date s'il y en a une, une jauge de 0 à 100 qui place le centile, la médiane historique et la courbe de tout l'historique, médiane en repère. Le centile, la jauge et la courbe ne portent pas de couleur de hausse ou de baisse.

#### Scenario: Formats
- **WHEN** les cinq tuiles de valorisation sont affichées
- **THEN** le CAPE a une décimale (« 39,4 »), le Q de Tobin deux (« 2,12 »), l'Excess CAPE Yield et Buffett sont en % avec une décimale (« 1,1 % », « 252,4 % »), et S&P 500 / M2 a trois décimales (« 0,324 »)

#### Scenario: Tuile du Q de Tobin
- **WHEN** le Q de Tobin vaut 2,12 au 2e trimestre 2026, au 99e centile depuis 1945, avec une médiane de 0,71
- **THEN** sa tuile affiche « 2,12 », « T2 26 », « 99e centile depuis 1945 », « Médiane 0,71 » et sa courbe depuis 1945, sans couleur

### Requirement: Indicateur de valorisation dans l'API
Chaque indicateur de `valuation` SHALL porter, en plus des champs communs, sa fréquence, sa période, sa médiane, son centile, la première période de son historique et son estimation à date : `{ value, date }`, ou `null`.

#### Scenario: CAPE sans estimation
- **WHEN** un client lit le CAPE dans `valuation`
- **THEN** il porte `frequency` = `monthly`, sa médiane, son centile, `since` en janvier 1881 et `estimate` = `null`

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
Le panneau « Taux américains » SHALL tracer la courbe des taux à 3 mois, 2, 5, 10 et 30 ans, avec les maturités en abscisse dans cet ordre. Il trace trois courbes : aujourd'hui (le niveau de chaque taux), il y a 1 mois et il y a 1 an. Le niveau passé d'un taux est son niveau actuel diminué de sa variation sur la période, convertie de pb en %. Une maturité sans niveau ou sans variation n'a pas de point sur la courbe concernée.

#### Scenario: Taux à 10 ans il y a un an
- **WHEN** le taux à 10 ans vaut 4,92 % et sa variation sur 1 an vaut +91 pb
- **THEN** la courbe d'il y a 1 an place le 10 ans à 4,01 %, et celle d'aujourd'hui à 4,92 %

#### Scenario: Variation inconnue
- **WHEN** la variation sur 1 mois du taux à 30 ans vaut `null`
- **THEN** la courbe d'il y a 1 mois n'a pas de point à 30 ans, et les deux autres courbes en ont un

### Requirement: Tuile d'une série de marché
Chaque tuile de marché SHALL afficher le libellé de la série, son niveau en chiffre clé et sa variation sur 1 jour à côté. Elle affiche aussi sa petite courbe sur 1 an, puis ses variations sur 1 semaine, 1 mois, YTD et 1 an, chacune précédée de sa période, et la date du niveau. Formats, unités et couleurs sont ceux des exigences existantes.

#### Scenario: Tuile du S&P 500
- **WHEN** le S&P 500 clôture à 7 344,73 le 30/11/2026, en hausse de 0,4 % sur un jour
- **THEN** sa tuile affiche « S&P 500 », « 7 344,73 », la variation « ▲ +0,4 % » en vert, sa courbe sur 1 an, les quatre autres variations avec leurs périodes (« 1 sem. », « 1 mois », « YTD », « 1 an ») et la date « 30 nov 26 »

#### Scenario: Tuile d'un taux
- **WHEN** le taux à 10 ans vaut 4,92 % et a baissé de 3 pb sur un jour
- **THEN** sa tuile affiche « 4,92 % » et « −3 pb », sans couleur de hausse ni de baisse

### Requirement: Tuile d'un indicateur économique
Chaque tuile économique SHALL afficher le libellé et la zone de l'indicateur, sa dernière valeur en chiffre clé avec sa période, l'écart avec la publication précédente et la valeur précédente, la valeur d'il y a un an et sa petite courbe sur 2 ans. Les formats sont ceux des exigences existantes.

#### Scenario: Tuile du chômage
- **WHEN** le chômage américain vaut 4,1 % en octobre 2026, 4,2 % en septembre 2026 et 4,0 % en octobre 2025
- **THEN** sa tuile affiche « Taux de chômage », « États-Unis », « 4,1 % », « oct 26 », l'écart « −0,1 pt » face à 4,2 %, « 4,0 % » il y a un an, et sa courbe sur 2 ans

#### Scenario: Tuile d'un taux directeur
- **WHEN** la borne haute des Fed funds est passée de 4,25 % à 4,00 % le 29/10/2026
- **THEN** sa tuile affiche « 4,00 % », « depuis le 29 oct 26 » et l'écart « −25 pb » face à 4,25 %

#### Scenario: Tuile de la liquidité nette
- **WHEN** la liquidité nette vaut 5 774,1 milliards de dollars au 02/12/2026 et 5 750,0 au 25/11/2026
- **THEN** sa tuile affiche « 5 774 Md$ », « 2 déc 26 » et l'écart « +24 Md$ »

### Requirement: Graphique de l'inflation
Le panneau « Inflation » SHALL tracer, sur une même échelle, l'historique sur 2 ans des quatre indicateurs d'inflation (CPI, CPI sous-jacent, PCE sous-jacent, HICP), une courbe par indicateur, avec une ligne de repère à 2 %, libellée « Cible 2 % ». Un indicateur sans historique n'est pas tracé, et le graphique le signale.

#### Scenario: Quatre courbes et la cible
- **WHEN** le panneau Inflation est affiché avec des données fraîches
- **THEN** il trace quatre courbes mensuelles sur 2 ans, nommées par une légende, et une ligne de repère à 2 %

#### Scenario: HICP indisponible
- **WHEN** le HICP est au statut `unavailable`
- **THEN** le graphique trace trois courbes et indique « Non représenté : HICP »

### Requirement: Graphique des taux directeurs
Le panneau « Politique monétaire » SHALL tracer, sur une même échelle, l'historique sur 2 ans du taux des Fed funds et du taux de dépôt de la BCE, en marches : chaque niveau reste horizontal jusqu'au changement suivant.

#### Scenario: Baisse de la Fed
- **WHEN** la borne haute des Fed funds est passée de 4,25 % à 4,00 % en octobre 2026
- **THEN** la courbe des Fed funds reste à 4,25 % jusqu'à septembre 2026, puis descend verticalement à 4,00 %

### Requirement: Lecture des graphiques macro
Chaque graphique de l'onglet Macro SHALL nommer ses courbes par une légende. Au survol, ou au clavier avec les flèches, il se cale sur la date ou la maturité la plus proche et affiche une infobulle qui la nomme, avec la valeur de chaque courbe. Il propose aussi « Voir les données », qui déplie le tableau de ses valeurs et devient « Masquer les données ». Les courbes ne portent pas de couleur de hausse ou de baisse.

#### Scenario: Données de la courbe des taux
- **WHEN** l'utilisateur clique sur « Voir les données » sous la courbe des taux
- **THEN** un tableau s'affiche, une ligne par maturité, avec les colonnes Aujourd'hui, Il y a 1 mois et Il y a 1 an, et le bouton devient « Masquer les données »

#### Scenario: Infobulle d'une date
- **WHEN** l'utilisateur survole le graphique de l'inflation à hauteur d'octobre 2026, où le CPI vaut 3,7 %
- **THEN** l'infobulle affiche « oct 26 », puis « CPI 3,7 % » et la valeur des trois autres indicateurs à cette date

#### Scenario: Navigation au clavier
- **WHEN** le graphique de l'inflation a le focus et que l'utilisateur appuie sur la flèche gauche
- **THEN** le réticule passe au mois précédent, et l'infobulle en affiche les valeurs

## MODIFIED Requirements

### Requirement: Séries de marché
L'onglet Macro SHALL présenter 30 séries de marché en cinq groupes, dans cet ordre : « Indices actions », « Taux américains », « Devises et crypto », « Matières premières » et « Risque ». Dans chaque groupe, les séries suivent l'ordre fixé par les scénarios ci-dessous. Chaque série porte sa source : Yahoo Finance ou FRED (Réserve fédérale de Saint-Louis).

#### Scenario: Indices actions
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Indices actions » liste S&P 500, Nasdaq 100, Euro Stoxx 50, CAC 40, DAX, FTSE 100 et Nikkei 225, tous de source Yahoo Finance

#### Scenario: Taux américains
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Taux américains » liste les taux à 3 mois, 2 ans, 5 ans, 10 ans et 30 ans, la pente 10 ans – 2 ans, la pente 10 ans – 3 mois, le taux réel à 10 ans (TIPS) et le point mort d'inflation à 10 ans ; le taux à 2 ans, les deux pentes, le taux réel et le point mort viennent de FRED, les autres de Yahoo Finance

#### Scenario: Devises et crypto
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Devises et crypto » liste Dollar Index, EUR/USD, GBP/USD, USD/JPY et Bitcoin (en dollars), tous de source Yahoo Finance

#### Scenario: Matières premières
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Matières premières » liste pétrole WTI, pétrole Brent, gaz naturel, or, argent et cuivre, tous de source Yahoo Finance (contrats à terme de première échéance)

#### Scenario: Risque
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Risque » liste le VIX, de source Yahoo Finance, puis l'écart de crédit high yield américain et l'écart de crédit investment grade américain, de source FRED

### Requirement: Indicateurs économiques
L'onglet Macro SHALL présenter 14 indicateurs économiques de source FRED, en quatre groupes, dans cet ordre : « Croissance et emploi », « Inflation », « Politique monétaire » et « Liquidité ». Chaque indicateur porte sa zone : États-Unis ou zone euro.

#### Scenario: Croissance et emploi
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Croissance et emploi » liste, pour les États-Unis : PIB réel (trimestriel, en rythme annualisé), créations d'emplois non agricoles (mensuelles), taux de chômage, règle de Sahm (mensuelle, en temps réel) et confiance des consommateurs de l'université du Michigan

#### Scenario: Inflation
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Inflation » liste CPI, CPI sous-jacent et PCE sous-jacent pour les États-Unis, puis HICP pour la zone euro, chacun en glissement sur 1 an

#### Scenario: Politique monétaire
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Politique monétaire » liste le taux des Fed funds (borne haute de la fourchette cible), pour les États-Unis, puis le taux de la facilité de dépôt de la BCE, pour la zone euro

#### Scenario: Liquidité
- **WHEN** l'onglet Macro est affiché
- **THEN** le groupe « Liquidité » liste, pour les États-Unis : la liquidité nette de la Fed (hebdomadaire), M2 en glissement sur 1 an (mensuel) et l'indice des conditions financières de la Fed de Chicago, NFCI (hebdomadaire)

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

### Requirement: Courbes
Chaque série de marché SHALL porter son historique sur 1 an, jusqu'à son dernier niveau. Chaque indicateur économique porte ses valeurs calculées sur les 2 dernières années (24 mois, 8 trimestres, les observations hebdomadaires de 2 ans, ou le niveau de fin de mois pour un taux directeur). Chaque indicateur de valorisation porte tout son historique. L'onglet trace chaque historique en une petite courbe, sans axe.

#### Scenario: Courbe du chômage
- **WHEN** le chômage américain est connu jusqu'en octobre 2026
- **THEN** sa courbe trace les 24 valeurs mensuelles de novembre 2024 à octobre 2026

#### Scenario: Courbe du CAPE
- **WHEN** le CAPE est connu de janvier 1881 à novembre 2026
- **THEN** sa courbe trace toutes les valeurs mensuelles de cette période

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
Une série au statut `unavailable` SHALL afficher « — » à la place de chaque valeur de sa tuile, sans courbe ni jauge. Pendant un rafraîchissement, les valeurs, la courbe et la jauge de sa tuile s'affichent en chargement. Une série au statut `stale` affiche ses valeurs précédentes, avec leur date.

#### Scenario: Premier chargement
- **WHEN** l'onglet Macro est ouvert pendant le premier rafraîchissement, et que seules les séries Yahoo sont déjà récupérées
- **THEN** les tuiles des séries Yahoo affichent leurs valeurs, et celles des séries FRED et Shiller des valeurs en chargement

#### Scenario: Série indisponible hors rafraîchissement
- **WHEN** le CPI est au statut `unavailable` et qu'aucun rafraîchissement n'est en cours
- **THEN** sa tuile affiche « — » pour sa valeur, sa période, son écart et sa valeur d'il y a un an, sans courbe

### Requirement: Mention des sources
L'onglet Macro SHALL afficher sous son dernier panneau la mention « Sources : Yahoo Finance, FRED (Réserve fédérale de Saint-Louis) et Robert Shiller (shillerdata.com). Données de clôture, rafraîchies une fois par jour. »

#### Scenario: Pied de l'onglet
- **WHEN** l'onglet Macro est affiché
- **THEN** la mention des sources apparaît sous le dernier panneau

## REMOVED Requirements

### Requirement: Tableaux de l'onglet Macro
**Reason**: Les deux tableaux sont remplacés par un tableau de bord en panneaux et en tuiles, plus lisible d'un coup d'œil.
**Migration**: Voir les exigences « Tableau de bord de l'onglet Macro », « Tuile d'une série de marché », « Tuile d'un indicateur économique » et « Tuile d'un indicateur de valorisation ». Les tuiles reprennent toutes les valeurs des anciennes colonnes.
