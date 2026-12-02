# stock-screener Specification

## Purpose

Permet de chercher, parmi toutes les valeurs de tous les marchés, celles qui remplissent des critères posés librement sur les indicateurs de marché, de valorisation, d'analystes, de risque et de qualité. Les tailles sont comparées en euros.

## Requirements

### Requirement: Indicateurs de la couche légère
Le Screener SHALL proposer ces indicateurs numériques, tirés de la couche légère (spec `universe-quotes`) : `marketCapEur`, `dayChangePct`, `pe`, `forwardPe`, `priceToBook`, `dividendYield`, `recommendationScore`, `vol10`, `vol30`, `vol50`, `perf1m`, `perf3m`, `fromHigh52w`, `fromLow52w` et `fromMa200`.

#### Scenario: Indicateur de la couche légère
- **WHEN** un critère porte sur `perf3m`
- **THEN** la valeur comparée est la performance sur 3 mois de la couche légère

### Requirement: Indicateurs de la couche approfondie
Le Screener SHALL proposer ces indicateurs numériques, tirés de la dernière fiche de la valeur et de ses données approfondies (specs `stock-snapshot`, `stock-details`) : `peg`, `upsidePct`, `analystCount`, `revenueGrowth`, `earningsGrowth`, `grossMargin`, `operatingMargin`, `profitMargin`, `returnOnEquity`, `debtToEquity` et `beta`.

#### Scenario: Indicateur de la couche approfondie
- **WHEN** un critère porte sur `returnOnEquity`
- **THEN** la valeur comparée est le ROE de la dernière fiche approfondie de la valeur, quel que soit son âge

### Requirement: Critères de liste
Le Screener SHALL proposer des critères de liste sur `market` (`us`, `europe`, `asia`), `index` (identifiants des indices), `sector` (secteurs Yahoo) et `consensus` (étiquettes de consensus). Une valeur remplit un tel critère si son champ vaut l'un des choix. Pour `index`, il suffit que l'un des indices de la valeur figure parmi les choix.

#### Scenario: Deux marchés
- **WHEN** un critère porte sur `market` avec les choix `europe` et `asia`
- **THEN** seules les valeurs européennes et asiatiques le remplissent

#### Scenario: Valeur de deux indices
- **WHEN** un critère porte sur `index` avec le seul choix `nasdaq100`
- **THEN** `AAPL`, qui appartient au S&P 100 et au Nasdaq 100, le remplit

### Requirement: Critère numérique
Un critère numérique SHALL porter un indicateur et une borne `min`, une borne `max`, ou les deux, toutes deux incluses. Les valeurs sont exprimées dans l'unité de l'API : % pour les pourcentages, euros pour `marketCapEur`, et le nombre brut pour les ratios. Un critère sans borne, ou dont `min` dépasse `max`, donne une erreur 422.

#### Scenario: Plage de PER
- **WHEN** un critère porte sur `pe` avec `min` = 0 et `max` = 15
- **THEN** une valeur au PER de 15,0 le remplit, et une valeur au PER de 15,1 ne le remplit pas

#### Scenario: Bornes inversées
- **WHEN** un client envoie un critère `pe` avec `min` = 20 et `max` = 10
- **THEN** l'API répond 422

### Requirement: Combinaison des critères
La requête SHALL préciser `match` : `all`, une valeur est retenue si elle remplit tous les critères, ou `any`, si elle en remplit au moins un. Sans critère, toutes les valeurs de l'univers sont retenues.

#### Scenario: Toutes les conditions
- **WHEN** les critères sont « PER ≤ 15 » et « DIV% ≥ 4 » avec `match` = `all`
- **THEN** seules les valeurs qui remplissent les deux critères sont retenues

#### Scenario: Au moins une condition
- **WHEN** les mêmes critères sont envoyés avec `match` = `any`
- **THEN** les valeurs qui remplissent l'un ou l'autre sont retenues

### Requirement: Données manquantes
Une valeur dont un indicateur est inconnu SHALL ne pas remplir le critère qui porte sur cet indicateur. La réponse contient `missingData` : le nombre de valeurs non retenues dont au moins un critère n'a pas pu être évalué faute de donnée.

#### Scenario: ROE inconnu
- **WHEN** le critère est « ROE ≥ 15 % » et que 40 valeurs de l'univers n'ont pas de ROE connu
- **THEN** ces 40 valeurs ne sont pas retenues, et `missingData` vaut 40

### Requirement: Endpoint du Screener
L'API SHALL exposer `POST /api/screener`. Il reçoit `{ match, criteria, sort, order, offset, limit }` et renvoie `{ total, matchCount, missingData, universe, stocks }` :
- `total` est le nombre de valeurs de l'univers ;
- `matchCount` est le nombre de valeurs retenues ;
- `universe` contient `lastRefreshedAt`, `refreshing`, `fx` et `deep`, comme `GET /api/universe` ;
- `stocks` contient la page demandée des valeurs retenues.

#### Scenario: Requête vide
- **WHEN** un client envoie `{ "match": "all", "criteria": [] }`
- **THEN** `total` et `matchCount` valent 542, et `missingData` vaut 0

### Requirement: Validation de la requête
L'endpoint SHALL répondre 422 pour un indicateur inconnu, un champ de liste inconnu, un marché ou un indice inconnu, un `match` autre que `all` ou `any`, plus de 20 critères, ou un `limit` hors de 1 à 500.

#### Scenario: Indicateur inconnu
- **WHEN** un client envoie un critère sur l'indicateur `foo`
- **THEN** l'API répond 422

### Requirement: Fiche d'une valeur du Screener
Chaque valeur renvoyée SHALL contenir son identité (`ticker`, `name`, `market`, `indices`, `sector`, `currency`), `recommendationLabel`, la valeur de chaque indicateur du catalogue (ou `null`) et la date de sa fiche approfondie (`deepAsOf`). Les indicateurs présents dans les deux couches (`pe`, `dividendYield`, `recommendationScore`) viennent de la couche légère.

#### Scenario: Valeur sans fiche approfondie
- **WHEN** une valeur n'a jamais été récupérée en profondeur
- **THEN** ses indicateurs de la couche approfondie et son `deepAsOf` valent `null`, et ses indicateurs de la couche légère sont renseignés

### Requirement: Tri et pagination du Screener
L'endpoint SHALL trier les valeurs retenues sur `sort` (`name` ou un indicateur du catalogue, `marketCapEur` par défaut), dans le sens `order` (`desc` par défaut), les valeurs absentes en fin de liste, puis renvoyer les rangs `offset` à `offset + limit − 1`.

#### Scenario: Plus fortes capitalisations
- **WHEN** un client envoie une requête vide avec `limit` = 20
- **THEN** la réponse contient les 20 plus fortes capitalisations en euros des trois marchés, dans l'ordre décroissant

### Requirement: Disposition de l'onglet Screener
L'onglet Screener SHALL afficher, de haut en bas : un en-tête qui décrit l'univers et la couverture, le constructeur de critères, le décompte des résultats, puis le tableau des résultats. Il n'affiche ni la synthèse de l'indice, ni la barre de filtres simples.

#### Scenario: Ouverture de l'onglet
- **WHEN** l'utilisateur ouvre `/screener`
- **THEN** l'en-tête indique « Tous les marchés · 542 valeurs », le constructeur ne contient aucun critère, et le tableau liste les plus fortes capitalisations

### Requirement: Constructeur de critères
Le constructeur SHALL permettre d'ajouter un critère, d'en choisir l'indicateur ou le champ de liste parmi le catalogue groupé par famille, d'en saisir les bornes ou les choix, de le retirer, de basculer entre « Toutes les conditions » et « Au moins une », et de tout réinitialiser.

#### Scenario: Ajout d'un critère
- **WHEN** l'utilisateur clique sur « Ajouter un critère », choisit « ROE » et saisit 15 comme minimum
- **THEN** le tableau ne montre plus que les valeurs au ROE d'au moins 15 %

#### Scenario: Bascule en « Au moins une »
- **WHEN** deux critères sont posés et que l'utilisateur choisit « Au moins une »
- **THEN** la requête porte `match` = `any`, et le tableau se met à jour

### Requirement: Saisie des bornes
Les bornes SHALL se saisir dans l'unité affichée : % pour les pourcentages, milliards d'euros (Md€) pour la capitalisation, nombre brut pour les ratios. La virgule décimale est acceptée. Une saisie est envoyée 300 ms après la dernière frappe. Une borne invalide, ou un minimum supérieur au maximum, est signalée sur la ligne du critère et n'est pas envoyée.

#### Scenario: Capitalisation en milliards d'euros
- **WHEN** l'utilisateur saisit « 50 » comme minimum de « Cap. »
- **THEN** la requête porte `min` = 50 000 000 000 pour `marketCapEur`

#### Scenario: Bornes inversées à la saisie
- **WHEN** l'utilisateur saisit 20 comme minimum et 10 comme maximum du PER
- **THEN** la ligne signale « Le minimum dépasse le maximum », et le critère n'est pas envoyé

### Requirement: Saisie de la capitalisation
Une borne de capitalisation SHALL accepter un nombre suivi ou non d'une unité : M ou Mio (millions), Md, Mds, Mrd, B ou Bn (milliards), T ou Tn (milliers de milliards). Sans unité, le nombre est en milliards. Casse, espaces, symbole « € », virgule ou point décimal et espaces de milliers sont indifférents. Sous le champ, la valeur comprise s'affiche au format compact de la colonne Cap. ; une saisie illisible est signalée avec les formats attendus.

#### Scenario: Milliers de milliards
- **WHEN** l'utilisateur saisit « 1,2 T » comme minimum de « Cap. »
- **THEN** la requête porte `min` = 1 200 000 000 000, et le champ affiche « = 1,2 T€ »

#### Scenario: Milliards avec unité
- **WHEN** l'utilisateur saisit « 50,5Md » ou « 50.5 bn »
- **THEN** la requête porte `min` = 50 500 000 000

#### Scenario: Millions
- **WHEN** l'utilisateur saisit « 800 M » comme maximum
- **THEN** la requête porte `max` = 800 000 000, et le champ affiche « = 800 M€ »

#### Scenario: Séparateur de milliers
- **WHEN** l'utilisateur saisit « 2 000 Md € »
- **THEN** la requête porte `min` = 2 000 000 000 000

#### Scenario: Saisie illisible
- **WHEN** l'utilisateur saisit « 12 kg »
- **THEN** la ligne signale « Format attendu : 50, 50,5 Md, 1,2 T ou 800 M », et le critère n'est pas envoyé

### Requirement: Saisie des pourcentages et des ratios
Une borne de pourcentage SHALL accepter un signe « % » final, ignoré. Toute borne accepte la virgule ou le point décimal, et le signe moins « − » (U+2212) comme « - ».

#### Scenario: Pourcentage avec signe
- **WHEN** l'utilisateur saisit « −10 % » comme minimum de « Écart au plus haut 52 s »
- **THEN** la requête porte `min` = −10 pour `fromHigh52w`

### Requirement: Colonnes des résultats du Screener
Le tableau des résultats SHALL afficher, dans cet ordre :
- Société (nom, ticker en micro, lien vers la page de la valeur) ;
- Marché, Secteur et Cap. (en euros, au format compact de l'exigence « Capitalisation compacte » de `screener-table`) ;
- une colonne par indicateur numérique des critères, dans l'ordre des critères ;
- PER, DIV%, Consensus (pastille et score) et Potentiel, s'ils ne figurent pas déjà.

Formats, crans de couleur, infobulles et règles d'absence sont ceux du Dashboard.

#### Scenario: Colonne d'un critère
- **WHEN** un critère porte sur « Marge opérationnelle »
- **THEN** le tableau affiche une colonne « Marge op. », après Cap.

### Requirement: Tri et pagination des résultats
Un clic sur l'en-tête d'une colonne du tableau des résultats SHALL trier toutes les valeurs retenues sur cette colonne, par l'API ; un second clic inverse le sens. Le tableau affiche 20 lignes, puis 20 de plus à chaque clic sur « Afficher 20 de plus », avec le décompte « N sur total ». Modifier un critère ramène à 20 lignes.

#### Scenario: Tri par une colonne
- **WHEN** l'utilisateur clique sur l'en-tête PER
- **THEN** la requête porte `sort` = `pe` et `order` = `asc`

### Requirement: Euros indiqués
Toute capitalisation affichée par le Screener SHALL être en euros, au format compact, le symbole € dans chaque cellule (« 1,21 T€ »). Sous le constructeur, une note SHALL indiquer « Montants en euros, convertis au taux du JJ/MM/AAAA », suivis des taux (« 1 € = 1,10 $ · 0,85 £ · 160 ¥ »). L'infobulle de la colonne rappelle la conversion.

#### Scenario: Note de conversion
- **WHEN** l'univers a été rafraîchi le 30/11/2026, avec 1 € = 1,0954 $, 0,8521 £ et 160,41 ¥
- **THEN** la note affiche « Montants en euros, convertis au taux du 30/11/2026 : 1 € = 1,10 $ · 0,85 £ · 160 ¥ »

### Requirement: Couverture et valeurs écartées
Le décompte SHALL afficher « N valeurs retenues sur total ». Quand `missingData` est positif, il ajoute « M écartées faute de données ». L'en-tête de l'onglet indique la couverture de la couche approfondie : « Données approfondies à jour pour F valeurs sur total ».

#### Scenario: Critère sur une donnée approfondie
- **WHEN** 210 valeurs sont retenues et 40 écartées faute de données, et 480 valeurs ont des données approfondies à jour
- **THEN** le décompte affiche « 210 valeurs retenues sur 542 · 40 écartées faute de données », et l'en-tête « Données approfondies à jour pour 480 valeurs sur 542 »

### Requirement: Mise à jour pendant un rafraîchissement de l'univers
Tant que `universe.refreshing` vaut `true`, le frontend SHALL renvoyer la requête du Screener toutes les 2,5 s, avec les critères, le tri et le nombre de lignes en cours. L'interrogation s'arrête quand `refreshing` vaut `false` ou quand l'utilisateur quitte l'onglet.

#### Scenario: Premier chargement de l'univers
- **WHEN** l'utilisateur ouvre le Screener alors que l'univers n'a jamais été rafraîchi
- **THEN** les résultats se remplissent au fil des réponses, sans action de l'utilisateur

### Requirement: État conservé du Screener
Les critères, la combinaison, le tri et le nombre de lignes chargées SHALL être conservés au changement d'onglet et au retour depuis la page d'une valeur.

#### Scenario: Aller-retour avec une valeur
- **WHEN** l'utilisateur a posé deux critères, ouvre la page d'une valeur depuis le Screener, puis clique sur « ← Screener »
- **THEN** le Screener réapparaît avec les deux mêmes critères et le même tri
