# Spec Delta

## MODIFIED Requirements

### Requirement: Retour au tableau
La page SHALL proposer, en haut, un lien « ← » suivi du nom de l'indice, ou de « Screener » quand on vient du Screener. Ce lien, comme le bouton retour du navigateur, ramène à l'onglet quitté (spec `index-tabs`) dans l'état où l'utilisateur l'a laissé : onglet, marché, indice, filtres, critères, tri et nombre de lignes chargées. Si la page a été ouverte directement, le lien mène au Dashboard du premier indice de la valeur, dans le tri par défaut.

#### Scenario: Retour après consultation
- **WHEN** l'utilisateur a chargé 40 lignes du Nasdaq 100 triées par PER, ouvre la page de `AMD`, puis clique sur « ← Nasdaq 100 »
- **THEN** le tableau du Nasdaq 100 réapparaît, trié par PER, avec 40 lignes

#### Scenario: Retour après ouverture directe
- **WHEN** l'utilisateur a ouvert `/valeur/AAPL` directement, puis clique sur le lien de retour
- **THEN** le tableau du S&P 100 s'affiche, trié par capitalisation décroissante

#### Scenario: Changement d'indice depuis la page
- **WHEN** l'utilisateur, sur la page d'une valeur, choisit un autre indice dans la barre supérieure
- **THEN** le dernier onglet consulté s'affiche pour cet indice

#### Scenario: Retour vers un autre onglet
- **WHEN** l'utilisateur ouvre la page d'une valeur depuis un onglet autre que le Dashboard, puis clique sur le lien de retour
- **THEN** cet onglet réapparaît

#### Scenario: Retour au Screener
- **WHEN** l'utilisateur ouvre la page de `SAP.DE` depuis le Screener
- **THEN** le lien de retour s'intitule « ← Screener » et ramène au Screener, avec ses critères
