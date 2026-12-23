# Spec Delta

## ADDED Requirements

### Requirement: Échelle de temps des cartes de valorisation
Sous la courbe de chaque carte de valorisation, l'onglet SHALL afficher les années, au pas de 1, 2, 5, 10, 20, 25 ou 50 ans qui en garde sept au plus, chacune placée au point de sa date sur la courbe.

#### Scenario: Échelle de temps du CAPE
- **WHEN** la carte du CAPE affiche son historique mensuel depuis 1881
- **THEN** la courbe porte en dessous 1900, 1925, 1950, 1975, 2000 et 2025, chacune sous le point de sa date

## MODIFIED Requirements

### Requirement: Tableau de bord de l'onglet Macro
L'onglet Macro SHALL afficher quatre cartes, sur une grille qui occupe la hauteur de l'écran, dans cet ordre : CAPE de Shiller, Q de Tobin, courbe des taux américains et écart high yield US. Il n'affiche aucune autre série des données macro, ni titre de section ou de groupe, et aucune série en ligne de tableau. Les autres séries restent servies par l'API.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/macro` avec des données fraîches
- **THEN** l'onglet affiche les quatre cartes dans l'ordre, puis la mention des sources, et rien d'autre : pas de bouton « Interpréter le régime macro »

#### Scenario: Écran de bureau
- **WHEN** l'onglet est affiché sur un écran de 1 440 × 900 px
- **THEN** les quatre cartes tiennent sur l'écran, sans défilement : le CAPE et le Q de Tobin côte à côte sur la première rangée, la courbe des taux et l'écart high yield côte à côte sur la seconde, à parts égales

#### Scenario: Séries retirées de l'onglet
- **WHEN** l'utilisateur ouvre `/macro`, et qu'un client lit `GET /api/macro`
- **THEN** l'onglet n'a aucune carte pour l'indicateur de Buffett, S&P 500 / M2 ou le VIX, et l'API sert toujours ces trois séries
