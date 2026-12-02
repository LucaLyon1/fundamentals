# Spec Delta

## MODIFIED Requirements

### Requirement: Colonnes et familles
Le tableau SHALL afficher une ligne par valeur chargée de l'indice et ces 18 colonnes, dans cet ordre, regroupées par familles sous un surtitre :
- Identité : Société, Secteur ;
- Marché : Clôture, Var. j, Cap., Vol. 10 j, Vol. 20 j, Vol. 30 j, Vol. 50 j ;
- Valorisation : PER, EPS, PEG ;
- Dividende : Rendement, Ex-date ;
- Analystes : Consensus, Objectif, Potentiel ;
- Agenda : Résultats.

#### Scenario: Indice complet
- **WHEN** le S&P 100 est affiché
- **THEN** le tableau contient d'abord 20 lignes et les 18 colonnes, sous les surtitres Identité, Marché, Valorisation, Dividende, Analystes et Agenda

### Requirement: Format des nombres
Les nombres SHALL suivre le format fr-FR : virgule décimale, espace fine insécable entre les milliers, vrai signe moins (U+2212) et chiffres tabulaires. La précision est fixe par colonne :
- 2 décimales : Clôture, Objectif, potentiel absolu, EPS ;
- 1 décimale : PER, PEG, Cap. (en milliards), et les pourcentages (Var. j, Rendement, Potentiel, Vol.).

Les dates s'affichent au format JJ/MM/AAAA.

#### Scenario: Grand nombre négatif
- **WHEN** le potentiel absolu d'une valeur vaut −1234.567
- **THEN** la cellule affiche « −1 234,57 », avec U+2212 et une espace fine insécable

#### Scenario: Capitalisation
- **WHEN** `marketCap` vaut 5167353167872
- **THEN** la cellule Cap. affiche « 5 167,4 »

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
- **THEN** les valeurs sont classées par `recommendationScore` croissant, les « Achat fort » en premier

#### Scenario: Tri sur tout l'indice
- **WHEN** 40 lignes sont chargées et l'utilisateur trie par PER croissant
- **THEN** le tableau affiche les 40 plus faibles PER de tout l'indice, et pas seulement ceux des lignes déjà chargées

### Requirement: Cellule de potentiel
La cellule Potentiel SHALL afficher `upsidePct`, et le potentiel absolu (`upside`) en micro. `upsidePct` est coloré selon l'échelle de couleur (« Seuils de la volatilité et du potentiel ») ; le potentiel absolu reste en Texte 3. Le tri de cette colonne porte sur `upsidePct`.

#### Scenario: Objectif sous le cours
- **WHEN** `upsidePct` vaut −2,8 et `upside` vaut −9,95
- **THEN** la cellule affiche « −2,8 % » en couleur neutre (Texte 1), avec « −9,95 » en micro

#### Scenario: Fort potentiel
- **WHEN** `upsidePct` vaut 24,0
- **THEN** la cellule affiche « +24,0 % » dans la couleur du cran « très favorable »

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
- **WHEN** l'utilisateur ouvre l'infobulle de Vol. 10 j
- **THEN** elle indique que la volatilité est l'écart-type des 10 derniers rendements log journaliers, annualisé par √252, et donne les seuils de couleur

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

## ADDED Requirements

### Requirement: Affichage par pages de 20
Le tableau SHALL afficher d'abord les 20 premières lignes de l'indice dans le tri courant. Sous le tableau, un bouton « Afficher 20 de plus » charge les 20 suivantes et les ajoute en bas. Un décompte indique « N sur total ». Le bouton disparaît quand toutes les lignes sont chargées. Changer d'indice revient à 20 lignes.

#### Scenario: Ajout de lignes
- **WHEN** 20 lignes du S&P 100 sont affichées et l'utilisateur clique sur « Afficher 20 de plus »
- **THEN** le tableau affiche 40 lignes et le décompte indique « 40 sur 101 »

#### Scenario: Fin de l'indice
- **WHEN** 100 lignes du S&P 100 sont affichées et l'utilisateur clique sur « Afficher 20 de plus »
- **THEN** le tableau affiche 101 lignes et le bouton disparaît

#### Scenario: Changement d'indice
- **WHEN** 60 lignes du S&P 100 sont affichées et l'utilisateur passe au Nasdaq 100
- **THEN** le tableau affiche les 20 premières lignes du Nasdaq 100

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
Les cellules PER, EPS, PEG, Rendement, Vol. 10/20/30/50 j et Potentiel SHALL colorer leur valeur selon un cran parmi cinq :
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

### Requirement: Seuils de l'EPS et du rendement
Les crans de l'EPS et du Rendement SHALL suivre ces seuils :
- EPS : défavorable s'il est négatif, neutre sinon ;
- Rendement : très favorable à partir de 5 %, favorable de 3 % à moins de 5 %, neutre au-dessous de 3 %, 0 % compris.

#### Scenario: Perte
- **WHEN** l'`eps` d'une valeur vaut −0,42
- **THEN** sa cellule EPS est dans le cran « défavorable »

#### Scenario: Rendement élevé
- **WHEN** le `dividendYield` d'une valeur vaut 5,2
- **THEN** sa cellule Rendement est dans le cran « très favorable »

#### Scenario: Pas de dividende
- **WHEN** le `dividendYield` d'une valeur vaut 0
- **THEN** sa cellule Rendement affiche « 0,0 % » en couleur neutre

### Requirement: Seuils de la volatilité et du potentiel
Les crans des quatre volatilités et du Potentiel SHALL suivre ces seuils :

| Cran | Vol. (en %) | Potentiel (`upsidePct`) |
|---|---|---|
| Très favorable | — | ≥ 20 |
| Favorable | < 15 | ≥ 5 et < 20 |
| Neutre | ≥ 15 et < 35 | > −5 et < 5 |
| Défavorable | ≥ 35 et < 50 | > −20 et ≤ −5 |
| Très défavorable | ≥ 50 | ≤ −20 |

#### Scenario: Titre agité
- **WHEN** le `vol30` d'une valeur vaut 52,0
- **THEN** sa cellule Vol. 30 j est dans le cran « très défavorable »

#### Scenario: Objectif nettement sous le cours
- **WHEN** l'`upsidePct` d'une valeur vaut −8,0
- **THEN** sa cellule Potentiel est dans le cran « défavorable »
