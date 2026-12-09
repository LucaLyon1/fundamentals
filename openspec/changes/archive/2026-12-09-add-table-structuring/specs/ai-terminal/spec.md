# Spec Delta

## ADDED Requirements

### Requirement: Sélection des valeurs d'un tableau
Les tableaux de valeurs `DropScreenCard` et `FundamentalsTableCard` du canvas SHALL porter une case à cocher par ligne et une case « tout cocher » dans l'en-tête. Dix valeurs au plus peuvent être cochées. La sélection reste locale à la carte : elle n'est ni envoyée au serveur, ni sauvegardée, ni montrée dans la carte agrandie.

#### Scenario: Tout cocher
- **WHEN** l'utilisateur coche la case d'en-tête d'un screening de 5 valeurs
- **THEN** les 5 lignes sont cochées

#### Scenario: Limite de dix
- **WHEN** dix valeurs d'un tableau de douze sont cochées
- **THEN** les cases des deux autres lignes sont inactives

### Requirement: Structuration depuis un tableau de valeurs
Ces tableaux SHALL porter un menu « Structurer » qui propose Autocall Phoenix, Athena, Reverse convertible à barrière et Note à capital protégé. Un choix SHALL envoyer au Terminal une demande de structuration sur les valeurs cochées, dans l'ordre du tableau et par leur ticker : worst-of dès deux valeurs (panier équipondéré pour la note), sur la valeur seule sinon. La demande apparaît dans le fil comme une demande tapée.

#### Scenario: Phoenix sur trois valeurs d'un screening
- **WHEN** l'utilisateur coche NKE, EL et PYPL dans un screening des baisses et choisit « Autocall Phoenix »
- **THEN** le Terminal reçoit « Structure-moi un Autocall Phoenix worst-of sur NKE, EL et PYPL », et le tour produit la term sheet de ce produit

#### Scenario: Reverse convertible sur une valeur
- **WHEN** une seule valeur, TTE.PA, est cochée et l'utilisateur choisit « Reverse convertible à barrière »
- **THEN** le Terminal reçoit « Structure-moi une reverse convertible à barrière sur TTE.PA »

#### Scenario: Aucune valeur cochée
- **WHEN** l'utilisateur ouvre le menu sans avoir coché de valeur
- **THEN** le menu dit de cocher de 1 à 10 valeurs du tableau, et ses choix sont inactifs

#### Scenario: Tour en cours
- **WHEN** un tour du Terminal est en cours
- **THEN** les choix du menu sont inactifs
