# terminal-specialists Specification

## Purpose

Définit les agents spécialistes du Terminal (Market Strategist, Financial Analyst, Technical Analyst) : leur identité, le profil qui permet à l'orchestrateur de les appeler, leur routine d'analyse, les faits déterministes qu'ils reçoivent et les cartes qui en rendent compte.

## Requirements

### Requirement: Registre des spécialistes
Le Terminal SHALL disposer de quatre spécialistes : `market_strategist`, `financial_analyst`, `technical_analyst` et `structurer`. Les trois premiers sont activés quand System One juge leur profil pertinent (seuil 0,55), le Structureur par l'intention `structuring` seulement. Ils travaillent en parallèle ; l'échec de l'un n'interrompt pas les autres. Sans spécialiste activé : Market Strategist pour `macro` et `news`, Technical Analyst pour `technical_analysis`, Financial Analyst sinon.

#### Scenario: Trois angles sur une valeur
- **WHEN** l'utilisateur demande « Que penses-tu d'ASML : contexte semi-conducteurs, valorisation et graphique ? »
- **THEN** les trois spécialistes sont lancés en parallèle et chacun produit sa carte d'opinion

#### Scenario: Aucun spécialiste au-dessus du seuil
- **WHEN** le moteur ne note aucun profil au-dessus de 0,55 pour une demande d'intention `technical_analysis`
- **THEN** seul le Technical Analyst est lancé

#### Scenario: Échec d'un spécialiste
- **WHEN** le Technical Analyst échoue pendant un tour qui lance aussi le Financial Analyst
- **THEN** le flux émet `agent_completed` en échec pour le Technical Analyst, et la carte du Financial Analyst est affichée

#### Scenario: Structureur hors structuration
- **WHEN** l'intention du tour est `basket`
- **THEN** le Structureur n'est pas lancé

### Requirement: Identité et profil du Market Strategist
Le Market Strategist SHALL être un stratégiste actions à vision descendante : il part du régime macroéconomique et de l'appétit pour le risque pour arriver aux régions, aux secteurs, puis aux valeurs. Son profil de routage SHALL le faire appeler pour une question de contexte de marché, de régime macro, de taux, de banques centrales, de rotation entre régions ou secteurs, d'allocation, ou d'effet du marché sur des valeurs ou un panier.

#### Scenario: Question d'allocation
- **WHEN** l'utilisateur demande « Faut-il privilégier l'Europe ou les US en ce moment, et quels secteurs ? »
- **THEN** le Market Strategist est activé

#### Scenario: Question purement comptable
- **WHEN** l'utilisateur demande « Quelle est la marge opérationnelle de SAP sur 4 ans ? »
- **THEN** le Market Strategist n'est pas activé

### Requirement: Routine du Market Strategist
Le Market Strategist SHALL recevoir l'instantané macro, la largeur de marché et, s'il y en a, les valeurs étudiées et les actualités. Il suit cette routine : régime (croissance, inflation, taux directeurs, pente 10 ans − 2 ans) ; appétit pour le risque (VIX, spreads high yield, indices sur 1 mois) ; rotation entre marchés et secteurs ; effet sur les valeurs étudiées. Il rend une position sur les actifs risqués et des points qui nomment le régime, puis l'inclinaison la plus nette avec sa raison tirée des faits.

#### Scenario: Inclinaison motivée
- **WHEN** le Market Strategist rend son analyse
- **THEN** un de ses points nomme une cible (marché, région ou secteur) à surpondérer ou sous-pondérer, avec une raison tirée des faits

### Requirement: Identité et profil du Financial Analyst
Le Financial Analyst SHALL être un analyste financier : il juge une société sur ses comptes, sa valorisation face à ses pairs et le consensus. Son profil de routage SHALL le faire appeler pour une question de valorisation, de croissance, de marges, de bilan, de free cash flow, de consensus, d'états financiers, de comparaison de sociétés ou de sélection de valeurs sur leurs fondamentaux.

#### Scenario: Question de valorisation
- **WHEN** l'utilisateur demande « LVMH est-elle chère par rapport au secteur ? »
- **THEN** le Financial Analyst est activé

### Requirement: Routine du Financial Analyst
Le Financial Analyst SHALL recevoir les valeurs étudiées, leurs pairs, les états financiers récupérés, les actualités et, pour un screening, ses résultats. Routine : valorisation face à la médiane des pairs (P/E, P/E prévisionnel, PEG, cours / valeur comptable) ; croissance et marges ; bilan et free cash flow ; consensus et upside ; catalyseurs. Ses points donnent le verdict de valorisation face aux pairs (décote, en ligne, prime) avec sa raison, puis l'essentiel sur la croissance, le bilan ou un catalyseur.

#### Scenario: Verdict de valorisation
- **WHEN** le Financial Analyst analyse une valeur dont le P/E est très supérieur à la médiane de ses pairs
- **THEN** un point de sa carte donne la prime et cite les deux P/E tirés des faits

### Requirement: Identité et profil du Technical Analyst
Le Technical Analyst SHALL être un analyste technique, à titre expérimental, qui lit uniquement les clôtures quotidiennes. Son profil de routage SHALL le faire appeler pour une question de tendance, de graphique, de moyennes mobiles, de momentum, de surachat ou de survente, de supports et résistances, de niveaux d'entrée ou d'invalidation, ou de timing.

#### Scenario: Question de timing
- **WHEN** l'utilisateur demande « Où sont les supports de TotalEnergies, c'est le moment d'entrer ? »
- **THEN** le Technical Analyst est activé et l'intention est `technical_analysis`

### Requirement: Routine du Technical Analyst
Le Technical Analyst SHALL recevoir les indicateurs techniques des valeurs étudiées. Il suit cette routine : tendance ; position face aux moyennes mobiles et dernier croisement 50/200 ; momentum (RSI, MACD) ; supports et résistances ; extension (range 52 semaines, écart au plus haut). Ses points donnent la tendance, le niveau clé et le niveau d'invalidation, tous pris dans les faits ; avec plusieurs valeurs, une puce par valeur.

#### Scenario: Niveaux tirés des faits
- **WHEN** le Technical Analyst cite un support à 58,20 EUR pour TotalEnergies
- **THEN** 58,20 figure parmi les supports de TotalEnergies dans les faits

### Requirement: Indicateurs techniques déterministes
Un outil SHALL calculer, sur l'historique quotidien de 2 ans (récupéré à la demande) :
- les moyennes mobiles simples 20, 50 et 200 séances, l'écart du cours à chacune et le dernier croisement 50/200 (type, date) ;
- le RSI 14 (Wilder) ;
- le MACD 12/26/9 (ligne, signal, histogramme, dernier croisement) ;
- la position dans le range 52 semaines et l'écart au plus haut de la fenêtre.

Un indicateur sans assez d'historique vaut `null`.

#### Scenario: Historique trop court pour la moyenne 200
- **WHEN** une valeur ne compte que 150 séances
- **THEN** sa moyenne 200 séances, son écart à celle-ci et son croisement 50/200 valent `null`, et les autres indicateurs sont calculés

#### Scenario: Historique absent du cache
- **WHEN** le Technical Analyst est activé pour une valeur sans historique 2 ans de moins de 24 h
- **THEN** le flux émet `data_fetching` pour cet historique avant les cartes

### Requirement: Tendance et niveaux techniques
L'outil SHALL classer la tendance :
- « Haussière » si cours > moyenne 50 > moyenne 200 et que la moyenne 200 monte sur 20 séances ;
- « Baissière » si cours < moyenne 50 < moyenne 200 et qu'elle baisse ;
- « Neutre » sinon.

Les supports et les résistances SHALL être les deux pivots les plus proches sous et au-dessus du cours. Un pivot est la clôture la plus basse ou la plus haute à 5 séances de part et d'autre, sur les 126 dernières séances.

#### Scenario: Tendance haussière
- **WHEN** le cours est au-dessus de la moyenne 50, elle-même au-dessus d'une moyenne 200 croissante
- **THEN** la tendance de la valeur est « Haussière »

#### Scenario: Aucun pivot au-dessus du cours
- **WHEN** le cours est au plus haut des 126 dernières séances
- **THEN** la liste des résistances est vide et la carte affiche « — »

### Requirement: Largeur de marché
Un outil SHALL agréger l'univers en cache par marché et par secteur. Chaque groupe donne :
- le nombre de valeurs ;
- les performances médianes 1 et 3 mois ;
- la part des valeurs au-dessus de leur moyenne 200 jours ;
- le P/E prévisionnel médian et la volatilité 30 jours médiane.

Une valeur sans la donnée est exclue de cet agrégat seulement.

#### Scenario: Part au-dessus de la moyenne 200 jours
- **WHEN** 60 des 100 valeurs européennes dont l'écart à la moyenne 200 jours est connu sont au-dessus de celle-ci
- **THEN** la ligne Europe affiche 60 %

### Requirement: Cartes de faits des spécialistes
La `MarketBreadthCard` SHALL afficher une ligne par marché, puis une par secteur : les secteurs des valeurs étudiées, ou les onze secteurs s'il n'y en a aucune. La `TechnicalSnapshotCard` SHALL afficher une ligne par valeur étudiée avec tendance, écarts aux moyennes, RSI, état du MACD, supports, résistances et position 52 semaines. Les deux sont des cartes de faits avec provenance.

#### Scenario: Carte technique de deux valeurs
- **WHEN** le Technical Analyst analyse NVDA et AMD
- **THEN** la `TechnicalSnapshotCard` compte exactement deux lignes, NVDA puis AMD

### Requirement: Cartes d'opinion des spécialistes
Chaque spécialiste SHALL produire une `ThesisSynthesisCard` succincte badgée « Opinion IA · <nom> » : un titre en une phrase, une position, 3 points au plus et 1 à 2 risques, chaque puce de 15 mots au plus, accompagnés d'un seul visuel. Seule exception : au screening, le Financial Analyst donne un point par valeur retenue. La seule rubrique est « DCF », pour nommer des hypothèses de DCF refusées.

Le badge du Technical Analyst porte la mention « Expérimental ».

#### Scenario: Carte du Technical Analyst
- **WHEN** le Technical Analyst a rendu son analyse
- **THEN** sa carte affiche le badge « Opinion IA · Technical Analyst · Expérimental », 3 points au plus et 2 risques au plus, sans rubrique
