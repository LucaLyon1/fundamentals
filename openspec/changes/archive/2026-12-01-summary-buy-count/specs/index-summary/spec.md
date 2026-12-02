## ADDED Requirements

### Requirement: Décompte des valeurs au moins Buy
`summary` SHALL contenir `buyCount`, avec :
- `value` : le nombre de valeurs dont le `recommendationLabel` vaut `buy` ou `strong_buy` ;
- `count` : le nombre de valeurs qui ont un `recommendationLabel`.

`value` vaut `null` si aucune valeur n'a de consensus.

#### Scenario: Valeurs à l'achat
- **WHEN** l'indice compte une valeur `strong_buy`, une `buy`, une `hold`, une `sell` et une sans consensus
- **THEN** `summary.buyCount.value` vaut 2 et `summary.buyCount.count` vaut 4

#### Scenario: Aucun consensus
- **WHEN** aucune valeur de l'indice n'a de consensus
- **THEN** `summary.buyCount.value` vaut `null` et `summary.buyCount.count` vaut 0

### Requirement: Tuile Au moins Buy
La tuile « Au moins Buy » SHALL afficher `summary.buyCount.value` en chiffre clé, sans couleur, et `summary.buyCount.count` dans son décompte. Son infobulle SHALL préciser que le compteur porte sur les consensus Buy et Strong Buy, parmi les valeurs qui ont un consensus.

#### Scenario: Indice à l'achat
- **WHEN** `summary.buyCount` vaut 62 sur 100 valeurs
- **THEN** la tuile affiche « 62 » en Texte 1 et « sur 100 valeurs »

## MODIFIED Requirements

### Requirement: Bandeau de synthèse
Le frontend SHALL afficher, entre la barre supérieure et le tableau, cinq tuiles dans cet ordre : PER, DIV%, Au moins Buy, Vol. 30 j, Potentiel. Chaque tuile montre :
- un libellé ;
- la moyenne, ou le décompte pour Au moins Buy, en chiffre clé (28 px), au format et à la précision de sa colonne ;
- le nombre de valeurs prises en compte, en micro.

#### Scenario: Indice chargé
- **WHEN** le S&P 100 est affiché avec un cache complet
- **THEN** le bandeau montre cinq tuiles, et la tuile PER indique par exemple « 24,3 » et « sur 98 valeurs »

#### Scenario: Moyenne inconnue
- **WHEN** une moyenne ou un décompte de `summary` vaut `null`
- **THEN** sa tuile affiche « — » en Texte 3

## REMOVED Requirements

### Requirement: Tuile Consensus
**Reason**: la tuile est remplacée par la tuile « Au moins Buy », qui compte les valeurs recommandées au lieu de moyenner leur score.
**Migration**: le score et l'étiquette moyens restent dans `summary` ; la colonne Consensus de l'onglet Secteurs les affiche toujours.
