# Design

> Les specs (`specs/basket-analytics`, `specs/ai-terminal`, `specs/agent-visuals`) ont la priorité sur ce document.
>
> Ce change se fonde sur `add-specialist-agents` et `add-agent-visuals`, archivés le 2026-12-03.

## Context

Ce qui existe déjà (voir proposal.md pour la motivation) :

- **Pipeline d'un tour** (`terminal_service.py`). System One (Laya par défaut) décide en un appel l'intention (`Choice`), les spécialistes et les fetchs (`Noul`), et le maintien de chaque carte. En parallèle, le modèle léger Claude lit la demande face au canvas (`RequestReading` : modifications, screening des baisses et ses paramètres). Viennent ensuite les outils, les spécialistes, la sélection des cartes (`JevUISelector`) et, en parallèle, le choix des visuels de chaque spécialiste, puis la validation.
- **Panier du screening** : lors d'un `drop_screen`, le Financial Analyst s'exécute d'abord et retient un panier. `_basket_history` récupère 1 an de clôtures de ses valeurs (`fetch_plan(basket, False, "1y")`), puis les autres spécialistes s'exécutent avec `facts["basket"]`, et le Technical Analyst avec les indicateurs du panier.
- **Visuels** (`visual_grammar.py`, `visual_library.py`) :
  - le jeu `basket` existe déjà : il a les champs du catalogue du Screener (`STOCKS`), comme `stocks` et `peers` ;
  - la carte de chaleur (`heatmap`) ne sert qu'au DCF : `ResolvedMatrix` a des lignes et colonnes numériques (WACC, croissance) et une référence (dernière clôture) qui fixe la couleur ;
  - la limite de la carte de chaleur est de 7 × 7 ;
  - 12 modèles intégrés : Market Strategist 3, Financial Analyst 6, Technical Analyst 3. Le spécialiste montre toujours le mieux classé qui a des données, puis un second s'il atteint 0,5.
- **Données en cache** :
  - l'univers (`universe_quotes`) porte `vol10/30/50`, `perf1m/3m`, l'écart au plus haut et au plus bas 52 semaines, la capitalisation en euros, le rendement et la prochaine publication ;
  - les fiches approfondies portent croissances, marges, ROE, dette/fonds propres et free cash flow ;
  - les séries longues sont `history_long:{ticker}:{1y|2y|5y}` dans `on_demand_cache` (`LONG_PERIODS`), récupérées par `download_history(ticker, period)`.
- **Modification du canvas** (`terminal_edit.py`) : retirer ou ajouter des lignes sur une copie de la carte, revalidée avec le même `id`, sans agent.
- **Laya** : le modèle `multilingual` sur CPU met quelques centaines de ms par appel. Les seuils (0,45 pour l'élagage, 0,5 pour l'inclusion et le second visuel, 0,6 pour la création d'un modèle) n'ont jamais été recalés sur Laya.

## Goals / Non-Goals

**Goals :**
- Tous les chiffres du panier sont calculés dans un module pur, testable sans réseau ni LLM.
- Un panier construit coûte au plus un appel Yahoo par valeur, puis rien pendant 24 h.
- Un seul « panier » dans le code : celui du screening ou celui construit, transmis aux spécialistes et aux visuels par le même chemin (`facts["basket"]`).
- Aucune carte graphique dédiée : les visuels du panier sont des modèles de la bibliothèque.
- Le réglage de Laya est mesurable : on change les questions et on relance l'évaluation.

**Non-Goals :**
- Ré-entraîner les poids de Laya. Le jeu d'évaluation est seulement écrit dans un format réutilisable plus tard par `laya-train`.
- Ajouter numpy : 10 séries d'environ 250 points se traitent en Python pur en quelques millisecondes.
- Changer le screening des baisses : son panier garde 1 an de clôtures, sans métriques de panier ni matrice.

## Decisions

### 1. Un module pur `basket.py`
Il reçoit des séries `[(date, close)]` et des `ScreenerStock`, et renvoie des modèles Pydantic. Il ne lit ni cache ni réseau. Il contient : l'alignement des dates, les rendements logarithmiques quotidiens et hebdomadaires (clôture du dernier jour de bourse de chaque semaine ISO), les volatilités, la matrice de corrélation, la volatilité équipondérée (`√(wᵀ Σ w)` avec `w = 1/n`), le plus haut historique, les drawdowns, le range 52 semaines, le verdict de fondamentaux et la sélection gloutonne.
`TerminalTools` fait le lien avec le cache.
*Alternative écartée* : tout mettre dans `terminal_tools.py`, déjà long et lié au cache, ce qui rend les calculs plus durs à tester.

### 2. Historique `max` pour un panier construit seulement
On ajoute `max` à `LONG_PERIODS`. Un panier construit lit la série la plus longue disponible (`max`, sinon `5y`, puis `2y`, puis `1y`), avec la même fraîcheur de 24 h. Un seul appel par valeur couvre le plus haut historique, les drawdowns 5 ans, la volatilité 1 an et les corrélations hebdomadaires sur 2 ans. Les indicateurs techniques et le jeu `history` en lisent les 260 dernières séances.
Le screening des baisses garde `1y` (`BASKET_HISTORY`), comme demandé.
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

### 5. Lecture des paramètres et ordre du tour
Laya décide l'intention `basket`. `RequestReading` gagne `basket_params` (nombre, marchés, secteurs, `vol30` minimale et maximale, `solid_fundamentals`, `correlation: low|high|any`, `include`, `exclude`), rempli dans le même appel que la lecture existante, sans appel de plus.
Le mode se déduit :
- au moins 2 valeurs citées → panier de valeurs citées ;
- sinon → panier par critères, les valeurs citées entrant dans `include` ;
- une demande qui modifie une `BasketCard` passe par le chemin `canvas_edit` existant.

`wants_screen` garde la priorité, conformément à la spec.
Pour l'intention `basket`, le panier est composé par les outils **avant** les spécialistes (pas de vague du Financial Analyst comme au screening), et `financial_analyst` est ajouté aux spécialistes s'il manque. Tous les spécialistes s'exécutent ensuite en parallèle avec `facts["basket"]`, `facts["basket_metrics"]` (agrégats) et `facts["correlation"]` ; le Technical Analyst reçoit les indicateurs des valeurs du panier, comme au screening.

### 6. Jeux de données `basket` et `correlation`
- **`basket`** reste un jeu de lignes par ticker. Son `DatasetDef` devient `STOCK_FIELDS` plus `vol90`, `vol252`, `fromAllTimeHigh`, `maxDrawdown1y`, `maxDrawdown5y` et `range52w`. Pour un panier construit, `vol30` est la volatilité calculée sur la même série que `vol90` et `vol252`, pour que les trois soient cohérentes. Pour le panier du screening, les champs propres au panier valent `null` : un modèle qui les lit n'a pas de données et n'est pas produit (règle existante).
- **`correlation`** (nouveau) : `{ basketId, tickers, matrix, method, window, observations }`, liable au seul `kind` `heatmap`, sans encodage ni vue, comme le DCF.
- **Carte de chaleur** : `ResolvedMatrix` gagne `rowLabels` et `columnLabels` (texte, ici les tickers), une `scale` (`reference` pour le DCF, `diverging` pour la corrélation) et une `caption` (« Rendements quotidiens · 1 an »). La limite passe à 10 × 10 ; le DCF (5 × 5) n'est pas touché.
- **Couleurs de la corrélation** : la corrélation n'a pas de sens favorable (une forte corrélation réduit le risque worst-of mais aussi la diversification). La spec `agent-visuals` réserve les couleurs de connotation aux modèles qui déclarent un sens : on utilise donc des couleurs d'identité, `--series-1` pour ρ > 0 et `--series-2` pour ρ < 0, teintées jusqu'à 28 % selon |ρ| (la teinte maximale du DCF), la valeur en chiffres tabulaires dans chaque case et un filet Texte 1 sur la diagonale.

### 7. Modèles intégrés de panier et visuel imposé
Trois modèles intégrés dans `BUILTIN_TEMPLATES` :
- « Corrélations du panier » (Financial Analyst) : `heatmap`, jeu `correlation`. Phrase d'usage : « Corrélations deux à deux d'un panier de sous-jacents : dispersion et risque worst-of ».
- « Volatilités du panier » (Financial Analyst) : `bar`, jeu `basket`, séries `vol30`, `vol90`, `vol252`, sans sens.
- « Plus haut historique et drawdowns » (Technical Analyst) : `bar`, jeu `basket`, séries `fromAllTimeHigh`, `maxDrawdown1y`, `maxDrawdown5y`, sens `higher_is_better`.

Pour un panier construit, `_visual_cards` place « Corrélations du panier » en tête des modèles classés du Financial Analyst si la matrice a au moins une corrélation connue hors diagonale ; le second visuel suit la règle existante (seuil 0,5). Les questions `show_<id>` restent posées : elles classent les autres modèles.
*Alternative écartée* : laisser le classement décider. Un structureur attend la matrice à chaque panier, et une question System One mal calibrée suffirait à la masquer.

### 8. `BasketCard`
- `basketId`, `criteria` (liste de libellés en clair, vide pour un panier de valeurs citées) et `mode` ;
- `aggregates` : les champs de la spec « Agrégats du panier » ;
- `rows` : une par valeur. Identité, capitalisation en euros, devise, `vol30/90/252`, verdict et détail des six tests (`pass | fail | unknown`), plus haut historique et sa date, écart au plus haut, `maxDrawdown1y/5y`, `historyStart`, `range52w`, repères, rendement, prochaine publication.

Elle est rendue en tableau, avec un bandeau d'agrégats au-dessus et le détail des tests en infobulle sur le verdict. C'est un tableau de valeurs : `STOCK_TABLE_ORDER` devient `DropScreenCard`, `BasketCard`, `FundamentalsTableCard`, et la capitalisation vient en première colonne d'indicateurs. Sa nature est `facts`. Son `CARD_PURPOSE` est rédigé pour Laya en vocabulaire de structureur (« worst-of », « dispersion »).

### 9. Modification d'un panier
`ROWS` déclare `BasketCard`. Pour une `BasketCard`, `apply_edit` ne copie pas les lignes : il recalcule le panier depuis la nouvelle liste de tickers par l'outil de panier. Un « remplace X par Y » est lu comme `remove_rows: [X]` plus `add_rows: [Y]`, et la position de X est conservée.
Les visuels du panier sont recalculés sans agent : une `AgentVisualCard` qui lit `basket` ou `correlation` porte le `basketId` de son panier. À la modification, chaque visuel du canvas qui porte ce `basketId` est résolu de nouveau avec son modèle (relu dans la bibliothèque par `templateId`) contre les faits recalculés, et renvoyé avec le même `id`. Un visuel qui n'a plus de données est retiré.
Le chemin `canvas_edit` peut désormais émettre `data_fetching` avant `card_ready`, pour les historiques des valeurs ajoutées.

### 10. Réglage de Laya par les questions
- **Profil** : `USER_PROFILE = "Equity structurer who builds baskets of underlyings for structured products (autocalls, reverse convertibles) and cares about volatility, correlation, fundamentals strength and drawdowns."` Il est ajouté à l'état JSON du routage et de la sélection. C'est une constante, sans réglage dans l'interface : le Terminal n'a qu'un type d'utilisateur.
- **Intention `basket`**, avec un libellé qui la distingue de `comparison` : « Build, show or adjust a basket of underlyings for a structured product, by naming stocks or by criteria (volatility, correlation, sectors, fundamentals) ». Le libellé de `comparison` devient « Side-by-side comparison of a few named stocks, without building a basket ».
- **Questions d'élagage** : la question `keep_card_*` d'une `BasketCard` ou d'un visuel de panier rappelle qu'elle reste pertinente tant que la discussion porte sur ce panier, pour éviter qu'un suivi (« et la vol 90 j ? ») ne l'élague.
- **Itération** : on lance `eval-routing`, on corrige les libellés, puis on relance. Les seuils ne changent que si l'évaluation le justifie, et la décision est notée dans `backend/README.md`.

### 11. Jeu d'évaluation et commande
- **Jeu** : `backend/evals/routing_structurer.jsonl`, une ligne par demande, au format `{state, questions, expected}` lu par `laya.train.read_data`. `state` est l'état de routage réel, construit par le code du service et figé dans le fichier ; `expected` donne l'intention et, pour les suivis, `keep_card_*` attendu à 1.
- **Métadonnées** : un champ `meta` (mode de panier attendu, catégorie) que `laya-train` ignore. Il faudra vérifier pendant l'implémentation que `read_data` tolère ce champ ; sinon, on le met dans un fichier jumeau.
- **Couverture** : une trentaine de demandes, réparties entre paniers de valeurs citées, paniers par critères, suivis et modifications de panier, comparaisons pièges, screenings des baisses, macro, analyse d'une valeur, et lecture technique (intention `technical_analysis`).
- **Commande** : `python -m app.cli eval-routing [--file …]`. Elle appelle `system_one_client(settings).decide` sur chaque ligne et affiche le taux d'intentions correctes, le taux de `keep_card` correct, la liste des erreurs et la durée moyenne par appel. Le code de sortie est non nul si le moteur est injoignable.
- **Tests** : les tests `pytest` couvrent la commande avec un faux client. L'évaluation réelle n'est jamais lancée par la suite de tests.

## Risks / Trade-offs

- [Le premier panier par critères peut demander 15 fetchs, environ 15 à 30 s] → la télémétrie affiche chaque étape `data_fetching`. Les fetchs restent séquentiels pour ménager Yahoo, et le cache sert les tours suivants.
- [Le verdict de fondamentaux utilise des seuils uniformes, et banques et assurances ont une dette/fonds propres et des marges atypiques] → le détail des tests reste visible, et un test inconnu ne compte pas. Des seuils par secteur sont hors périmètre.
- [Le profil structureur peut pousser Laya vers `basket` pour une comparaison] → le jeu d'évaluation contient des comparaisons pièges, et le mode « valeurs citées » exige que Laya ait choisi `basket`.
- [Le visuel imposé prend une des deux places du Financial Analyst] → il reste une place, et la `BasketCard` porte déjà volatilités et verdicts. Si l'usage montre que la place manque, on montera la limite pour les paniers dans un change dédié.
- [Deux sens du mot « panier » dans le code : retenu par le screening, ou construit] → ils partagent `facts["basket"]` et le jeu `basket`. Seul le panier construit a `basket_metrics`, `correlation` et des champs de panier non nuls, et le visuel imposé ne vaut que pour lui.
- [Clôtures non ajustées des dividendes : le drawdown d'une valeur à fort dividende paraît plus profond qu'en rendement total] → c'est la convention prix des sous-jacents structurés. L'infobulle de la colonne le précise.
- [La série `max` est plus lourde à stocker, jusqu'à environ 10 000 points pour une valeur ancienne] → cela fait quelques centaines de Ko en JSON, une fois par valeur et par 24 h. Le volume reste acceptable en SQLite.

## Migration Plan

Aucune migration de schéma : les nouvelles séries vont dans `on_demand_cache` sous la clé `history_long:{ticker}:max`. Les trois modèles intégrés vivent dans le code (`BUILTIN_TEMPLATES`), sans écriture en base. Les vues sauvegardées existantes restent valides : on ajoute une carte au catalogue et des champs facultatifs (`basketId` d'un visuel, libellés et échelle d'une matrice), sans en retirer.

## Open Questions

- Le format exact accepté par `laya.train.read_data` pour `expected` sur un `choice`, nom d'option ou index, sera vérifié à l'écriture du jeu. Cela ne change ni les specs ni les tâches.
