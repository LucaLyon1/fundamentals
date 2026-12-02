# Spec Delta

## MODIFIED Requirements

### Requirement: Barre de filtres
Le frontend SHALL afficher, entre la navigation par onglets (spec `index-tabs`) et le contenu de l'onglet, une barre sur une seule rangée qui contient dans cet ordre : un champ de recherche, les menus déroulants Secteur, Consensus et Potentiel, puis le décompte des valeurs retenues. La barre est la même dans tous les onglets, et ses filtres s'appliquent à l'onglet affiché.

#### Scenario: Indice affiché
- **WHEN** le S&P 100 est affiché
- **THEN** la barre de filtres apparaît sous les onglets et au-dessus du tableau, avec le champ de recherche et les trois menus Secteur, Consensus et Potentiel

#### Scenario: Filtre dans l'onglet Secteurs
- **WHEN** l'utilisateur coche le consensus Buy dans l'onglet Secteurs
- **THEN** les agrégats des secteurs ne portent plus que sur les valeurs à Buy
