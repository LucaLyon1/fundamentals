## ADDED Requirements

### Requirement: Sélection des valeurs à structurer
Le tableau SHALL porter, avant la colonne Société et hors des familles, une case à cocher par ligne. Dix valeurs au plus sont cochées ; les autres cases sont alors inactives. La sélection survit au tri et au chargement de lignes, et se vide au changement d'indice.

#### Scenario: Limite de dix
- **WHEN** dix valeurs sont cochées
- **THEN** les cases des autres lignes sont inactives, avec une infobulle « Dix sous-jacents au plus »

#### Scenario: Changement d'indice
- **WHEN** l'utilisateur a coché trois valeurs du S&P 100 puis passe au Nasdaq 100
- **THEN** aucune valeur n'est cochée

### Requirement: Barre de sélection
Dès qu'une valeur est cochée, une barre SHALL indiquer le nombre de valeurs sélectionnées et proposer « Structurer » et « Effacer la sélection ». « Structurer » ouvre l'onglet Structuration avec ces valeurs pour sous-jacents (`product-builder`), dans l'ordre où elles ont été cochées.

#### Scenario: Structurer trois valeurs
- **WHEN** l'utilisateur coche NVDA, puis AAPL, puis MSFT et clique sur « Structurer »
- **THEN** l'onglet Structuration s'ouvre sur le sous-onglet Produit avec les sous-jacents NVDA, AAPL et MSFT, dans cet ordre

### Requirement: Infobulle de la volatilité 1 an
L'infobulle de la colonne « 1 an » de la famille Volatilité SHALL indiquer qu'elle porte sur les 252 dernières séances, selon la formule des autres volatilités, et que c'est la volatilité utilisée pour pricer un produit dans l'onglet Structuration.

#### Scenario: Infobulle de la volatilité 1 an
- **WHEN** l'utilisateur ouvre l'infobulle de la colonne 1 an de la famille Volatilité
- **THEN** elle indique qu'elle porte sur les 252 dernières séances et que c'est la volatilité utilisée pour pricer un produit dans l'onglet Structuration

## MODIFIED Requirements

### Requirement: Colonnes et familles
Le tableau SHALL afficher une ligne par valeur chargée de l'indice et ces 20 colonnes, dans cet ordre, regroupées par familles sous un surtitre :
- Identité : Société, Secteur ;
- Marché : Clôture, Var. j, Cap. ;
- Valorisation : PER, EPS, PEG, EV/EBITDA, P/CF ;
- Analystes : Consensus, Objectif, Potentiel ;
- Volatilité : 10 j, 30 j, 50 j, 1 an ;
- Dividende : DIV%, EX-DIV ;
- Agenda : Résultats.

#### Scenario: Indice complet
- **WHEN** le S&P 100 est affiché
- **THEN** le tableau contient d'abord 20 lignes et les 20 colonnes, sous les surtitres Identité, Marché, Valorisation, Analystes, Volatilité, Dividende et Agenda

#### Scenario: Libellés du dividende
- **WHEN** le tableau est affiché
- **THEN** les en-têtes de la famille Dividende sont « DIV% » (le rendement, appelé « Rendement » ailleurs dans cette spec) et « EX-DIV » (la date de détachement, appelée « Ex-date »)

#### Scenario: Volatilité 1 an
- **WHEN** le tableau est affiché
- **THEN** la famille Volatilité se termine par la colonne « 1 an », qui affiche `vol252`
