# Spec Delta

## MODIFIED Requirements

### Requirement: Colonnes et familles
Le tableau SHALL afficher une ligne par valeur chargée de l'indice et ces 17 colonnes, dans cet ordre, regroupées par familles sous un surtitre :
- Identité : Société, Secteur ;
- Marché : Clôture, Var. j, Cap. ;
- Valorisation : PER, EPS, PEG ;
- Analystes : Consensus, Objectif, Potentiel ;
- Volatilité : 10 j, 30 j, 50 j ;
- Dividende : DIV%, EX-DIV ;
- Agenda : Résultats.

#### Scenario: Indice complet
- **WHEN** le S&P 100 est affiché
- **THEN** le tableau contient d'abord 20 lignes et les 17 colonnes, sous les surtitres Identité, Marché, Valorisation, Analystes, Volatilité, Dividende et Agenda

#### Scenario: Libellés du dividende
- **WHEN** le tableau est affiché
- **THEN** les en-têtes de la famille Dividende sont « DIV% » (le rendement, appelé « Rendement » ailleurs dans cette spec) et « EX-DIV » (la date de détachement, appelée « Ex-date »)

### Requirement: Tri
Un clic sur l'en-tête d'une colonne SHALL trier l'indice entier sur cette colonne, par l'API (spec `stock-snapshot`, « Tri côté serveur »). Un second clic inverse le sens. Les valeurs absentes restent en fin de tableau, quel que soit le sens. Le tri par défaut est la capitalisation décroissante. La colonne triée a son en-tête en Texte 1 et une flèche ↑ ou ↓. Changer de tri conserve le nombre de lignes chargées.

#### Scenario: Tri par défaut
- **WHEN** le S&P 100 s'affiche
- **THEN** la première ligne est la valeur de plus forte capitalisation de tout l'indice

#### Scenario: Tri avec valeurs absentes
- **WHEN** l'utilisateur trie par PEG croissant, puis décroissant
- **THEN** dans les deux cas, les valeurs sans PEG sont en fin de tableau

#### Scenario: Tri du consensus
- **WHEN** l'utilisateur trie par Consensus croissant
- **THEN** les valeurs sont classées par `recommendationScore` croissant, les « Strong Buy » en premier

#### Scenario: Tri sur tout l'indice
- **WHEN** 40 lignes sont chargées et l'utilisateur trie par PER croissant
- **THEN** le tableau affiche les 40 plus faibles PER de tout l'indice, et pas seulement ceux des lignes déjà chargées

### Requirement: Cellule de consensus
La cellule Consensus SHALL afficher :
- une barre de 72 × 10 px, aux extrémités arrondies, empilant trois segments proportionnels aux votes du mois (Buy = strong buy + buy, Hold, Sell = sell + strong sell) ;
- le libellé anglais de `recommendationLabel`, dans la pastille de son cran ;
- le score moyen `recommendationScore`, de 1 à 5, à 1 décimale, en Texte 1.

Libellés : Strong Buy, Buy, Hold, Sell, Strong Sell, affichés en capitales.

#### Scenario: Consensus à l'achat
- **WHEN** une valeur a `recommendationLabel` = `buy`, un score de 2,17778, 39 analystes et les votes {6, 20, 13, 3, 3}
- **THEN** sa cellule affiche une barre à 26 votes Buy, 13 Hold et 6 Sell, le libellé « BUY » en `#95EAB5` dans sa pastille, et « 2,2 », sans le nombre d'analystes

#### Scenario: Pas de répartition
- **WHEN** `recommendationBreakdown` vaut `null` mais que le libellé est connu
- **THEN** la cellule affiche le libellé et le score, sans barre

### Requirement: Infobulle par colonne
Chaque en-tête de colonne SHALL ouvrir une infobulle au survol et au focus clavier, sans que l'ouverture déclenche le tri. L'infobulle a deux parties :
- « Pourquoi c'est important » : l'intérêt de l'indicateur ;
- « Nos choix » : sa source, sa période, sa formule et ses conventions.

#### Scenario: Survol d'un en-tête
- **WHEN** l'utilisateur survole l'en-tête PER
- **THEN** une infobulle s'ouvre avec les deux parties, et le tableau n'est pas retrié

#### Scenario: Navigation au clavier
- **WHEN** l'utilisateur atteint l'en-tête 30 j de la famille Volatilité avec la touche Tab
- **THEN** l'infobulle de la colonne s'affiche, et elle est annoncée aux lecteurs d'écran

### Requirement: Contenu des infobulles
La partie « Nos choix » des infobulles SHALL au minimum indiquer :
- PER et EPS : trailing, 12 derniers mois publiés ; EPS dans la devise des comptes ;
- Clôture : la dernière séance terminée, et non le « Previous Close » de Yahoo ;
- Var. j : l'écart entre la dernière clôture et celle de la séance précédente ;
- Vol. : l'écart-type des N derniers rendements log journaliers × √252 ;
- Rendement : 0 % pour une société qui ne verse pas de dividende ;
- Consensus : les seuils du score Yahoo (1,5 / 2,5 / 3,5 / 4,5) ;
- Cap. : aucune conversion de devise ;
- pour chaque colonne colorée selon l'échelle : ses seuils.

#### Scenario: Infobulle de volatilité
- **WHEN** l'utilisateur ouvre l'infobulle de la colonne 10 j de la famille Volatilité
- **THEN** elle indique que la volatilité est l'écart-type des 10 derniers rendements log journaliers, annualisé par √252, et qu'elle n'est pas colorée

#### Scenario: Infobulle de clôture
- **WHEN** l'utilisateur ouvre l'infobulle de Clôture
- **THEN** elle précise qu'il s'agit de la dernière séance terminée, et non du « Previous Close » de Yahoo

#### Scenario: Infobulle du PEG
- **WHEN** l'utilisateur ouvre l'infobulle de PEG
- **THEN** elle indique qu'un PEG sous 1 est en vert foncé, et un PEG de 3 ou plus, ou négatif, en rouge

### Requirement: Échelle de couleur des valeurs connotées
Les cellules PER, EPS, PEG, DIV% et Potentiel SHALL colorer leur valeur selon un cran parmi cinq :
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

### Requirement: Cellule de potentiel
La cellule Potentiel SHALL afficher `upsidePct` seul, en gras, coloré selon l'échelle de couleur (« Seuils du potentiel »). Le potentiel absolu (`upside`) n'est pas affiché. Le tri de cette colonne porte sur `upsidePct`.

#### Scenario: Objectif sous le cours
- **WHEN** `upsidePct` vaut −2,8 et `upside` vaut −9,95
- **THEN** la cellule affiche « −2,8 % » en gras, en couleur neutre (Texte 1), sans « −9,95 »

#### Scenario: Fort potentiel
- **WHEN** `upsidePct` vaut 24,0
- **THEN** la cellule affiche « +24,0 % » dans la couleur du cran « très favorable »

### Requirement: Format des nombres
Les nombres SHALL suivre le format fr-FR : virgule décimale, espace fine insécable entre les milliers, vrai signe moins (U+2212) et chiffres tabulaires. La précision est fixe par colonne :
- 2 décimales : Clôture, Objectif, EPS ;
- 1 décimale : PER, PEG, Cap. (en milliards), et les pourcentages (Var. j, DIV%, Potentiel, volatilités).

Les dates s'affichent au format JJ/MM/AAAA.

#### Scenario: Grand nombre négatif
- **WHEN** l'EPS d'une valeur vaut −1234.567
- **THEN** la cellule affiche « −1 234,57 », avec U+2212 et une espace fine insécable

#### Scenario: Capitalisation
- **WHEN** `marketCap` vaut 5167353167872
- **THEN** la cellule Cap. affiche « 5 167,4 »

### Requirement: Devise dans la cellule pour les exceptions
Quand la devise d'une valeur diffère de l'unité de l'en-tête, la cellule SHALL afficher le code de devise après le nombre :
- pour Clôture et Objectif, on compare `currency` à la devise de cotation de l'indice ;
- pour Cap., on compare `currency` à la devise des comptes de l'indice, GBp étant ramené à GBP ;
- pour EPS, on compare `financialCurrency` à cette même devise des comptes.

#### Scenario: Valeur du FTSE cotée en dollars
- **WHEN** la ligne de `CPG.L` (cotée en USD) est affichée dans le FTSE 100
- **THEN** ses cellules Clôture et Objectif affichent le nombre suivi de « USD »

#### Scenario: EPS en devise de reporting
- **WHEN** la ligne de `HSBA.L` (cotée en GBp, comptes en USD) est affichée
- **THEN** sa Clôture n'a pas de code de devise, et son EPS affiche « 1,14 USD »

#### Scenario: Devise des comptes inconnue
- **WHEN** le `financialCurrency` d'une valeur est `null`
- **THEN** son EPS s'affiche sans code de devise

## ADDED Requirements

### Requirement: Pastille du consensus
Le libellé de consensus SHALL être posé, en capitales, dans une pastille aux coins arrondis : texte dans la couleur du cran, fond de cette couleur à 16 % d'opacité, sans filet. Couleurs : Strong Buy `#2FD27F`, Buy `#95EAB5`, Hold `#F5A04A`, Sell `#FF6B5B`, Strong Sell `#FF4D4F`. La même pastille sert dans le tableau, sur la page d'une valeur et dans la synthèse.

#### Scenario: Pastille Strong Buy
- **WHEN** une valeur a `recommendationLabel` = `strong_buy`
- **THEN** « STRONG BUY » s'affiche en `#2FD27F`, sur un fond `#2FD27F` à 16 % d'opacité

#### Scenario: Pastille Hold
- **WHEN** une valeur a `recommendationLabel` = `hold`
- **THEN** « HOLD » s'affiche en orange `#F5A04A` dans sa pastille

### Requirement: Couleurs de la barre de consensus
Les segments de la barre de répartition SHALL reprendre les couleurs des pastilles : Buy `#2FD27F`, Hold `#F5A04A`, Sell `#FF6B5B`.

#### Scenario: Barre d'une valeur à l'achat
- **WHEN** une valeur a les votes {6, 20, 13, 3, 3}
- **THEN** sa barre montre 26 votes en vert, 13 en orange et 6 en rouge

### Requirement: Seuils du potentiel
Les crans du Potentiel (`upsidePct`) SHALL suivre ces seuils :

| Cran | Potentiel (`upsidePct`) |
|---|---|
| Très favorable | ≥ 20 |
| Favorable | ≥ 5 et < 20 |
| Neutre | > −5 et < 5 |
| Défavorable | > −20 et ≤ −5 |
| Très défavorable | ≤ −20 |

#### Scenario: Objectif nettement sous le cours
- **WHEN** l'`upsidePct` d'une valeur vaut −8,0
- **THEN** sa cellule Potentiel est dans le cran « défavorable »

## REMOVED Requirements

### Requirement: Seuils de la volatilité et du potentiel
**Reason**: les volatilités ne sont plus colorées ; seuls la variation du jour, la valorisation, le rendement et le potentiel portent une couleur.
**Migration**: les seuils du potentiel passent dans l'exigence « Seuils du potentiel », inchangés.
