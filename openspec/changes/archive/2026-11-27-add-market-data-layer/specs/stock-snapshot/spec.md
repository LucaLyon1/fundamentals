# Spec Delta

## Purpose

Décrit la fiche de données d'une valeur, c'est-à-dire les champs récupérés depuis Yahoo Finance et les indicateurs calculés à partir d'eux, telle que l'API la sert aux écrans du screener.

## ADDED Requirements

### Requirement: Liste des valeurs d'un indice
Le système SHALL exposer `GET /api/markets/{market}/indices/{index}/stocks`. La réponse contient une fiche par constituant de l'indice, y compris pour les valeurs dont la récupération a échoué. Le filtrage et le tri ne sont pas assurés par cet endpoint.

#### Scenario: Indice en cache
- **WHEN** un client appelle `GET /api/markets/us/indices/nasdaq100/stocks` alors que le cache du marché `us` est rempli
- **THEN** la réponse contient une fiche par constituant du Nasdaq 100, et aucune valeur qui n'appartient qu'au S&P 100

### Requirement: Identité de la valeur
Chaque fiche SHALL contenir :
- `ticker` : le ticker Yahoo ;
- `name` : le nom de la société ;
- `sector` : le secteur Yahoo ;
- `currency` : la devise de cotation telle que Yahoo la rapporte ;
- `indices` : les identifiants des indices du marché dont la valeur fait partie.

#### Scenario: Valeur londonienne
- **WHEN** la fiche de `HSBA.L` est servie
- **THEN** elle contient `ticker` = `HSBA.L`, un `name`, un `sector`, `currency` = `GBp` et `indices` = `["ftse100"]`

### Requirement: Valorisation
Chaque fiche SHALL contenir :
- `pe` : le P/E trailing (12 derniers mois) ;
- `eps` : l'EPS trailing ;
- `peg` : le ratio PEG ;
- `marketCap` : la capitalisation boursière, en unités de la devise de la société, sans conversion.

#### Scenario: Valeur bénéficiaire
- **WHEN** Yahoo fournit un P/E trailing de 28,4 pour une valeur
- **THEN** la fiche contient `pe` = 28.4

### Requirement: Dividende
Chaque fiche SHALL contenir :
- `dividendYield` : le rendement du dividende, exprimé en pourcentage (2.35 signifie 2,35 %) ;
- `exDividendDate` : la date ex-dividende la plus récente connue de Yahoo, au format ISO `YYYY-MM-DD`, qu'elle soit passée ou future.

#### Scenario: Valeur qui verse un dividende
- **WHEN** Yahoo rapporte un rendement de 2,35 % et une date ex-dividende au 14 février 2027
- **THEN** la fiche contient `dividendYield` = 2.35 et `exDividendDate` = `2027-02-14`

### Requirement: Société sans dividende
Le système SHALL renvoyer `dividendYield` = 0 pour une société dont les données ont été récupérées mais qui ne verse pas de dividende. La valeur `null` est réservée au cas où le rendement n'a pas pu être récupéré.

#### Scenario: Valeur sans dividende
- **WHEN** les données d'une valeur sont récupérées et Yahoo ne rapporte ni rendement ni montant de dividende
- **THEN** la fiche contient `dividendYield` = 0 et `exDividendDate` = `null`

#### Scenario: Valeur jamais récupérée
- **WHEN** une valeur a le statut `unavailable`
- **THEN** son `dividendYield` est `null`

### Requirement: Consensus des analystes
Chaque fiche SHALL contenir :
- `recommendationScore` : le score moyen Yahoo, de 1 (strong buy) à 5 (strong sell) ;
- `recommendationLabel` : l'étiquette dérivée du score ;
- `analystCount` : le nombre d'analystes ;
- `recommendationBreakdown` : les votes du mois en cours, avec les comptes `strongBuy`, `buy`, `hold`, `sell` et `strongSell`.

#### Scenario: Répartition des votes
- **WHEN** Yahoo rapporte pour le mois en cours 10 strong buy, 20 buy, 8 hold, 1 sell et 0 strong sell
- **THEN** `recommendationBreakdown` vaut `{strongBuy: 10, buy: 20, hold: 8, sell: 1, strongSell: 0}`

### Requirement: Étiquette de consensus
Le système SHALL dériver `recommendationLabel` de `recommendationScore` selon ces seuils :
- score < 1,5 : `strong_buy` ;
- score < 2,5 : `buy` ;
- score < 3,5 : `hold` ;
- score < 4,5 : `sell` ;
- sinon : `strong_sell`.

L'étiquette est nulle si le score est inconnu.

#### Scenario: Score à la frontière
- **WHEN** le score vaut 2.5
- **THEN** l'étiquette est `hold`

#### Scenario: Score faible
- **WHEN** le score vaut 1.3
- **THEN** l'étiquette est `strong_buy`

### Requirement: Objectif de cours et dernière clôture
Chaque fiche SHALL contenir :
- `targetPrice` : l'objectif de cours moyen des analystes ;
- `lastClose` : la clôture de la dernière séance terminée ;
- `lastCloseDate` : la date de cette séance, au format ISO.

Ces prix sont exprimés dans la devise de cotation.

#### Scenario: Clôture de la veille
- **WHEN** les données d'une valeur US sont récupérées un mardi matin, heure de Paris
- **THEN** `lastClose` est la clôture du lundi et `lastCloseDate` est la date de ce lundi

### Requirement: Upside
Le système SHALL calculer :
- `upside` = `targetPrice` − `lastClose` ;
- `upsidePct` = (`targetPrice` / `lastClose` − 1) × 100.

Les deux valeurs sont nulles si l'un des deux prix est absent.

#### Scenario: Upside positif
- **WHEN** `targetPrice` = 120 et `lastClose` = 100
- **THEN** `upside` = 20 et `upsidePct` = 20.0

#### Scenario: Objectif absent
- **WHEN** aucun objectif de cours n'est disponible
- **THEN** `upside` et `upsidePct` sont nuls

### Requirement: Volatilité historique
Le système SHALL calculer `vol10`, `vol20`, `vol30` et `vol50`. Pour N séances, la volatilité est l'écart-type échantillon des N derniers rendements logarithmiques journaliers de clôture, multiplié par √252 et exprimé en pourcentage.

#### Scenario: Historique suffisant
- **WHEN** au moins 51 clôtures journalières sont disponibles
- **THEN** les quatre volatilités sont renseignées, `vol10` étant calculée sur les 10 derniers rendements

#### Scenario: Historique trop court
- **WHEN** seules 25 clôtures sont disponibles, par exemple pour une introduction en bourse récente
- **THEN** `vol10` et `vol20` sont renseignées, `vol30` et `vol50` sont nulles

### Requirement: Prochaine publication de résultats
Chaque fiche SHALL contenir `nextEarningsDate` : la première date de publication des résultats postérieure ou égale à la date du jour, au format ISO. Le champ est nul si Yahoo ne fournit aucune date future.

#### Scenario: Fourchette de dates
- **WHEN** Yahoo annonce les résultats entre le 28 et le 30 janvier 2027
- **THEN** `nextEarningsDate` = `2027-01-28`

### Requirement: Données manquantes
Le système SHALL renvoyer `null` pour tout champ que Yahoo ne fournit pas ou qui ne peut pas être calculé, sauf `dividendYield`, qui suit l'exigence « Société sans dividende ». Un champ manquant ne fait jamais échouer la fiche ni la réponse.

#### Scenario: PEG absent
- **WHEN** Yahoo ne fournit pas de ratio PEG pour une valeur
- **THEN** `peg` est `null`, et les autres champs de la fiche sont renseignés normalement
