## ADDED Requirements

### Requirement: Format des dates
Toute date affichée par l'application SHALL suivre le format « JJ mmm AA » :
- le jour sur deux chiffres ;
- le mois en trois lettres minuscules, sans accent ni point : jan, fev, mar, avr, mai, jun, jul, aou, sep, oct, nov, dec ;
- l'année sur deux chiffres.

Une date avec heure ajoute « HH:MM ». Les en-têtes de jour du calendrier corporate gardent leur forme longue.

#### Scenario: Date de détachement
- **WHEN** l'`exDividendDate` d'une valeur vaut `2027-12-11`
- **THEN** sa cellule EX-DIV affiche « 11 dec 27 »

#### Scenario: Jour à un chiffre
- **WHEN** le `nextEarningsDate` d'une valeur vaut `2027-02-03`
- **THEN** sa cellule Résultats affiche « 03 fev 27 »

### Requirement: Taille du texte des tableaux
Les tableaux de l'écran d'un indice (Dashboard, Secteurs, Calendrier) SHALL afficher :
- leurs cellules en 13 px ;
- leurs en-têtes, leurs surtitres et leurs micro-textes en 11 px ;
- 24 px entre deux colonnes.

#### Scenario: Ligne du Dashboard
- **WHEN** le tableau du S&P 100 est affiché
- **THEN** le nom d'Apple est en 13 px et son ticker « AAPL » en 11 px

### Requirement: Seuils de l'EPS
Le cran de l'EPS SHALL être défavorable si l'EPS est négatif, et neutre sinon.

#### Scenario: Perte
- **WHEN** l'`eps` d'une valeur vaut −0,42
- **THEN** sa cellule EPS est dans le cran « défavorable »

## MODIFIED Requirements

### Requirement: Format des nombres
Les nombres SHALL suivre le format fr-FR : virgule décimale, espace fine insécable entre les milliers, vrai signe moins (U+2212) et chiffres tabulaires. La précision est fixe par colonne :
- 2 décimales : Clôture, Objectif, EPS ;
- 1 décimale : PER, PEG, Cap. (en milliards), et les pourcentages (Var. j, DIV%, Potentiel, volatilités).

Les dates suivent l'exigence « Format des dates ».

#### Scenario: Grand nombre négatif
- **WHEN** l'EPS d'une valeur vaut −1234.567
- **THEN** la cellule affiche « −1 234,57 », avec U+2212 et une espace fine insécable

#### Scenario: Capitalisation
- **WHEN** `marketCap` vaut 5167353167872
- **THEN** la cellule Cap. affiche « 5 167,4 »

### Requirement: Colonne Société
La colonne Société SHALL afficher le nom de la valeur, avec son ticker en micro, et rester visible lors du défilement horizontal. Une valeur au statut `stale` y porte, en Texte 3, la date de ses données (`asOf`).

#### Scenario: Défilement horizontal
- **WHEN** l'utilisateur fait défiler le tableau vers la droite jusqu'à la colonne Résultats
- **THEN** la colonne Société reste visible

#### Scenario: Données anciennes
- **WHEN** une valeur a `dataStatus` = `stale` et `asOf` au 2026-11-26
- **THEN** sa cellule Société indique « au 26 nov 26 »

### Requirement: Échelle de couleur des valeurs connotées
Les cellules PER, EPS, PEG et Potentiel SHALL colorer leur valeur selon un cran parmi cinq :
- très favorable : `#4CCB8A` ;
- favorable : `#A6E4C3` ;
- neutre : Texte 1 ;
- défavorable : `#F6A89F` ;
- très défavorable : `#F26B5E`.

Le cran se calcule sur la valeur non arrondie. Une valeur absente reste « — » en Texte 3. Les autres colonnes ne sont pas colorées, hormis Var. j et Consensus.

#### Scenario: Valeur absente
- **WHEN** le `peg` d'une valeur vaut `null`
- **THEN** sa cellule PEG affiche « — » en Texte 3

#### Scenario: Colonne sans connotation
- **WHEN** une valeur a la plus forte capitalisation de l'indice
- **THEN** sa cellule Cap. reste en Texte 1

#### Scenario: Volatilité non colorée
- **WHEN** le `vol30` d'une valeur vaut 52,0
- **THEN** sa cellule 30 j affiche « 52,0 % » en Texte 1

#### Scenario: Rendement non coloré
- **WHEN** le `dividendYield` d'une valeur vaut 6,2
- **THEN** sa cellule DIV% affiche « 6,2 % » en Texte 1

## REMOVED Requirements

### Requirement: Seuils de l'EPS et du rendement
**Reason**: le rendement n'est plus coloré ; seul le seuil de l'EPS demeure.
**Migration**: voir l'exigence « Seuils de l'EPS ».
