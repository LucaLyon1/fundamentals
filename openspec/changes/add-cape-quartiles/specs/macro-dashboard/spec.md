## ADDED Requirements

### Requirement: Quartiles et déciles extrêmes des indicateurs de valorisation
Chaque indicateur de valorisation SHALL porter le premier décile (D1), le premier quartile (Q1), le troisième quartile (Q3) et le neuvième décile (D9) de tout son historique, dernière valeur comprise, par interpolation linéaire entre les valeurs triées, comme la médiane.

#### Scenario: Seuils d'un historique simple
- **WHEN** l'historique d'un indicateur compte les onze valeurs 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 et 20
- **THEN** D1 vaut 11, Q1 vaut 12,5, la médiane 15, Q3 vaut 17,5 et D9 vaut 19

### Requirement: Position de la dernière valeur dans les quartiles
La position de la dernière valeur SHALL être son quartile : « 1er quartile » sous Q1, « 2e quartile » de Q1 inclus à la médiane exclue, « 3e quartile » de la médiane incluse à Q3 exclu, « 4e quartile » à partir de Q3. S'y ajoute « décile supérieur » à partir de D9 ou « décile inférieur » à D1 ou en dessous, après un point médian.

#### Scenario: CAPE très élevé
- **WHEN** le CAPE vaut 39,4 et que D9 vaut 27,0
- **THEN** sa position est « 4e quartile · décile supérieur »

#### Scenario: CAPE proche de la médiane
- **WHEN** le CAPE vaut 17,0, avec Q1 à 11,8, une médiane de 16,0 et Q3 à 20,4
- **THEN** sa position est « 3e quartile », sans mention de décile

### Requirement: Repères des seuils sur la courbe du CAPE
La courbe du CAPE SHALL porter en repères horizontaux D1, Q1, la médiane, Q3 et D9, chacun avec son libellé et sa valeur à une décimale, et des zones ombrées entre ces repères, pour que le quartile de chaque période se lise sur la courbe.

#### Scenario: Repères des seuils
- **WHEN** la carte du CAPE est affichée avec D1 à 9,6, Q1 à 11,8, une médiane de 16,0, Q3 à 20,4 et D9 à 27,0
- **THEN** la courbe porte cinq repères horizontaux libellés « D1 9,6 », « Q1 11,8 », « Médiane 16,0 », « Q3 20,4 » et « D9 27,0 », avec des zones ombrées entre eux

## MODIFIED Requirements

### Requirement: Centile et médiane historiques
Chaque indicateur de valorisation SHALL porter tout son historique, depuis sa première période connue, sa médiane sur cet historique, ses quartiles et déciles extrêmes (exigence « Quartiles et déciles extrêmes des indicateurs de valorisation ») et le centile de sa dernière valeur : la part, en %, arrondie à l'unité, des valeurs antérieures strictement inférieures à la dernière. La carte indique la première année de l'historique.

#### Scenario: CAPE très élevé
- **WHEN** le CAPE de novembre 2026 vaut 39,4 et que 97 % des valeurs mensuelles depuis janvier 1881 lui sont inférieures
- **THEN** la carte affiche « 39,4 », « nov 26 », le centile « 97e centile depuis 1881 » et la médiane historique en repère sur sa courbe

#### Scenario: Plus haut historique
- **WHEN** la dernière valeur dépasse toutes les valeurs antérieures
- **THEN** son centile vaut 100

### Requirement: Indicateur de valorisation dans l'API
Chaque indicateur de `valuation` SHALL porter, en plus des champs communs, sa fréquence, sa période, sa médiane, ses seuils `decile1`, `quartile1`, `quartile3` et `decile9`, son centile, la première période de son historique et son estimation à date : `{ value, date }`, ou `null`. Sans historique, les seuils valent `null`.

#### Scenario: CAPE sans estimation
- **WHEN** un client lit le CAPE dans `valuation`
- **THEN** il porte `frequency` = `monthly`, sa médiane, ses seuils `decile1`, `quartile1`, `quartile3` et `decile9`, son centile, `since` en janvier 1881 et `estimate` = `null`

### Requirement: Carte du CAPE
La carte du CAPE SHALL afficher le libellé avec son infobulle, la dernière valeur en chiffre clé avec sa période, une jauge de 0 à 100 qui place le centile sur un dégradé du vert (bon marché) au rouge (cher), le centile avec la première année de l'historique, sa position dans les quartiles, et la courbe de tout l'historique avec les repères de ses seuils. Son ton suit l'exigence « Ton des cartes macro ».

#### Scenario: Carte du CAPE
- **WHEN** le CAPE vaut 39,4 en novembre 2026, au 97e centile depuis 1881, avec une médiane de 16,0
- **THEN** sa carte affiche « 39,4 » avec une décimale, « nov 26 », « 97e centile depuis 1881 », « 4e quartile · décile supérieur » et sa courbe depuis 1881 avec la médiane en tirets, au ton très défavorable, sans ligne d'estimation

### Requirement: Infobulles des cartes macro
Chaque carte de série de l'onglet Macro SHALL porter, sur son libellé, une infobulle atteignable au clavier, qui explique pourquoi les analystes suivent la série, comment elle est calculée et quelle est sa source. L'infobulle du CAPE SHALL aussi expliquer ses quartiles et ses déciles extrêmes.

#### Scenario: Infobulle du CAPE
- **WHEN** l'utilisateur survole ou focalise le libellé du CAPE de Shiller
- **THEN** l'infobulle explique que le CAPE lisse le cycle des bénéfices sur 10 ans, comment il est calculé, que la source est Robert Shiller, et que les quartiles et les déciles D1 et D9 sont calculés sur tout l'historique depuis 1881
