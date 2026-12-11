# ticker-search Specification

## Purpose

Permet de trouver une action cotée par son nom ou son ticker auprès de Yahoo Finance, au-delà des cinq indices embarqués, pour la retenir comme sous-jacent d'un produit.

## Requirements

### Requirement: Endpoint de recherche de valeurs
`GET /api/search?q=<texte>` SHALL rendre au plus 8 actions trouvées par Yahoo Finance, dans l'ordre de Yahoo : ticker, nom, place de cotation, et `inUniverse` vrai si la valeur appartient à un indice de l'application. Les autres types (indices, ETF, fonds, devises) et les cotations hors marché réglementé (OTC, Pink Sheets) sont écartés.

#### Scenario: Recherche par nom
- **WHEN** un client appelle `GET /api/search?q=lvmh`
- **THEN** la réponse contient MC.PA (Paris) avec `inUniverse` vrai, et ni LVMUY ni LVMHF, cotées hors marché

### Requirement: Texte de recherche trop court
Un texte de moins de 2 caractères, espaces retirés, SHALL donner une liste vide, sans appel à Yahoo.

#### Scenario: Un caractère
- **WHEN** un client appelle `GET /api/search?q=a`
- **THEN** la réponse est une liste vide et Yahoo n'est pas appelé

### Requirement: Cache et échec de la recherche
Le résultat d'une recherche SHALL être gardé en cache 24 h par texte normalisé (minuscules, espaces retirés aux extrémités). Si Yahoo échoue après les nouvelles tentatives, l'endpoint répond 503 avec un message, et l'interface dit que la recherche est indisponible.

#### Scenario: Même recherche deux fois
- **WHEN** deux recherches « ASML » puis « asml » sont faites dans la journée
- **THEN** Yahoo n'est appelé qu'une fois

#### Scenario: Yahoo indisponible
- **WHEN** Yahoo ne répond pas à une recherche absente du cache
- **THEN** l'endpoint répond 503, et le champ affiche « Recherche indisponible, réessayez »

### Requirement: Champ de recherche de valeur
Le champ SHALL lancer la recherche 300 ms après la dernière frappe et lister chaque résultat avec son nom, son ticker et sa place. Les flèches parcourent la liste, Entrée choisit le résultat surligné, Échap ferme la liste. Sans résultat, la liste le dit.

#### Scenario: Choix au clavier
- **WHEN** l'utilisateur tape « sap », descend d'une ligne avec la flèche bas puis appuie sur Entrée
- **THEN** le deuxième résultat est choisi et le champ se vide

#### Scenario: Aucun résultat
- **WHEN** la recherche « zzzzqx » ne trouve aucune action
- **THEN** la liste affiche « Aucune action trouvée »
