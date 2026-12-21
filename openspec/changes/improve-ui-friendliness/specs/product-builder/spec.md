## ADDED Requirements

### Requirement: Produit vide guidé
Sans sous-jacent, le panneau Sous-jacents SHALL proposer trois chemins, chacun suivi d'une phrase qui dit ce qu'on y trouve : le champ de recherche, qui prend le focus à l'ouverture du sous-onglet ; « Choisir dans le Screener », qui ouvre le Screener sur la carte PEG × Vol ; « Choisir dans le Dashboard », qui ouvre le Dashboard de l'indice choisi. Le produit en cours (mécanisme et paramètres) SHALL être gardé sur ces chemins.

#### Scenario: Ouverture d'un produit vide
- **WHEN** le structureur ouvre `/structuration` sans sous-jacent
- **THEN** le champ de recherche a le focus, et le panneau propose « Choisir dans le Screener » et « Choisir dans le Dashboard » avec leur phrase

#### Scenario: Vers la carte du Screener
- **WHEN** le structureur clique « Choisir dans le Screener »
- **THEN** le Screener s'ouvre sur la carte PEG × Vol, et cocher des valeurs puis « Structurer » ramène au produit, mécanisme et paramètres inchangés

#### Scenario: Produit non vide
- **WHEN** le produit compte au moins un sous-jacent
- **THEN** le panneau affiche le tableau des sous-jacents sans les liens vers le Screener et le Dashboard
