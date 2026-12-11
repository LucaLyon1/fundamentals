# Spec Delta

## MODIFIED Requirements

### Requirement: Indicateurs de la valeur
La page SHALL reprendre, groupés par famille, les indicateurs du tableau, dans cet ordre : Marché (Cap., DIV%, EX-DIV, Résultats) ; Valorisation (PER, EPS, PEG) ; Analystes (Consensus, Objectif, Potentiel) ; Volatilité (10, 30 et 50 j). Formats, précision, cellule de consensus, valeurs absentes et échelle de couleur sont ceux du tableau. Les montants sont suivis du code de la devise de la valeur.

#### Scenario: Indicateurs colorés
- **WHEN** la page d'une valeur au PEG de 0,8 est affichée
- **THEN** son PEG s'affiche « 0,8 » dans le cran « très favorable »

#### Scenario: Dividende et agenda dans la famille Marché
- **WHEN** la page d'une valeur est affichée
- **THEN** la famille Marché liste Cap., DIV%, EX-DIV puis Résultats, et ni famille Dividende ni famille Agenda n'est affichée

### Requirement: Données approfondies
La section Données approfondies SHALL afficher les champs de `details`, groupés dans cet ordre : Bilan (CA total, dette, trésorerie, dette / fonds propres, free cash flow), Rentabilité (marges brute, opérationnelle, nette ; ROE), Croissance (CA, bénéfices) et Risque (bêta, plus haut et plus bas 52 semaines). Les montants s'affichent en milliards, à 1 décimale, avec le code de la devise des comptes.

#### Scenario: Données affichées
- **WHEN** `details.totalRevenue` vaut 478 834 000 000 et la devise des comptes est USD
- **THEN** la ligne CA affiche « 478,8 Md USD »

#### Scenario: Données indisponibles
- **WHEN** `details` vaut `null`
- **THEN** la section affiche « Données indisponibles jusqu'au prochain rafraîchissement du marché »

#### Scenario: Ordre des groupes
- **WHEN** la section Données approfondies est affichée
- **THEN** ses groupes se suivent dans l'ordre Bilan, Rentabilité, Croissance, Risque

### Requirement: Actualités
La section Actualités SHALL lister les cinq premiers articles de `news.items`, dans l'ordre servi. Chaque article montre son titre en lien (nouvel onglet, `rel="noopener noreferrer"`), sa source, sa date et heure locales (« JJ mmm AA HH:MM ») et son résumé tronqué à deux lignes. Pendant une récupération, la section indique « Chargement des actualités… ». Sans article, elle indique « Aucune actualité récente ».

#### Scenario: Article
- **WHEN** `news.items` contient un article de « Yahoo Finance » publié le 2026-11-27 à 13:41 UTC
- **THEN** la section affiche son titre en lien, « Yahoo Finance » et « 27 nov 26 14:41 » à Paris

#### Scenario: Liste vide
- **WHEN** `news.items` est vide et `news.refreshing` vaut `false`
- **THEN** la section indique « Aucune actualité récente »

#### Scenario: Plus de cinq articles
- **WHEN** `news.items` contient huit articles
- **THEN** la section n'affiche que les cinq premiers

## REMOVED Requirements

### Requirement: Fourchette des objectifs
**Reason**: L'objectif moyen et le potentiel figurent déjà dans les indicateurs de la famille Analystes ; la fourchette alourdissait la section Consensus.
**Migration**: L'objectif moyen reste dans les indicateurs (« Objectif », « Potentiel »). `targetRange` reste servi par l'API, sans être affiché.
