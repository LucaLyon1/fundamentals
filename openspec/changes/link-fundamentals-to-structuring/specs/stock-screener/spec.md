## ADDED Requirements

### Requirement: Sélection dans les résultats du Screener
Le tableau des résultats du Screener SHALL porter la case à cocher et la barre de sélection de `screener-table` (« Sélection des valeurs à structurer », « Barre de sélection »). La sélection survit à la modification des critères, même si une valeur cochée n'est plus retenue, et à la bascule entre tableau et carte.

#### Scenario: Critère qui écarte une valeur cochée
- **WHEN** l'utilisateur a coché ASML.AS puis ajoute un critère qui l'écarte des résultats
- **THEN** la barre de sélection compte toujours ASML.AS

### Requirement: Carte PEG × volatilité
Le Screener SHALL proposer une vue « Carte PEG × Vol » des valeurs retenues : PEG en abscisse, de 0 à 4, volatilité 1 an en ordonnée, avec un repère vertical à PEG = 1 et un repère horizontal à la volatilité 1 an médiane des points. Un PEG au-delà de 4 est placé au bord droit, marqué comme hors échelle.

#### Scenario: Repères
- **WHEN** la carte affiche 120 valeurs dont la volatilité 1 an médiane vaut 26 %
- **THEN** elle porte un repère vertical « PEG 1 » et un repère horizontal « Médiane 26 % »

### Requirement: Valeurs absentes de la carte
Une valeur au PEG négatif, nul ou inconnu, ou à la volatilité 1 an inconnue, SHALL être écartée de la carte. La carte indique combien de valeurs elle montre sur le nombre de valeurs retenues.

#### Scenario: PEG négatifs
- **WHEN** 150 valeurs sont retenues, dont 30 ont un PEG négatif ou inconnu
- **THEN** la carte montre 120 points et indique « 120 valeurs sur 150 · PEG négatif ou inconnu écarté »

### Requirement: Points de la carte
Le survol ou le focus clavier d'un point SHALL afficher le nom, le ticker, le PEG et la volatilité 1 an de la valeur. Un clic, ou Entrée, coche ou décoche la valeur pour la structuration ; un point coché est mis en évidence.

#### Scenario: Sélection depuis la carte
- **WHEN** l'utilisateur clique sur le point de SAP.DE
- **THEN** SAP.DE est cochée, son point est mis en évidence, et la barre de sélection la compte

### Requirement: Points de la carte dans l'endpoint
`POST /api/screener` SHALL accepter `view` = `"points"`, qui rend, au lieu de la page de valeurs, toutes les valeurs retenues sous la forme `{ ticker, name, peg, vol252 }`, sans tri ni pagination, avec `total`, `matchCount` et `universe` inchangés.

#### Scenario: Tous les points
- **WHEN** un client envoie une requête vide avec `view` = `"points"`
- **THEN** la réponse contient 542 points, un par valeur de l'univers

### Requirement: PEG et volatilité dans les résultats du Screener
Le tableau des résultats SHALL toujours afficher les colonnes PEG et Vol. 1 an, juste après PER, sauf si un critère les a déjà placées parmi les colonnes des critères.

#### Scenario: PEG et volatilité sans critère
- **WHEN** aucun critère n'est posé
- **THEN** le tableau affiche les colonnes PEG et Vol. 1 an entre PER et DIV%

#### Scenario: Critère sur le PEG
- **WHEN** un critère porte sur le PEG
- **THEN** la colonne PEG figure parmi les colonnes des critères, et n'est pas répétée après PER

## MODIFIED Requirements

### Requirement: Indicateurs de la couche légère
Le Screener SHALL proposer ces indicateurs numériques, tirés de la couche légère (spec `universe-quotes`) : `marketCapEur`, `dayChangePct`, `pe`, `forwardPe`, `priceToBook`, `dividendYield`, `recommendationScore`, `vol10`, `vol30`, `vol50`, `vol252`, `perf1m`, `perf3m`, `fromHigh52w`, `fromLow52w` et `fromMa200`.

#### Scenario: Indicateur de la couche légère
- **WHEN** un critère porte sur `perf3m`
- **THEN** la valeur comparée est la performance sur 3 mois de la couche légère

#### Scenario: Critère sur la volatilité 1 an
- **WHEN** un critère demande une volatilité 1 an d'au moins 30 %
- **THEN** seules les valeurs dont `vol252` vaut 30 ou plus sont retenues

### Requirement: Disposition de l'onglet Screener
L'onglet Screener SHALL afficher, de haut en bas : un en-tête qui décrit l'univers et la couverture, le constructeur de critères, le décompte des résultats avec la bascule « Tableau » / « Carte PEG × Vol », puis le tableau des résultats ou la carte. Il n'affiche ni la synthèse de l'indice, ni la barre de filtres simples. La vue choisie est conservée avec l'état du Screener.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/screener`
- **THEN** l'en-tête indique « Tous les marchés · 542 valeurs », le constructeur ne contient aucun critère, et le tableau liste les plus fortes capitalisations

#### Scenario: Retour sur la carte
- **WHEN** l'utilisateur passe à la carte, va sur Macro, puis revient au Screener
- **THEN** la carte est affichée
