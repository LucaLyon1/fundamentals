# Design

> Les specs (`specs/basket-analytics`, `specs/ai-terminal`) ont la priorité sur ce document.
>
> Ce change se fonde sur `add-specialist-agents` (Market Strategist, Financial Analyst, Technical Analyst ; intention `technical_analysis` ; retrait de `thesis_critique`), à implémenter et archiver avant lui.

## Context

Ce qui existe déjà (voir proposal.md pour la motivation) :

- **Pipeline d'un tour** (`terminal_service.py`). Laya décide en un appel l'intention (`Choice`), les agents et les fetchs (`Noul`), et le maintien de chaque carte. En parallèle, le modèle léger Claude lit la demande face au canvas (`RequestReading` : modifications, screening des baisses et ses paramètres). Viennent ensuite les outils, les agents, la sélection des cartes par Laya (`JevUISelector`), puis la validation.
- **Données en cache** :
  - l'univers (`universe_quotes`) porte `vol10/30/50`, `perf1m/3m`, l'écart au plus haut et au plus bas 52 semaines, la capitalisation en euros, le rendement et la prochaine publication ;
  - les fiches approfondies portent croissances, marges, ROE, dette/fonds propres et free cash flow ;
  - aucune série de prix n'est conservée pour l'univers. Les seules séries longues sont `history_long:{ticker}:{2y|5y}` dans `on_demand_cache`, récupérées par `download_history(ticker, period)`.
- **Modification du canvas** (`terminal_edit.py`) : retirer ou ajouter des lignes sur une copie de la carte, revalidée avec le même `id`, sans agent.
- **Laya** : le modèle `multilingual` sur CPU met quelques centaines de ms par appel. Les seuils (0,45 pour l'élagage, 0,5 pour l'inclusion) ont été posés pour Jev et n'ont jamais été recalés pour Laya.

## Goals / Non-Goals

**Goals :**
- Tous les chiffres du panier sont calculés dans un module pur, testable sans réseau ni LLM.
- Un panier coûte au plus un appel Yahoo par valeur, puis rien pendant 24 h.
- Le réglage de Laya est mesurable : on change les questions et on relance l'évaluation.

**Non-Goals :**
- Ré-entraîner les poids de Laya. Le jeu d'évaluation est seulement écrit dans un format réutilisable plus tard par `laya-train`.
- Ajouter numpy : 10 séries d'environ 250 points se traitent en Python pur en quelques millisecondes.

## Decisions

### 1. Un module pur `basket.py`
Il reçoit des séries `[(date, close)]` et des `ScreenerStock`, et renvoie des modèles Pydantic. Il ne lit ni cache ni réseau. Il contient : l'alignement des dates, les rendements logarithmiques quotidiens et hebdomadaires (clôture du dernier jour de bourse de chaque semaine ISO), les volatilités, la matrice de corrélation, la volatilité équipondérée (`√(wᵀ Σ w)` avec `w = 1/n`), le plus haut historique, les drawdowns, le range 52 semaines, le verdict de fondamentaux et la sélection gloutonne.
`TerminalTools` fait le lien avec le cache.
*Alternative écartée* : tout mettre dans `terminal_tools.py`, déjà long de 500 lignes et lié au cache, ce qui rend les calculs plus durs à tester.

### 2. Historique `max` unique par valeur
On ajoute `max` aux périodes longues. Les cartes de panier lisent la série la plus longue disponible (`max`, sinon `5y`, puis `2y`), avec la même fraîcheur de 24 h. Un seul appel par valeur couvre le plus haut historique, les drawdowns 5 ans, la volatilité 1 an et les corrélations hebdomadaires sur 2 ans.
`download_history` garde `auto_adjust=False` : les clôtures sont ajustées des splits mais pas des dividendes. C'est la convention d'un sous-jacent en rendement prix, celle des produits structurés.
*Alternative écartée* : `5y`, qui ne donne qu'un « plus haut 5 ans », pas le plus haut historique demandé.

### 3. Corrélation : quotidienne, ou hebdomadaire si les clôtures ne sont pas simultanées
Tokyo clôture avant l'ouverture de l'Europe et des États-Unis. Des rendements quotidiens sous-estiment donc la corrélation entre ces zones. On passe aux rendements hebdomadaires sur 2 ans dès que le panier mêle `asia` à `europe` ou `us`. Europe et États-Unis se chevauchent quelques heures : on reste en quotidien, l'usage des desks.
Le seuil de 60 rendements communs écarte les paires trop courtes. La volatilité du panier utilise la matrice de covariance des mêmes rendements. Si une paire vaut `null`, la volatilité du panier vaut `null`.

### 4. Sélection par critères : filtre, top 15, glouton
1. On filtre l'univers en cache sur les marchés, les secteurs, les bornes de `vol30` et le verdict « Solides » si demandé. Une donnée de filtre manquante exclut la valeur.
2. On garde les 15 plus grandes capitalisations en euros, pour la liquidité et pour borner les fetchs.
3. On récupère les historiques manquants de ces candidates (étapes `data_fetching`).
4. On remplit le panier de façon gloutonne selon la préférence de corrélation. En cas d'égalité, la plus grande capitalisation l'emporte, puis l'ordre alphabétique du ticker : le résultat reste déterministe.

Le premier panier par critères peut demander jusqu'à 15 appels Yahoo, un par un comme les fetchs existants. Les suivants sont servis par le cache.
*Alternative écartée* : une optimisation exhaustive. Pour 4 valeurs parmi 15, cela fait 1 365 combinaisons, un résultat peu lisible et un gain marginal pour un structureur, qui retouchera de toute façon le panier.

### 5. Lecture des paramètres de panier par le modèle léger
Laya décide l'intention `basket`. `RequestReading` gagne `basket_params` (nombre, marchés, secteurs, `vol30` minimale et maximale, `solid_fundamentals`, `correlation: low|high|any`, `include`, `exclude`), rempli dans le même appel que la lecture existante, sans appel de plus.
Le mode se déduit :
- au moins 2 valeurs citées → panier de valeurs citées ;
- sinon → panier par critères, les valeurs citées entrant dans `include` ;
- une demande qui modifie une `BasketCard` passe par le chemin `canvas_edit` existant.

`wants_screen` garde la priorité, conformément à la spec.

### 6. Modification d'un panier
`ROWS` déclare `BasketCard`. Pour une `BasketCard`, `apply_edit` ne copie pas les lignes : il recalcule le panier depuis la nouvelle liste de tickers par l'outil de panier, et la `CorrelationMatrixCard` du même `basketId` présente sur le canvas est recalculée elle aussi.
Le chemin `canvas_edit` peut désormais émettre `data_fetching` avant `card_ready`, pour les historiques des valeurs ajoutées. Un « remplace X par Y » est lu comme `remove_rows: [X]` plus `add_rows: [Y]`, et la position de X est conservée.

### 7. Cartes
- **`BasketCard`** :
  - `basketId`, `criteria` (liste de libellés en clair, vide pour un panier de valeurs citées) et `mode` ;
  - `aggregates` : les champs de la spec « Agrégats du panier » ;
  - `rows` : une par valeur. Identité, devise, `vol30/90/252`, verdict et détail des six tests (`pass | fail | unknown`), plus haut historique et sa date, écart au plus haut, `maxDrawdown1y/5y`, `historyStart`, `range52w`, repères, rendement, prochaine publication.

  Elle est rendue en tableau, avec un bandeau d'agrégats au-dessus et le détail des tests en infobulle sur le verdict.
- **`CorrelationMatrixCard`** : `basketId`, `tickers`, `matrix: list[list[float | null]]`, `method: daily|weekly`, `window` et `observations`. Un validateur vérifie que la matrice est carrée, de la taille de `tickers`, symétrique, avec une diagonale à 1 et des valeurs dans [−1, 1].
  Le rendu est une grille dont la couleur suit une échelle divergente faite des jetons de connotation de `DESIGN.md`, avec la valeur en `tnum` dans chaque case.
- Les deux cartes ont `epistemicKind: facts`. Leur `CARD_PURPOSE` est rédigé pour Laya en vocabulaire de structureur (« worst-of », « dispersion »).

### 8. Réglage de Laya par les questions
- **Profil** : `USER_PROFILE = "Equity structurer who builds baskets of underlyings for structured products (autocalls, reverse convertibles) and cares about volatility, correlation, fundamentals strength and drawdowns."` Il est ajouté à l'état JSON du routage et de la sélection. C'est une constante, sans réglage dans l'interface : le Terminal n'a qu'un type d'utilisateur.
- **Intention `basket`**, avec un libellé qui la distingue de `comparison` : « Build, show or adjust a basket of underlyings for a structured product, by naming stocks or by criteria (volatility, correlation, sectors, fundamentals) ». Le libellé de `comparison` devient « Side-by-side comparison of a few named stocks, without building a basket ».
- **Questions d'élagage** : la question `keep_card_*` d'une carte de panier rappelle qu'elle reste pertinente tant que la discussion porte sur ce panier, pour éviter qu'un suivi (« et la vol 90 j ? ») ne l'élague.
- **Itération** : on lance `eval-routing`, on corrige les libellés, puis on relance. Les seuils ne changent que si l'évaluation le justifie, et la décision est notée dans `backend/README.md`.

### 9. Jeu d'évaluation et commande
- **Jeu** : `backend/evals/routing_structurer.jsonl`, une ligne par demande, au format `{state, questions, expected}` lu par `laya.train.read_data`. `state` est l'état de routage réel, construit par le code du service et figé dans le fichier ; `expected` donne l'intention et, pour les suivis, `keep_card_*` attendu à 1.
- **Métadonnées** : un champ `meta` (mode de panier attendu, catégorie) que `laya-train` ignore. Il faudra vérifier pendant l'implémentation que `read_data` tolère ce champ ; sinon, on le met dans un fichier jumeau.
- **Couverture** : une trentaine de demandes, réparties entre paniers de valeurs citées, paniers par critères, suivis et modifications de panier, comparaisons pièges, screenings des baisses, macro, analyse d'une valeur, et lecture technique (intention `technical_analysis`).
- **Commande** : `python -m app.cli eval-routing [--file …]`. Elle appelle `system_one_client(settings).decide` sur chaque ligne et affiche le taux d'intentions correctes, le taux de `keep_card` correct, la liste des erreurs et la durée moyenne par appel. Le code de sortie est non nul si le moteur est injoignable.
- **Tests** : les tests `pytest` couvrent la commande avec un faux client. L'évaluation réelle n'est jamais lancée par la suite de tests.

## Risks / Trade-offs

- [Le premier panier par critères peut demander 15 fetchs, environ 15 à 30 s] → la télémétrie affiche chaque étape `data_fetching`. Les fetchs restent séquentiels pour ménager Yahoo, et le cache sert les tours suivants.
- [Le verdict de fondamentaux utilise des seuils uniformes, et banques et assurances ont une dette/fonds propres et des marges atypiques] → le détail des tests reste visible, et un test inconnu ne compte pas. Des seuils par secteur sont hors périmètre.
- [Le profil structureur peut pousser Laya vers `basket` pour une comparaison] → le jeu d'évaluation contient des comparaisons pièges, et le mode « valeurs citées » exige que Laya ait choisi `basket`.
- [Clôtures non ajustées des dividendes : le drawdown d'une valeur à fort dividende paraît plus profond qu'en rendement total] → c'est la convention prix des sous-jacents structurés. L'infobulle de la colonne le précise.
- [La série `max` est plus lourde à stocker, jusqu'à environ 10 000 points pour une valeur ancienne] → cela fait quelques centaines de Ko en JSON, une fois par valeur et par 24 h. Le volume reste acceptable en SQLite.

## Migration Plan

Aucune migration de schéma : les nouvelles séries vont dans `on_demand_cache` sous la clé `history_long:{ticker}:max`. Les vues sauvegardées existantes restent valides : on ajoute des cartes au catalogue, sans en retirer.

## Open Questions

- Le format exact accepté par `laya.train.read_data` pour `expected` sur un `choice`, nom d'option ou index, sera vérifié à l'écriture du jeu. Cela ne change ni les specs ni les tâches.
