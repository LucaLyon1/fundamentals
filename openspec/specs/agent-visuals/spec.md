# agent-visuals Specification

## Purpose

Permet à chaque spécialiste du Terminal de montrer sa propre construction en visuels : il les choisit dans sa bibliothèque de modèles, ou en crée un à la volée dans une grammaire déclarative validée. Les données viennent toujours d'outils Python.

## Requirements

### Requirement: Grammaire visuelle
Un modèle de visuel SHALL être une spécification JSON de la forme `{ kind, title, dataset, encodings, references, quadrants }`, où `kind` vaut `line`, `bar`, `scatter`, `waterfall`, `heatmap` ou `table`. Chaque `kind` déclare ses encodages obligatoires. Une spécification qui contient un champ inconnu, du code, du HTML ou un `kind` inconnu SHALL être refusée.

#### Scenario: Quadrant valide
- **WHEN** un modèle déclare `kind` = `scatter`, `dataset` = `stocks`, `x` = `revenueGrowth`, `y` = `forwardPe` et des quadrants aux médianes
- **THEN** il est accepté

#### Scenario: HTML refusé
- **WHEN** un modèle contient un champ `html` ou un libellé contenant `<script>`
- **THEN** il est refusé avec le motif de l'erreur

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

### Requirement: Aucune donnée dans un modèle
Un modèle SHALL ne contenir aucune donnée chiffrée ni aucun ticker. Les seuls nombres permis sont les seuils de `quadrants` et les repères de `references` (ligne ou zone), chacun avec un libellé (« Suracheté 70 »). Un modèle se lie aux valeurs par rôle : `subjects` (valeurs du tour), `basket` ou `peers`. Il reste donc réutilisable d'une valeur à l'autre.

#### Scenario: Point inventé
- **WHEN** un modèle contient une série de valeurs littérales `[12.5, 14.1]`
- **THEN** il est refusé

#### Scenario: Repère permis
- **WHEN** un modèle RSI déclare des repères à 30 « Survendu » et 70 « Suracheté »
- **THEN** il est accepté

### Requirement: Limites de rendu
Un visuel SHALL respecter ces limites : 5 séries au plus (couleurs d'identité `--series-1` à `--series-5`), 40 points pour un nuage (3 au moins) ou catégories pour des barres, 260 séances pour une ligne, une carte de chaleur de 10 × 10 cellules au plus, et un tableau de 10 lignes et 8 colonnes au plus. Le titre fait 80 caractères au plus, chaque libellé 40. Au-delà, le modèle est refusé, ou les données sont tronquées si elles seules dépassent.

#### Scenario: Trop de points
- **WHEN** un quadrant lié au jeu `stocks` reçoit 60 valeurs
- **THEN** il n'en montre que 40, et la carte l'indique en micro (« 40 valeurs sur 60 »)

#### Scenario: Panier de dix valeurs
- **WHEN** « Corrélations du panier » porte sur un panier de 10 valeurs
- **THEN** la carte de chaleur montre les 10 × 10 cellules, sans troncature

### Requirement: Résolution des données
Le backend SHALL résoudre un modèle contre les faits du tour pour produire la carte : chaque nombre affiché vient d'un outil Python. Une valeur sans donnée pour un encodage est omise, et la carte l'indique (« NVDA : P/E prévisionnel inconnu »). Une ligne de cours à plusieurs séries (cours et moyennes) ne porte que sur une valeur. Si aucune donnée ne reste, la carte n'est pas produite.

#### Scenario: Valeur incomplète
- **WHEN** un quadrant croissance / valorisation porte sur 5 valeurs dont une sans P/E prévisionnel
- **THEN** la carte montre 4 points et nomme la valeur omise

### Requirement: Bibliothèque de chaque spécialiste
Chaque spécialiste SHALL avoir une bibliothèque de modèles conservée en SQLite entre deux redémarrages. Un modèle y a le statut `builtin` (fourni d'origine), `kept` (gardé par l'utilisateur) ou `draft` (créé à la volée, pas encore gardé). Chaque modèle porte un titre et une phrase d'usage, lue par System One pour le choisir.

#### Scenario: Redémarrage
- **WHEN** l'utilisateur a gardé un modèle, puis le serveur redémarre
- **THEN** le modèle est toujours dans la bibliothèque, avec le statut `kept`

### Requirement: Modèles intégrés
La bibliothèque SHALL contenir d'origine trois modèles pour le Market Strategist, quatre pour le Technical Analyst et huit pour le Financial Analyst : trois de DCF, trois hors DCF pour qu'il ait un visuel même sans DCF, et deux de panier. Chaque modèle intégré est valide au regard de la grammaire.

#### Scenario: Bibliothèque neuve
- **WHEN** le serveur démarre sur une base vide
- **THEN** le Financial Analyst a « Pont de valorisation DCF », « Sensibilité du DCF », « Projections de free cash flow », « Marges », « Multiples de valorisation », « Chiffre d'affaires et free cash flow », « Corrélations du panier » et « Volatilités du panier » ; le Market Strategist « Croissance et valorisation », « Rotation sectorielle » et « Performance des marchés » ; le Technical Analyst « Cours, moyennes et niveaux », « RSI 14 », « Écarts aux moyennes » et « Plus haut historique et drawdowns »

#### Scenario: Types des modèles intégrés
- **WHEN** on lit les modèles intégrés
- **THEN** « Pont de valorisation DCF » est une cascade, « Sensibilité du DCF » une carte de chaleur WACC × croissance terminale, « Corrélations du panier » une carte de chaleur du jeu `correlation`, « Croissance et valorisation » et « Rotation sectorielle » (1 mois × 3 mois) des quadrants, « Cours, moyennes et niveaux » et « RSI 14 » (zones 30 / 70) des lignes, et les huit autres des barres

### Requirement: Choix des visuels par le spécialiste
Après l'analyse d'un spécialiste, le système SHALL poser à System One, en un appel par spécialiste, une question par modèle `builtin` ou `kept` de sa bibliothèque et une question « faut-il un visuel absent ? ». Les réponses classent les modèles, sans les filtrer : le spécialiste montre le mieux classé qui a des données, et lui seul : un visuel par spécialiste. Un spécialiste en échec n'a pas de visuel.

#### Scenario: DCF demandé
- **WHEN** l'utilisateur demande « Quelle valeur intrinsèque pour SAP ? »
- **THEN** le Financial Analyst retient « Pont de valorisation DCF », et lui seul, et ne crée pas de modèle

#### Scenario: Demande sans graphique
- **WHEN** l'utilisateur demande « Europe ou US, quels secteurs ? » sans demander de graphique, et qu'aucun modèle du Market Strategist n'atteint 0,5
- **THEN** le Market Strategist montre quand même son modèle le mieux classé qui a des données

#### Scenario: Brouillons ignorés
- **WHEN** la bibliothèque du Market Strategist contient un modèle `draft`
- **THEN** aucune question ne porte sur ce modèle

### Requirement: Création d'un modèle à la volée
Si la réponse « visuel absent » atteint 0,6 et que le spécialiste n'a aucun visuel retenu, le système SHALL lui faire écrire un modèle dans la grammaire (titre, phrase d'usage, spécification), sur le modèle de raisonnement. Au plus une création par tour : la plus probable. Un modèle refusé est renvoyé une fois avec le motif ; refusé de nouveau, il est abandonné sans arrêter le tour. Un modèle valide entre dans la bibliothèque en `draft`.

#### Scenario: Visuel nouveau
- **WHEN** l'utilisateur demande au Market Strategist « Montre la dispersion des performances par secteur » et qu'aucun modèle ne convient
- **THEN** le Market Strategist écrit un modèle, enregistré en `draft`, et le visuel s'affiche dans le tour

#### Scenario: Deuxième échec
- **WHEN** le modèle écrit est refusé deux fois
- **THEN** le tour se termine normalement, et la réponse indique que le visuel n'a pas pu être construit

### Requirement: Chargement d'un visuel en construction
Pendant la création d'un modèle, le canvas SHALL afficher, en tête du groupe « Données vérifiées » (sa nature n'est connue qu'à l'arrivée du visuel), une carte de chargement « Construction du visuel… » avec le nom du spécialiste et un squelette Graphite. Elle est remplacée par le visuel à son arrivée, ou retirée en cas d'échec. Les autres cartes du tour s'affichent sans l'attendre.

#### Scenario: Visuel lent
- **WHEN** la création d'un modèle prend 8 secondes
- **THEN** les autres cartes du tour sont déjà affichées, et la carte de chargement occupe la place du visuel jusqu'à son arrivée

### Requirement: Approbation d'un nouveau modèle
Un visuel issu d'un modèle `draft` SHALL porter la pastille « Nouveau modèle » et un bouton « Garder dans la bibliothèque », qui appelle `POST /api/terminal/visuals/templates/{id}/keep`. Le modèle passe alors en `kept` et le bouton devient « Dans la bibliothèque ». Un modèle `draft` n'est jamais proposé au choix. Les brouillons de plus de 30 jours sont supprimés au démarrage.

#### Scenario: Modèle gardé
- **WHEN** l'utilisateur clique « Garder dans la bibliothèque » sur un visuel créé à la volée
- **THEN** le modèle passe en `kept`, et le Market Strategist peut le choisir au tour suivant

#### Scenario: Modèle non gardé
- **WHEN** l'utilisateur ne garde pas un visuel créé à la volée
- **THEN** le modèle n'est jamais proposé au choix, et il est supprimé 30 jours après sa création

### Requirement: Panneau de la bibliothèque
`GET /api/terminal/visuals/templates` SHALL lister les modèles `builtin` et `kept` de chaque spécialiste, et `DELETE /api/terminal/visuals/templates/{id}` retirer un modèle `kept`. Retirer un modèle `builtin` répond 409. Dans le Terminal, le menu « Bibliothèque » montre ces modèles par spécialiste (titre, phrase d'usage, type de visuel), avec « Retirer » sur les modèles gardés.

#### Scenario: Retrait
- **WHEN** l'utilisateur retire un modèle gardé du Market Strategist
- **THEN** le modèle n'apparaît plus dans la bibliothèque et n'est plus proposé au choix

#### Scenario: Modèle intégré
- **WHEN** un client appelle `DELETE` sur le modèle « RSI 14 »
- **THEN** l'API répond 409

### Requirement: Carte de visuel d'un spécialiste
Le visuel SHALL être une `AgentVisualCard` avec `agent`, `templateId`, `templateStatus`, `title`, le visuel résolu et sa provenance. Elle est une carte de faits (« Faits vérifiés · Visuel du <spécialiste> ») si elle ne lit que des faits d'outils, et une opinion (« Opinion IA · <spécialiste> ») si elle lit un modèle nourri d'hypothèses de l'IA, comme le DCF. Elle passe après les tableaux de valeurs, dans le groupe de sa nature, sans la question d'inclusion de l'orchestrateur.

#### Scenario: Quadrant de faits
- **WHEN** le Market Strategist montre « Croissance et valorisation »
- **THEN** la carte porte le badge « Faits vérifiés · Visuel du Market Strategist » et s'affiche dans « Données vérifiées »

#### Scenario: DCF
- **WHEN** le Financial Analyst montre « Pont de valorisation DCF »
- **THEN** la carte porte le badge « Opinion IA · Financial Analyst » et s'affiche dans « Synthèse IA »

### Requirement: Rendu des visuels
Le frontend SHALL rendre chaque `kind` avec ses propres composants SVG, conformes à `DESIGN.md` : formats français, couleurs d'identité pour les séries, couleurs de connotation seulement quand le modèle déclare un sens (hausse ou baisse), légende qui nomme chaque série. Chaque visuel a un libellé accessible et un bouton « Voir les données » qui déplie le tableau de ses valeurs. Aucun code ni HTML venu du modèle n'est exécuté.

#### Scenario: Voir les données
- **WHEN** l'utilisateur clique « Voir les données » sous un quadrant de 5 valeurs
- **THEN** un tableau de 5 lignes montre chaque valeur avec ses deux coordonnées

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
