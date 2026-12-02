# Spec Delta

## MODIFIED Requirements

### Requirement: Identité de la valeur
Chaque fiche SHALL contenir :
- `ticker` : le ticker Yahoo ;
- `name` : le nom de la société ;
- `sector` : le secteur Yahoo ;
- `currency` : la devise de cotation telle que Yahoo la rapporte ;
- `financialCurrency` : la devise dans laquelle la société publie ses comptes, telle que Yahoo la rapporte ;
- `indices` : les identifiants des indices du marché dont la valeur fait partie.

#### Scenario: Valeur londonienne
- **WHEN** la fiche de `HSBA.L` est servie
- **THEN** elle contient `ticker` = `HSBA.L`, un `name`, un `sector`, `currency` = `GBp`, `financialCurrency` = `USD` et `indices` = `["ftse100"]`

### Requirement: Valorisation
Chaque fiche SHALL contenir :
- `pe` : le P/E trailing (12 derniers mois) ;
- `eps` : l'EPS trailing, exprimé dans la devise des comptes (`financialCurrency`) ;
- `peg` : le ratio PEG ;
- `marketCap` : la capitalisation boursière, sans conversion, dans la devise de cotation. Pour une valeur cotée en pence (`GBp`), elle est exprimée en livres (GBP).

#### Scenario: Valeur bénéficiaire
- **WHEN** Yahoo fournit un P/E trailing de 28,4 pour une valeur
- **THEN** la fiche contient `pe` = 28.4

#### Scenario: Capitalisation d'une valeur cotée en pence
- **WHEN** la fiche de `HSBA.L` est servie, avec un cours de 1 245,4 pence
- **THEN** `marketCap` est de l'ordre de 2 × 10¹¹, c'est-à-dire en livres et non en pence
