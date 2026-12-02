# Spec Delta

## MODIFIED Requirements

### Requirement: Affichage par pages de 20
Le tableau SHALL afficher d'abord les 20 premières lignes des valeurs retenues par les filtres (spec `index-filters`), dans le tri courant. Sous le tableau, un bouton « Afficher 20 de plus » charge les 20 suivantes et les ajoute en bas. Un décompte indique « N sur total », où total est `matchCount`. Le bouton disparaît quand toutes les valeurs retenues sont chargées. Changer d'indice, ou modifier un filtre ou la recherche, revient à 20 lignes.

#### Scenario: Ajout de lignes
- **WHEN** 20 lignes du S&P 100 sont affichées sans filtre et l'utilisateur clique sur « Afficher 20 de plus »
- **THEN** le tableau affiche 40 lignes et le décompte indique « 40 sur 101 »

#### Scenario: Fin de l'indice
- **WHEN** 100 lignes du S&P 100 sont affichées sans filtre et l'utilisateur clique sur « Afficher 20 de plus »
- **THEN** le tableau affiche 101 lignes et le bouton disparaît

#### Scenario: Changement d'indice
- **WHEN** 60 lignes du S&P 100 sont affichées et l'utilisateur passe au Nasdaq 100
- **THEN** le tableau affiche les 20 premières lignes du Nasdaq 100

#### Scenario: Liste filtrée
- **WHEN** 12 valeurs du S&P 100 sont retenues par les filtres
- **THEN** le tableau affiche 12 lignes, le décompte indique « 12 sur 12 », et le bouton n'apparaît pas

#### Scenario: Modification d'un filtre
- **WHEN** 60 lignes sont affichées et l'utilisateur sélectionne un secteur
- **THEN** le tableau affiche au plus les 20 premières valeurs de ce secteur
