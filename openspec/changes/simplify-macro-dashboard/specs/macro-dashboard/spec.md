# Spec Delta

## ADDED Requirements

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
La carte du CAPE SHALL afficher le libellé avec son infobulle, la dernière valeur en chiffre clé avec sa période, une jauge de 0 à 100 qui place le centile sur un dégradé du vert (bon marché) au rouge (cher), le centile avec la première année de l'historique, et la courbe de tout l'historique, médiane en repère. Son ton suit l'exigence « Ton des cartes macro ».

#### Scenario: Carte du CAPE
- **WHEN** le CAPE vaut 39,4 en novembre 2026, au 97e centile depuis 1881, avec une médiane de 16,0
- **THEN** sa carte affiche « 39,4 » avec une décimale, « nov 26 », « 97e centile depuis 1881 » et sa courbe depuis 1881 avec la médiane en tirets, au ton très défavorable, sans ligne d'estimation

## MODIFIED Requirements

### Requirement: Tableau de bord de l'onglet Macro
L'onglet Macro SHALL afficher trois cartes, sur une grille qui occupe la hauteur de l'écran, dans cet ordre : CAPE de Shiller, courbe des taux américains et écart high yield US. Il n'affiche aucune autre série des données macro, ni titre de section ou de groupe, et aucune série en ligne de tableau. Les autres séries restent servies par l'API, pour le Terminal.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/macro` avec des données fraîches
- **THEN** l'onglet affiche les trois cartes dans l'ordre, puis la mention des sources, et rien d'autre que le bouton « Interpréter le régime macro »

#### Scenario: Écran de bureau
- **WHEN** l'onglet est affiché sur un écran de 1 440 × 900 px
- **THEN** les trois cartes tiennent sur l'écran, sans défilement : le CAPE sur toute la largeur de la première rangée, la courbe des taux et l'écart high yield côte à côte, à parts égales, sur la seconde

#### Scenario: Séries retirées de l'onglet
- **WHEN** l'utilisateur ouvre `/macro`, et qu'un client lit `GET /api/macro`
- **THEN** l'onglet n'a aucune carte pour l'indicateur de Buffett, le Q de Tobin, S&P 500 / M2 ou le VIX, et l'API sert toujours ces quatre séries

### Requirement: Ton des cartes macro
La carte du CAPE et celle de l'écart high yield SHALL porter un ton, sur cinq crans (très favorable, favorable, neutre, défavorable, très défavorable), qui colore son chiffre, sa courbe et un liseré en haut de la carte. Les tons favorables et défavorables prennent les couleurs de connotation de DESIGN.md ; le neutre prend le bleu d'identité. Une carte sans valeur n'a pas de ton.

#### Scenario: Valorisation très chère
- **WHEN** le CAPE est au 98e centile
- **THEN** son chiffre, sa courbe et son liseré sont au ton très défavorable

#### Scenario: Marché calme
- **WHEN** l'écart high yield vaut 348 pb
- **THEN** la carte de l'écart high yield est au ton favorable

### Requirement: Estimation à date de Buffett et de Tobin
L'indicateur de Buffett et le Q de Tobin SHALL porter, en plus de leur dernière valeur officielle, une estimation à date : la valeur officielle multipliée par le rapport entre la dernière clôture du S&P 500 et sa dernière clôture au plus tard à la fin du trimestre de cette valeur. L'estimation est datée de la clôture du S&P 500 utilisée, et servie par l'API pour le Terminal ; l'onglet Macro ne l'affiche pas. Sans clôture du S&P 500 à l'une des deux dates, il n'y a pas d'estimation.

#### Scenario: Marché en hausse depuis la fin du trimestre
- **WHEN** l'indicateur de Buffett vaut 252,4 % au 2e trimestre 2026, le S&P 500 clôturait à 6 900 le 30/06/2026 et à 7 344,73 le 30/11/2026
- **THEN** son `estimate` dans `GET /api/macro` vaut environ 268,7 %, daté du 30/11/2026

#### Scenario: S&P 500 indisponible
- **WHEN** le S&P 500 est au statut `unavailable`
- **THEN** l'indicateur de Buffett porte sa valeur officielle, et `estimate` = `null`

### Requirement: Séries sans données
Une série au statut `unavailable` SHALL afficher « — » à la place de chaque valeur de sa carte, sans courbe ni jauge ni ton. Pendant un rafraîchissement, les valeurs, la courbe et la jauge de sa carte s'affichent en chargement. Une série au statut `stale` affiche ses valeurs précédentes, avec leur date.

#### Scenario: Premier chargement
- **WHEN** l'onglet Macro est ouvert pendant le premier rafraîchissement, et que seules les séries Yahoo sont déjà récupérées
- **THEN** la courbe des taux trace les maturités à 3 mois, 5, 10 et 30 ans, sans point à 2 ans, et les cartes du CAPE et de l'écart high yield affichent des valeurs en chargement

#### Scenario: Série indisponible hors rafraîchissement
- **WHEN** l'écart high yield est au statut `unavailable` et qu'aucun rafraîchissement n'est en cours
- **THEN** sa carte affiche « — » pour son niveau, sa variation sur 1 jour et sa variation sur 1 an, sans courbe

## REMOVED Requirements

### Requirement: Crans du ton des cartes macro
**Reason**: La carte du VIX est retirée de l'onglet ; seuls restent les crans de valorisation et de l'écart high yield.
**Migration**: Voir « Crans du ton du CAPE et de l'écart high yield ».

### Requirement: Carte d'une série de marché
**Reason**: L'écart high yield est la seule carte de marché de l'onglet ; la carte du VIX est retirée.
**Migration**: Voir « Carte de l'écart high yield ». Le VIX reste servi par `GET /api/macro`, pour le Terminal.

### Requirement: Variations sans couleur des cartes macro
**Reason**: Le VIX n'est plus affiché ; la règle ne porte plus que sur l'écart high yield.
**Migration**: Voir « Variations sans couleur de l'écart high yield ».

### Requirement: Carte d'un indicateur de valorisation
**Reason**: Le CAPE est la seule carte de valorisation de l'onglet ; les cartes de Buffett, de Tobin et de S&P 500 / M2 sont retirées, avec la ligne d'estimation.
**Migration**: Voir « Carte du CAPE ». Les quatre indicateurs, et l'estimation de Buffett et de Tobin, restent servis par `GET /api/macro`, pour le Terminal.
