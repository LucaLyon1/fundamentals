## MODIFIED Requirements

### Requirement: Tableau de bord de l'onglet Macro
L'onglet Macro SHALL afficher trois cartes, sur une grille qui occupe la hauteur de l'écran, dans cet ordre : CAPE de Shiller, courbe des taux américains et écart high yield US. Il n'affiche aucune autre série des données macro, ni titre de section ou de groupe, et aucune série en ligne de tableau. Les autres séries restent servies par l'API.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/macro` avec des données fraîches
- **THEN** l'onglet affiche les trois cartes dans l'ordre, puis la mention des sources, et rien d'autre : pas de bouton « Interpréter le régime macro »

#### Scenario: Écran de bureau
- **WHEN** l'onglet est affiché sur un écran de 1 440 × 900 px
- **THEN** les trois cartes tiennent sur l'écran, sans défilement : le CAPE sur toute la largeur de la première rangée, la courbe des taux et l'écart high yield côte à côte, à parts égales, sur la seconde

#### Scenario: Séries retirées de l'onglet
- **WHEN** l'utilisateur ouvre `/macro`, et qu'un client lit `GET /api/macro`
- **THEN** l'onglet n'a aucune carte pour l'indicateur de Buffett, le Q de Tobin, S&P 500 / M2 ou le VIX, et l'API sert toujours ces quatre séries
