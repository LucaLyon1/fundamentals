# screener-agent Specification

## Purpose

Permet au structureur de décrire un screen en une phrase, pour des actions ou de grands indices, et de voir exactement les critères que l'IA en a tirés, modifiables dans le constructeur.

## Requirements

### Requirement: Champ de l'agent du Screener
L'onglet Screener SHALL afficher, au-dessus du constructeur de règles, un champ « Décrire un screen » et un bouton « Screener ». Le bouton SHALL être inactif sur un champ vide et pendant la traduction (« Traduction… »). Entrée dans le champ SHALL envoyer la phrase.

#### Scenario: Phrase envoyée
- **WHEN** l'utilisateur saisit « valeurs européennes avec un PEG sous 1,5 » et appuie sur Entrée
- **THEN** le bouton affiche « Traduction… », inactif, jusqu'à la réponse

### Requirement: Traduction en critères des actions
Pour une phrase sur des actions, l'agent SHALL rendre des critères du catalogue du Screener (indicateurs numériques avec bornes, marché, indice, secteur, consensus), la combinaison et le tri. Ils SHALL remplacer les critères, la combinaison et le tri du constructeur, comme l'ouverture d'un screen enregistré, et le tableau SHALL se recalculer. Les bornes suivent les unités du catalogue : % pour les pourcentages, milliards d'euros pour la capitalisation.

#### Scenario: PEG et région
- **WHEN** la phrase « valeurs européennes avec un PEG sous 1,5, les moins volatiles d'abord » est traduite
- **THEN** le constructeur contient « Marché : Europe » et « PEG ≤ 1,5 », le tri est la volatilité 1 an croissante, et le tableau affiche les valeurs retenues

#### Scenario: Capitalisation
- **WHEN** la phrase demande « plus de 50 milliards de capitalisation »
- **THEN** le constructeur contient « Cap. ≥ 50 Md€ »

### Requirement: Critères vérifiés
Chaque critère rendu par l'IA SHALL être vérifié contre le catalogue : indicateur connu, bornes numériques ordonnées, valeurs de liste connues. Un critère invalide SHALL être écarté et nommé parmi les parties non couvertes ; il n'est jamais appliqué.

#### Scenario: Secteur inconnu
- **WHEN** l'IA rend un critère « secteur : Cryptomonnaies »
- **THEN** ce critère n'est pas appliqué et « secteur : Cryptomonnaies » figure dans « Non couvert »

### Requirement: Compréhension et parties non couvertes
Sous le champ, la réponse SHALL afficher « Compris : » suivi d'une phrase de l'IA qui reformule la demande, puis, s'il y en a, « Non couvert : » suivi des parties de la demande qu'aucun indicateur ne couvre.

#### Scenario: Demande ESG
- **WHEN** la phrase est « actions européennes bien notées ESG avec un dividende au-dessus de 3 % »
- **THEN** le constructeur contient « Marché : Europe » et « DIV% ≥ 3 », et « Non couvert » cite la notation ESG

### Requirement: Screen d'indices
Pour une phrase sur des indices, l'agent SHALL filtrer les 17 grands indices de l'application sur : volatilité 1 an, performances 1 et 3 mois, écarts au plus haut et au plus bas 52 semaines et à la moyenne 200 jours, dividende estimé et région (États-Unis, Europe, Asie). Les indicateurs SHALL être calculés comme ceux des actions, sur l'historique complet de l'indice. Les critères des actions restent inchangés.

#### Scenario: Indices peu volatils
- **WHEN** la phrase « indices européens avec une volatilité 1 an sous 18 % » est traduite
- **THEN** un tableau « Indices » liste les indices européens dont la volatilité 1 an est sous 18 %, et le constructeur des actions n'a pas changé

#### Scenario: Indicateur sans objet pour un indice
- **WHEN** la phrase demande « des indices avec un PEG sous 2 »
- **THEN** le PEG figure dans « Non couvert », et les autres critères sont appliqués aux indices

### Requirement: Tableau des indices
Le tableau « Indices » SHALL afficher, pour chaque indice retenu : nom et ticker, région, devise, volatilité 1 an, performances 1 et 3 mois, écart au plus haut 52 semaines et dividende estimé (« — » s'il n'est pas connu), triés selon la demande, sinon par volatilité croissante. Il SHALL dire combien d'indices sont retenus sur 17, et lesquels sont écartés faute d'historique.

#### Scenario: Décompte
- **WHEN** 4 indices sur 17 passent les critères
- **THEN** le tableau affiche « 4 indices retenus sur 17 » et quatre lignes

### Requirement: Agent indisponible
Sans clé API Anthropic, ou si l'IA échoue ou rend une sortie inutilisable, la réponse SHALL le dire sous le champ (« Agent IA indisponible » et la raison), sans toucher au constructeur ni au tableau.

#### Scenario: Clé absente
- **WHEN** le backend n'a pas de clé Anthropic et l'utilisateur envoie une phrase
- **THEN** le champ affiche « Agent IA indisponible : clé API Anthropic absente », et les critères en place restent inchangés

### Requirement: Endpoint de l'agent du Screener
`POST /api/screener/agent` SHALL recevoir la phrase (1 à 500 caractères) et rendre soit une requête d'actions (combinaison, critères vérifiés, tri, ordre), soit les indices retenus avec leurs indicateurs, et dans les deux cas la compréhension et les parties non couvertes. Une phrase vide ou trop longue SHALL donner une erreur 422. L'agent SHALL ne voir que la phrase et le catalogue, jamais les données des valeurs.

#### Scenario: Phrase vide
- **WHEN** la requête envoie une phrase vide
- **THEN** la réponse est une erreur 422
