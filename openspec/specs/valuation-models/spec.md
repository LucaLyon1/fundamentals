# valuation-models Specification

## Purpose

Calcule en Python des modèles de valorisation, d'abord le DCF, à partir d'hypothèses qu'un spécialiste choisit et justifie. L'IA décide des hypothèses, l'outil fait les calculs : aucun chiffre affiché ne vient d'un LLM.

## Requirements

### Requirement: Données d'entrée du DCF
Quand le Financial Analyst est activé sur une analyse ou une comparaison de 1 à 3 valeurs, le système SHALL récupérer leurs états financiers annuels (cache à la demande existant). Il transmet à l'agent, pour chaque valeur éligible, `dcfInputs` : chiffre d'affaires, free cash flow et marge de free cash flow des derniers exercices, dette totale, trésorerie, nombre d'actions, bêta et devise des comptes.

#### Scenario: Analyse d'une valeur
- **WHEN** l'utilisateur demande « Analyse SAP » et que le Financial Analyst est activé
- **THEN** les états financiers de SAP sont récupérés au besoin, et les faits de l'agent contiennent `dcfInputs` pour SAP

#### Scenario: Plus de 3 valeurs
- **WHEN** l'utilisateur compare 5 valeurs
- **THEN** aucun `dcfInputs` n'est transmis, et aucun état financier n'est récupéré pour le DCF

### Requirement: Valeurs exclues du DCF
Le système SHALL écarter du DCF une valeur du secteur Financial Services, une valeur sans chiffre d'affaires ni free cash flow sur au moins deux exercices, et une valeur sans nombre d'actions. Il n'envoie alors pas de `dcfInputs` pour elle et note le motif (« DCF non pertinent pour une valeur financière »).

#### Scenario: Banque
- **WHEN** le Financial Analyst analyse BNP Paribas
- **THEN** aucun DCF n'est calculé, et la note « DCF non pertinent pour une valeur financière » est transmise à la réponse

### Requirement: Hypothèses choisies par le Financial Analyst
Pour chaque valeur reçue avec `dcfInputs`, la sortie du Financial Analyst SHALL pouvoir contenir des hypothèses : `revenueGrowth` (5 taux annuels en %), `fcfMargin` (%), `wacc` (%) et `terminalGrowth` (%), chacune avec une justification tirée des faits. Il ne donne aucun résultat chiffré : ni valeur d'entreprise ni valeur par action.

#### Scenario: Hypothèses justifiées
- **WHEN** le Financial Analyst rend un DCF pour SAP
- **THEN** sa sortie contient les quatre hypothèses, chacune avec une justification, et aucune valeur par action

### Requirement: Bornes des hypothèses
Le système SHALL refuser un jeu d'hypothèses hors bornes : croissance annuelle de −30 % à +50 %, marge de free cash flow de −20 % à +60 %, WACC de 5 % à 15 %, croissance terminale de −1 % à 4 %, et un WACC supérieur d'au moins 2 points à la croissance terminale. Le DCF n'est alors pas calculé, et la carte d'opinion du Financial Analyst nomme l'hypothèse refusée.

#### Scenario: WACC trop proche de la croissance terminale
- **WHEN** le Financial Analyst propose un WACC de 5 % et une croissance terminale de 3,5 %
- **THEN** aucun DCF n'est calculé, et la note « Hypothèses hors bornes : WACC − croissance terminale < 2 points » est affichée

### Requirement: Calcul du DCF
L'outil SHALL partir du chiffre d'affaires du dernier exercice et projeter 5 ans : chiffre d'affaires selon `revenueGrowth`, free cash flow = chiffre d'affaires × `fcfMargin`, actualisé au WACC. La valeur terminale suit Gordon-Shapiro sur le free cash flow de l'année 5. Valeur des fonds propres = valeur d'entreprise − dette + trésorerie ; valeur par action = valeur des fonds propres / nombre d'actions.

#### Scenario: Calcul de référence
- **WHEN** le chiffre d'affaires vaut 100, la croissance 10 % par an, la marge 20 %, le WACC 10 %, la croissance terminale 2 %, la dette 50, la trésorerie 15 et le nombre d'actions 10
- **THEN** la somme des free cash flows actualisés vaut 100, la valeur terminale actualisée 255, la valeur d'entreprise 355, la valeur des fonds propres 320 et la valeur par action 32

### Requirement: Potentiel du DCF et devises
Le DCF SHALL être calculé dans la devise des comptes. Si elle est celle de la cotation (une cotation en pence compte comme GBP, cours divisé par 100), le résultat donne le potentiel (valeur par action / dernière clôture − 1). Sinon, la valeur par action est donnée dans la devise des comptes, sans potentiel, avec la mention « devise des comptes différente de la cotation ».

#### Scenario: Potentiel
- **WHEN** la valeur par action vaut 32 et la dernière clôture 25, dans la même devise
- **THEN** le potentiel vaut +28 %

#### Scenario: Devises différentes
- **WHEN** les comptes de HSBC sont en USD et sa cotation en pence
- **THEN** la valeur par action est en USD, sans potentiel, avec la mention « devise des comptes différente de la cotation »

### Requirement: Sensibilité du DCF
L'outil SHALL calculer une table de 5 × 5 valeurs par action : WACC de −1 à +1 point par pas de 0,5, croissance terminale de −0,5 à +0,5 point par pas de 0,25, autour des hypothèses retenues. Une cellule où le WACC dépasse la croissance terminale de moins d'1 point vaut `null`.

#### Scenario: Cellule centrale
- **WHEN** la sensibilité est calculée sur le cas de référence
- **THEN** la cellule centrale vaut 32, la valeur par action du DCF

#### Scenario: Coin invalide
- **WHEN** le WACC retenu vaut 6 % et la croissance terminale 4 %
- **THEN** la cellule WACC 5 % × croissance 4,5 % vaut `null`

### Requirement: DCF comme jeu de données
Le résultat du DCF SHALL être exposé au jeu de données `dcf` de la grammaire visuelle : hypothèses et justifications, projections annuelles (chiffre d'affaires, free cash flow, facteur d'actualisation, valeur actualisée), pont de valorisation (somme actualisée, valeur terminale actualisée, dette, trésorerie, fonds propres), valeur par action, potentiel et sensibilité. Sa provenance cite les états financiers Yahoo et « hypothèses : Financial Analyst ».

#### Scenario: Pont de valorisation
- **WHEN** le modèle « Pont de valorisation DCF » est résolu sur le cas de référence
- **THEN** la cascade montre 100 (free cash flows actualisés), +255 (valeur terminale), 355 (valeur d'entreprise), −50 (dette), +15 (trésorerie), 320 (fonds propres)
