# Spec Delta

## Purpose

Affiche les valeurs de l'indice choisi dans un tableau dense et lisible, conforme à la direction artistique du projet. Chaque indicateur y est formaté, expliqué et triable.

## ADDED Requirements

### Requirement: Colonnes et familles
Le tableau SHALL afficher une ligne par valeur de l'indice et ces 17 colonnes, dans cet ordre, regroupées par familles sous un surtitre :
- Identité : Société, Secteur ;
- Marché : Clôture, Cap., Vol. 10 j, Vol. 20 j, Vol. 30 j, Vol. 50 j ;
- Valorisation : PER, EPS, PEG ;
- Dividende : Rendement, Ex-date ;
- Analystes : Consensus, Objectif, Potentiel ;
- Agenda : Résultats.

#### Scenario: Indice complet
- **WHEN** le S&P 100 est affiché
- **THEN** le tableau contient 101 lignes et les 17 colonnes, sous les surtitres Identité, Marché, Valorisation, Dividende, Analystes et Agenda

### Requirement: Format des nombres
Les nombres SHALL suivre le format fr-FR : virgule décimale, espace fine insécable entre les milliers, vrai signe moins (U+2212) et chiffres tabulaires. La précision est fixe par colonne :
- 2 décimales : Clôture, Objectif, potentiel absolu, EPS ;
- 1 décimale : PER, PEG, Cap. (en milliards), et les pourcentages (Rendement, Potentiel, Vol.).

Les dates s'affichent au format JJ/MM/AAAA.

#### Scenario: Grand nombre négatif
- **WHEN** le potentiel absolu d'une valeur vaut −1234.567
- **THEN** la cellule affiche « −1 234,57 », avec U+2212 et une espace fine insécable

#### Scenario: Capitalisation
- **WHEN** `marketCap` vaut 5167353167872
- **THEN** la cellule Cap. affiche « 5 167,4 »

### Requirement: Unités dans l'en-tête
Les en-têtes des colonnes de montants SHALL porter l'unité, déduite de la devise de référence de l'indice (`currency`) :
- Clôture et Objectif : la devise de cotation (symboles $, €, ¥, et « GBp » pour les pence) ;
- Cap. : des milliards de la devise des comptes (GBp devient £) ;
- EPS : la même devise des comptes.

Les cellules ne portent alors que le nombre, et le signe % pour les pourcentages.

#### Scenario: Indice en pence
- **WHEN** le FTSE 100 est affiché
- **THEN** les en-têtes indiquent « Clôture GBp », « Cap. Md£ », « EPS £ » et « Objectif GBp »

#### Scenario: Indice en dollars
- **WHEN** le S&P 100 est affiché
- **THEN** les en-têtes indiquent « Clôture $ », « Cap. Md$ », « EPS $ » et « Objectif $ »

### Requirement: Devise dans la cellule pour les exceptions
Quand la devise d'une valeur diffère de l'unité de l'en-tête, la cellule SHALL afficher le code de devise après le nombre :
- pour Clôture, Objectif et le potentiel absolu, on compare `currency` à la devise de cotation de l'indice ;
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
- **WHEN** une valeur a `dataStatus` = `stale` et `asOf` au 26/11/2026
- **THEN** sa cellule Société indique « au 26/11/2026 »

### Requirement: Tri
Un clic sur l'en-tête d'une colonne SHALL trier le tableau sur cette colonne. Un second clic inverse le sens. Les valeurs absentes restent en fin de tableau, quel que soit le sens. Le tri par défaut est la capitalisation décroissante. La colonne triée a son en-tête en Texte 1 et une flèche ↑ ou ↓.

#### Scenario: Tri par défaut
- **WHEN** le S&P 100 s'affiche
- **THEN** la première ligne est la valeur de plus forte capitalisation

#### Scenario: Tri avec valeurs absentes
- **WHEN** l'utilisateur trie par PEG croissant, puis décroissant
- **THEN** dans les deux cas, les valeurs sans PEG sont en fin de tableau

#### Scenario: Tri du consensus
- **WHEN** l'utilisateur trie par Consensus croissant
- **THEN** les valeurs sont classées par `recommendationScore` croissant, les « Achat fort » en premier

### Requirement: Cellule de consensus
La cellule Consensus SHALL afficher :
- une barre de 64 × 6 px empilant trois segments proportionnels aux votes du mois (Achat = strong buy + buy, Conserver, Vente = sell + strong sell) ;
- le libellé français de `recommendationLabel` dans la couleur de son cran ;
- le nombre d'analystes.

Libellés : Achat fort, Achat, Conserver, Vente, Vente forte.

#### Scenario: Consensus à l'achat
- **WHEN** une valeur a `recommendationLabel` = `buy`, 39 analystes et les votes {6, 20, 13, 3, 3}
- **THEN** sa cellule affiche une barre à 26 votes Achat, 13 Conserver et 6 Vente, le libellé « Achat » en `#B4B5FF`, et « 39 »

#### Scenario: Pas de répartition
- **WHEN** `recommendationBreakdown` vaut `null` mais que le libellé est connu
- **THEN** la cellule affiche le libellé et le nombre d'analystes, sans barre

### Requirement: Cellule de potentiel
La cellule Potentiel SHALL afficher `upsidePct`, et le potentiel absolu (`upside`) en micro. Un potentiel négatif s'affiche en ambre `#E9B35A`, un potentiel positif en Texte 1. Le tri de cette colonne porte sur `upsidePct`.

#### Scenario: Objectif sous le cours
- **WHEN** `upsidePct` vaut −2,8 et `upside` vaut −9,95
- **THEN** la cellule affiche « −2,8 % » en ambre, avec « −9,95 » en micro

### Requirement: Infobulle par colonne
Chaque en-tête de colonne SHALL ouvrir une infobulle au survol et au focus clavier, sans que l'ouverture déclenche le tri. L'infobulle a deux parties :
- « Pourquoi c'est important » : l'intérêt de l'indicateur ;
- « Nos choix » : sa source, sa période, sa formule et ses conventions.

#### Scenario: Survol d'un en-tête
- **WHEN** l'utilisateur survole l'en-tête PER
- **THEN** une infobulle s'ouvre avec les deux parties, et le tableau n'est pas retrié

#### Scenario: Navigation au clavier
- **WHEN** l'utilisateur atteint l'en-tête Vol. 20 j avec la touche Tab
- **THEN** l'infobulle de la colonne s'affiche, et elle est annoncée aux lecteurs d'écran

### Requirement: Contenu des infobulles
La partie « Nos choix » des infobulles SHALL au minimum indiquer :
- PER et EPS : trailing, 12 derniers mois publiés ; EPS dans la devise des comptes ;
- Clôture : la dernière séance terminée, et non le « Previous Close » de Yahoo ;
- Vol. : l'écart-type des N derniers rendements log journaliers × √252 ;
- Rendement : 0 % pour une société qui ne verse pas de dividende ;
- Consensus : les seuils du score Yahoo (1,5 / 2,5 / 3,5 / 4,5) ;
- Cap. : aucune conversion de devise.

#### Scenario: Infobulle de volatilité
- **WHEN** l'utilisateur ouvre l'infobulle de Vol. 10 j
- **THEN** elle indique que la volatilité est l'écart-type des 10 derniers rendements log journaliers, annualisé par √252

#### Scenario: Infobulle de clôture
- **WHEN** l'utilisateur ouvre l'infobulle de Clôture
- **THEN** elle précise qu'il s'agit de la dernière séance terminée, et non du « Previous Close » de Yahoo

### Requirement: Chargement progressif
Tant que la dernière réponse de l'indice affiché a `refreshing` = `true`, le frontend SHALL la redemander toutes les 2,5 s et mettre à jour les lignes. L'interrogation s'arrête dès que `refreshing` vaut `false`, ou que l'utilisateur change d'indice. Le tri courant est conservé entre deux mises à jour.

#### Scenario: Premier chargement
- **WHEN** l'utilisateur ouvre un indice jamais chargé
- **THEN** les lignes affichent d'abord la Société seule, puis se remplissent au fil des réponses, sans action de l'utilisateur

#### Scenario: Fin de l'interrogation
- **WHEN** une réponse arrive avec `refreshing` = `false`
- **THEN** le frontend n'envoie plus de requête pour cet indice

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
