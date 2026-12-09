# Spec Delta

## MODIFIED Requirements

### Requirement: Structuration depuis un tableau de valeurs
Ces tableaux SHALL porter un menu « Structurer » qui propose Autocall Phoenix, Athena, Reverse convertible à barrière et Note à capital protégé. Un choix SHALL envoyer au Terminal une demande de structuration sur les valeurs cochées, dans l'ordre du tableau et par leur ticker : worst-of dès deux valeurs (panier équipondéré pour la note), sur la valeur seule sinon. La demande apparaît dans le fil comme une demande tapée.

#### Scenario: Phoenix sur trois valeurs d'un screening
- **WHEN** l'utilisateur coche NKE, EL et PYPL dans un screening des baisses et choisit « Autocall Phoenix »
- **THEN** le Terminal reçoit « Structure-moi un Autocall Phoenix worst-of sur NKE, EL et PYPL », et le tour affiche la carte « Le produit en clair » de ce produit

#### Scenario: Reverse convertible sur une valeur
- **WHEN** une seule valeur, TTE.PA, est cochée et l'utilisateur choisit « Reverse convertible à barrière »
- **THEN** le Terminal reçoit « Structure-moi une reverse convertible à barrière sur TTE.PA »

#### Scenario: Aucune valeur cochée
- **WHEN** l'utilisateur ouvre le menu sans avoir coché de valeur
- **THEN** le menu dit de cocher de 1 à 10 valeurs du tableau, et ses choix sont inactifs

#### Scenario: Tour en cours
- **WHEN** un tour du Terminal est en cours
- **THEN** les choix du menu sont inactifs
