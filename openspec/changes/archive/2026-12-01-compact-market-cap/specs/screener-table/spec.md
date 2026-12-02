# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
