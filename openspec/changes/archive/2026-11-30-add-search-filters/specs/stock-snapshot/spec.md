# Spec Delta

## MODIFIED Requirements

### Requirement: Pagination
L'endpoint SHALL accepter les paramètres `offset` (entier ≥ 0, 0 par défaut) et `limit` (entier de 1 à 500, sans limite par défaut). Il renvoie les fiches de rang `offset` à `offset + limit − 1` de la liste filtrée (spec `index-filters`) puis triée, et `total`, le nombre de constituants de l'indice. Un paramètre hors bornes donne une erreur 422.

#### Scenario: Première page
- **WHEN** un client appelle l'endpoint du S&P 100 avec `limit=20`
- **THEN** la réponse contient 20 fiches et `total` = 101

#### Scenario: Dernière page incomplète
- **WHEN** un client appelle l'endpoint du S&P 100 avec `offset=100&limit=20`
- **THEN** la réponse contient 1 fiche et `total` = 101

#### Scenario: Sans paramètre
- **WHEN** un client appelle l'endpoint sans `offset` ni `limit`
- **THEN** la réponse contient toutes les fiches de l'indice

#### Scenario: Limite invalide
- **WHEN** un client appelle l'endpoint avec `limit=0`
- **THEN** l'API répond 422

#### Scenario: Pagination d'une liste filtrée
- **WHEN** 12 valeurs du S&P 100 sont du secteur Technology et qu'un client appelle l'endpoint avec `sector=Technology&offset=10&limit=20`
- **THEN** la réponse contient 2 fiches et `total` = 101
