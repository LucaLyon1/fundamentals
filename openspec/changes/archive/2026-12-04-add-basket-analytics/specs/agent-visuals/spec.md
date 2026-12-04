# Spec Delta

## MODIFIED Requirements

### Requirement: Jeux de données liables
Un modèle SHALL se lier uniquement aux jeux de données produits par les outils du tour : `stocks`, `peers`, `basket` (indicateurs du catalogue du Screener, et métriques d'un panier construit, spec `basket-analytics`), `history` (clôtures et moyennes 20, 50 et 200), `technicals`, `breadth`, `macro`, `financials` (postes par exercice), `dcf` (spec `valuation-models`) et `correlation` (matrice d'un panier construit). Un jeu ou un champ inconnu SHALL faire refuser le modèle.

#### Scenario: Champ inconnu
- **WHEN** un modèle lie `y` au champ `moonScore` du jeu `stocks`
- **THEN** il est refusé avec le motif « champ inconnu : moonScore »

#### Scenario: Métriques d'un panier construit
- **WHEN** un modèle en barres lie le jeu `basket` aux champs `vol30`, `vol90` et `vol252`
- **THEN** il est accepté, et une valeur sans volatilité 1 an est omise et nommée

#### Scenario: Matrice de corrélation
- **WHEN** un modèle lie le jeu `correlation` à un `kind` autre que `heatmap`
- **THEN** il est refusé avec le motif de l'erreur

### Requirement: Limites de rendu
Un visuel SHALL respecter ces limites : 5 séries au plus (couleurs d'identité `--series-1` à `--series-5`), 40 points pour un nuage (3 au moins) ou catégories pour des barres, 260 séances pour une ligne, une carte de chaleur de 10 × 10 cellules au plus, et un tableau de 10 lignes et 8 colonnes au plus. Le titre fait 80 caractères au plus, chaque libellé 40. Au-delà, le modèle est refusé, ou les données sont tronquées si elles seules dépassent.

#### Scenario: Trop de points
- **WHEN** un quadrant lié au jeu `stocks` reçoit 60 valeurs
- **THEN** il n'en montre que 40, et la carte l'indique en micro (« 40 valeurs sur 60 »)

#### Scenario: Panier de dix valeurs
- **WHEN** « Corrélations du panier » porte sur un panier de 10 valeurs
- **THEN** la carte de chaleur montre les 10 × 10 cellules, sans troncature

### Requirement: Modèles intégrés
La bibliothèque SHALL contenir d'origine trois modèles pour le Market Strategist, quatre pour le Technical Analyst et huit pour le Financial Analyst : trois de DCF, trois hors DCF pour qu'il ait un visuel même sans DCF, et deux de panier. Chaque modèle intégré est valide au regard de la grammaire.

#### Scenario: Bibliothèque neuve
- **WHEN** le serveur démarre sur une base vide
- **THEN** le Financial Analyst a « Pont de valorisation DCF », « Sensibilité du DCF », « Projections de free cash flow », « Marges », « Multiples de valorisation », « Chiffre d'affaires et free cash flow », « Corrélations du panier » et « Volatilités du panier » ; le Market Strategist « Croissance et valorisation », « Rotation sectorielle » et « Performance des marchés » ; le Technical Analyst « Cours, moyennes et niveaux », « RSI 14 », « Écarts aux moyennes » et « Plus haut historique et drawdowns »

#### Scenario: Types des modèles intégrés
- **WHEN** on lit les modèles intégrés
- **THEN** « Pont de valorisation DCF » est une cascade, « Sensibilité du DCF » une carte de chaleur WACC × croissance terminale, « Corrélations du panier » une carte de chaleur du jeu `correlation`, « Croissance et valorisation » et « Rotation sectorielle » (1 mois × 3 mois) des quadrants, « Cours, moyennes et niveaux » et « RSI 14 » (zones 30 / 70) des lignes, et les huit autres des barres

## ADDED Requirements

### Requirement: Visuel de corrélation d'un panier construit
Pour un panier construit (spec `basket-analytics`), le visuel du Financial Analyst SHALL être « Corrélations du panier » dès que la matrice a au moins une corrélation connue hors diagonale, quel que soit son classement par System One ; c'est alors son seul visuel. La carte de chaleur affiche la méthode et la fenêtre de la matrice en micro, et « — » pour une paire inconnue.

#### Scenario: Panier construit
- **WHEN** l'utilisateur demande le panier ASML, SAP, LVMH et que System One classe « Marges » devant « Corrélations du panier »
- **THEN** le visuel du Financial Analyst est « Corrélations du panier », et « Marges » n'apparaît pas

#### Scenario: Matrice vide
- **WHEN** aucune paire du panier n'a assez de rendements communs
- **THEN** « Corrélations du panier » n'est pas imposé, et le Financial Analyst choisit ses visuels selon la règle habituelle

#### Scenario: Screening des baisses
- **WHEN** le tour est un screening des baisses
- **THEN** « Corrélations du panier » n'est pas imposé, et le jeu `correlation` est vide
