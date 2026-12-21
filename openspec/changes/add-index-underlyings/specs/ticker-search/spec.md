## MODIFIED Requirements

### Requirement: Endpoint de recherche de valeurs
`GET /api/search?q=<texte>` SHALL rendre au plus 8 actions ou indices trouvés par Yahoo Finance, dans l'ordre de Yahoo : ticker, nom, place de cotation, type (`stock` ou `index`), et `inUniverse` vrai si la valeur appartient à un indice de l'application. Les autres types (ETF, fonds, devises, contrats à terme) et les cotations hors marché réglementé (OTC, Pink Sheets) sont écartés.

#### Scenario: Recherche par nom
- **WHEN** un client appelle `GET /api/search?q=lvmh`
- **THEN** la réponse contient MC.PA (Paris) avec `inUniverse` vrai, et ni LVMUY ni LVMHF, cotées hors marché

#### Scenario: Recherche d'un indice
- **WHEN** un client appelle `GET /api/search?q=euro stoxx 50`
- **THEN** la réponse contient ^STOXX50E de type `index`, avec `inUniverse` faux, et aucun des ETF répliquant l'indice

### Requirement: Champ de recherche de valeur
Le champ SHALL lancer la recherche 300 ms après la dernière frappe et lister chaque résultat avec son nom, son ticker et sa place ; un indice est marqué « Indice ». Les flèches parcourent la liste, Entrée choisit le résultat surligné, Échap ferme la liste. Sans résultat, la liste le dit.

#### Scenario: Choix au clavier
- **WHEN** l'utilisateur tape « sap », descend d'une ligne avec la flèche bas puis appuie sur Entrée
- **THEN** le deuxième résultat est choisi et le champ se vide

#### Scenario: Aucun résultat
- **WHEN** la recherche « zzzzqx » ne trouve ni action ni indice
- **THEN** la liste affiche « Aucune valeur trouvée »

#### Scenario: Indice marqué
- **WHEN** la recherche « cac 40 » trouve ^FCHI
- **THEN** sa ligne affiche « CAC 40 », « ^FCHI · Paris » et la marque « Indice »
