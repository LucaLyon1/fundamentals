# screener-table Specification

## Purpose

Affiche les valeurs de l'indice choisi dans un tableau dense et lisible, conforme à la direction artistique du projet. Chaque indicateur y est formaté, expliqué et triable.

## Requirements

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

### Requirement: Format des nombres
Les nombres SHALL suivre le format fr-FR : virgule décimale, espace fine insécable entre les milliers, vrai signe moins (U+2212) et chiffres tabulaires. La précision est fixe par colonne :
- 2 décimales : Clôture, Objectif, EPS ;
- 1 décimale : PER, PEG, et les pourcentages (Var. j, DIV%, Potentiel, volatilités).

La capitalisation suit son format compact (exigence « Capitalisation compacte »). Les dates suivent l'exigence « Format des dates ».

#### Scenario: Grand nombre négatif
- **WHEN** l'EPS d'une valeur vaut −1234.567
- **THEN** la cellule affiche « −1 234,57 », avec U+2212 et une espace fine insécable

#### Scenario: Capitalisation
- **WHEN** `marketCap` vaut 5167353167872 pour une valeur cotée en USD
- **THEN** la cellule Cap. affiche « 5,17 T$ »

### Requirement: Unités dans l'en-tête
Les en-têtes des colonnes de montants SHALL porter l'unité, déduite de la devise de référence de l'indice (`currency`) :
- Clôture et Objectif : la devise de cotation (symboles $, €, ¥, et « GBp » pour les pence) ;
- EPS : la devise des comptes (GBp devient £).

Les cellules ne portent alors que le nombre, et le signe % pour les pourcentages. L'en-tête de la capitalisation est « Cap. », sans unité : chaque cellule porte la sienne (exigence « Capitalisation compacte »).

#### Scenario: Indice en pence
- **WHEN** le FTSE 100 est affiché
- **THEN** les en-têtes indiquent « Clôture GBp », « Cap. », « EPS £ » et « Objectif GBp »

#### Scenario: Indice en dollars
- **WHEN** le S&P 100 est affiché
- **THEN** les en-têtes indiquent « Clôture $ », « Cap. », « EPS $ » et « Objectif $ »

### Requirement: Devise dans la cellule pour les exceptions
Quand la devise d'une valeur diffère de l'unité de l'en-tête, la cellule SHALL afficher le code de devise après le nombre :
- pour Clôture et Objectif, on compare `currency` à la devise de cotation de l'indice ;
- pour EPS, on compare `financialCurrency` à la devise des comptes de l'indice, GBp étant ramené à GBP.

La capitalisation n'est pas concernée : sa cellule porte toujours sa devise.

#### Scenario: Valeur du FTSE cotée en dollars
- **WHEN** la ligne de `CPG.L` (cotée en USD) est affichée dans le FTSE 100
- **THEN** ses cellules Clôture et Objectif affichent le nombre suivi de « USD »

#### Scenario: EPS en devise de reporting
- **WHEN** la ligne de `HSBA.L` (cotée en GBp, comptes en USD) est affichée
- **THEN** sa Clôture n'a pas de code de devise, et son EPS affiche « 1,14 USD »

#### Scenario: Devise des comptes inconnue
- **WHEN** le `financialCurrency` d'une valeur est `null`
- **THEN** son EPS s'affiche sans code de devise

### Requirement: Valeurs absentes
Une valeur `null` SHALL s'afficher « — » en Texte 3, jamais « 0 » ni « N/A ». Un `dividendYield` égal à 0 s'affiche « 0,0 % », car c'est une vraie valeur.

#### Scenario: PEG inconnu
- **WHEN** le `peg` d'une valeur vaut `null`
- **THEN** sa cellule PEG affiche « — »

#### Scenario: Société sans dividende
- **WHEN** le `dividendYield` d'une valeur vaut 0
- **THEN** sa cellule Rendement affiche « 0,0 % »

### Requirement: Colonne Société
La colonne Société SHALL afficher le nom de la valeur, avec son ticker en micro, et rester visible lors du défilement horizontal. Une valeur au statut `stale` y porte, en Texte 3, la date de ses données (`asOf`).

#### Scenario: Défilement horizontal
- **WHEN** l'utilisateur fait défiler le tableau vers la droite jusqu'à la colonne Résultats
- **THEN** la colonne Société reste visible

#### Scenario: Données anciennes
- **WHEN** une valeur a `dataStatus` = `stale` et `asOf` au 2026-11-26
- **THEN** sa cellule Société indique « au 26 nov 26 »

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

### Requirement: Cellule de potentiel
La cellule Potentiel SHALL afficher `upsidePct` seul, en gras, coloré selon l'échelle de couleur (« Seuils du potentiel »). Le potentiel absolu (`upside`) n'est pas affiché. Le tri de cette colonne porte sur `upsidePct`.

#### Scenario: Objectif sous le cours
- **WHEN** `upsidePct` vaut −2,8 et `upside` vaut −9,95
- **THEN** la cellule affiche « −2,8 % » en gras, en couleur neutre (Texte 1), sans « −9,95 »

#### Scenario: Fort potentiel
- **WHEN** `upsidePct` vaut 24,0
- **THEN** la cellule affiche « +24,0 % » dans la couleur du cran « très favorable »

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

### Requirement: Chargement progressif
Tant que la dernière réponse de l'indice affiché a `refreshing` = `true`, le frontend SHALL redemander toutes les 2,5 s les lignes déjà chargées, dans le tri courant, et mettre à jour ces lignes, la synthèse et la progression. L'interrogation s'arrête dès que `refreshing` vaut `false`, ou que l'utilisateur change d'indice. Le tri courant et le nombre de lignes chargées sont conservés entre deux mises à jour.

#### Scenario: Premier chargement
- **WHEN** l'utilisateur ouvre un indice jamais chargé
- **THEN** les 20 premières lignes affichent d'abord la Société seule, puis se remplissent au fil des réponses, sans action de l'utilisateur

#### Scenario: Fin de l'interrogation
- **WHEN** une réponse arrive avec `refreshing` = `false`
- **THEN** le frontend n'envoie plus de requête pour cet indice

#### Scenario: Interrogation limitée aux lignes chargées
- **WHEN** 40 lignes du Nasdaq 100 sont chargées et `refreshing` vaut `true`
- **THEN** chaque requête périodique demande 40 fiches, et non les 101

### Requirement: Skeleton des lignes en attente
Pendant un chargement, une ligne au statut `unavailable` SHALL afficher des cellules de chargement animées à la place des « — ». Hors chargement, une valeur `unavailable` affiche des « — ».

#### Scenario: Ligne en attente
- **WHEN** `refreshing` vaut `true` et qu'une valeur est `unavailable`
- **THEN** ses cellules de données affichent un skeleton, et sa cellule Société affiche le nom

### Requirement: Pied de tableau
Le tableau SHALL être suivi d'un pied qui rappelle, en bref, les définitions des indicateurs, et indique la source : « Source : Yahoo Finance ».

#### Scenario: Pied affiché
- **WHEN** un indice est affiché
- **THEN** le pied de tableau mentionne « Source : Yahoo Finance »

### Requirement: Affichage par pages de 20
Le tableau SHALL afficher d'abord les 20 premières lignes des valeurs retenues par les filtres (spec `index-filters`), dans le tri courant. Sous le tableau, un bouton « Afficher 20 de plus » charge les 20 suivantes et les ajoute en bas. Un décompte indique « N sur total », où total est `matchCount`. Le bouton disparaît quand toutes les valeurs retenues sont chargées. Changer d'indice, ou modifier un filtre ou la recherche, revient à 20 lignes.

#### Scenario: Ajout de lignes
- **WHEN** 20 lignes du S&P 100 sont affichées sans filtre et l'utilisateur clique sur « Afficher 20 de plus »
- **THEN** le tableau affiche 40 lignes et le décompte indique « 40 sur 101 »

#### Scenario: Fin de l'indice
- **WHEN** 100 lignes du S&P 100 sont affichées sans filtre et l'utilisateur clique sur « Afficher 20 de plus »
- **THEN** le tableau affiche 101 lignes et le bouton disparaît

#### Scenario: Changement d'indice
- **WHEN** 60 lignes du S&P 100 sont affichées et l'utilisateur passe au Nasdaq 100
- **THEN** le tableau affiche les 20 premières lignes du Nasdaq 100

#### Scenario: Liste filtrée
- **WHEN** 12 valeurs du S&P 100 sont retenues par les filtres
- **THEN** le tableau affiche 12 lignes, le décompte indique « 12 sur 12 », et le bouton n'apparaît pas

#### Scenario: Modification d'un filtre
- **WHEN** 60 lignes sont affichées et l'utilisateur sélectionne un secteur
- **THEN** le tableau affiche au plus les 20 premières valeurs de ce secteur

### Requirement: Cellule de variation du jour
La cellule Var. j SHALL afficher `dayChangePct`, signé, à 1 décimale :
- au-dessus de +0,1 % : en vert Hausse `#4CCB8A`, précédé de ▲ ;
- au-dessous de −0,1 % : en rouge Baisse `#F26B5E`, précédé de ▼ ;
- sinon : en Texte 2, sans flèche.

À partir de 3 % en valeur absolue, la variation est posée sur une pastille de sa couleur à 14 % d'opacité. Le tri porte sur `dayChangePct`.

#### Scenario: Hausse
- **WHEN** `dayChangePct` vaut 1,84
- **THEN** la cellule affiche « ▲ +1,8 % » en `#4CCB8A`, sans pastille

#### Scenario: Forte baisse
- **WHEN** `dayChangePct` vaut −4,2
- **THEN** la cellule affiche « ▼ −4,2 % » en `#F26B5E`, sur une pastille rouge à 14 % d'opacité

#### Scenario: Stable
- **WHEN** `dayChangePct` vaut 0,04
- **THEN** la cellule affiche « 0,0 % » en Texte 2, sans flèche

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

### Requirement: Seuils du PER et du PEG
Les crans du PER et du PEG SHALL suivre ces seuils :

| Cran | PER | PEG |
|---|---|---|
| Très favorable | > 0 et < 12 | > 0 et < 1 |
| Favorable | ≥ 12 et < 18 | ≥ 1 et < 1,5 |
| Neutre | ≥ 18 et < 25 | ≥ 1,5 et < 2 |
| Défavorable | ≥ 25 et < 40 | ≥ 2 et < 3 |
| Très défavorable | ≥ 40, ou ≤ 0 | ≥ 3, ou ≤ 0 |

#### Scenario: PEG raisonnable
- **WHEN** le `peg` d'une valeur vaut 0,8
- **THEN** sa cellule PEG est en `#4CCB8A`

#### Scenario: PER à la frontière
- **WHEN** le `pe` d'une valeur vaut 25,0
- **THEN** sa cellule PER est dans le cran « défavorable »

#### Scenario: PEG négatif
- **WHEN** le `peg` d'une valeur vaut −1,2
- **THEN** sa cellule PEG est dans le cran « très défavorable »

### Requirement: Lien vers la page de la valeur
Dans la colonne Société, le nom et le ticker d'une valeur SHALL former un lien vers `/valeur/{ticker}` (spec `stock-page`). Un clic simple ouvre la page dans l'application, sans recharger. Un clic avec Ctrl, Cmd ou la molette l'ouvre dans un nouvel onglet. Le lien est atteignable au clavier.

#### Scenario: Clic sur le ticker
- **WHEN** l'utilisateur clique sur « AAPL » dans le tableau du S&P 100
- **THEN** la page d'Apple s'affiche et l'URL devient `/valeur/AAPL`

#### Scenario: Nouvel onglet
- **WHEN** l'utilisateur clique sur « Apple Inc. » en maintenant Ctrl
- **THEN** la page d'Apple s'ouvre dans un nouvel onglet, et le tableau reste affiché dans l'onglet courant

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

### Requirement: Capitalisation compacte
La cellule Cap. SHALL afficher la capitalisation avec au plus 3 chiffres significatifs, sans zéro final après la virgule, suivie de son unité et du symbole de la devise des comptes de la valeur :
- M (millions) sous 1 milliard ;
- Md (milliards) de 1 à moins de 1 000 milliards ;
- T (milliers de milliards) au-delà.

Les symboles sont $, €, £ et ¥ ; une autre devise s'écrit avec son code ISO. Le tri porte sur la valeur numérique.

#### Scenario: Milliers de milliards
- **WHEN** une valeur cotée en USD a une `marketCap` de 5167353167872
- **THEN** sa cellule Cap. affiche « 5,17 T$ »

#### Scenario: Centaines de milliards
- **WHEN** une valeur cotée en USD a une `marketCap` de 843210000000
- **THEN** sa cellule Cap. affiche « 843 Md$ »

#### Scenario: Zéro final retiré
- **WHEN** une valeur cotée en GBp a une `marketCap` de 8400000000
- **THEN** sa cellule Cap. affiche « 8,4 Md£ »

#### Scenario: Millions
- **WHEN** une valeur cotée en JPY a une `marketCap` de 950000000
- **THEN** sa cellule Cap. affiche « 950 M¥ »

#### Scenario: Arrondi qui change d'unité
- **WHEN** une valeur cotée en EUR a une `marketCap` de 999 600 000 000
- **THEN** sa cellule Cap. affiche « 1 T€ »

#### Scenario: Valeur du FTSE cotée en dollars
- **WHEN** la ligne de `CPG.L` (cotée en USD) est affichée dans le FTSE 100, avec une capitalisation de 45 600 000 000
- **THEN** sa cellule Cap. affiche « 45,6 Md$ », sans code de devise supplémentaire
