# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- `structurer.py` (change `add-product-structurer`, implémenté, à archiver avant celui-ci) simule un produit en un appel : `simulate_paths` (GBM neutre au risque, graine 42, 5 000 trajectoires, tirages pas à pas observation par observation), `cashflows` (paiements des quatre mécanismes sur des `Paths`), `_fair` (coupon au pair linéaire `(100 − A) / B`) et `structure` (term sheet, stress, payoff).
- `simulate_paths` accepte déjà `vol_mult`, `corr_shift`, `rate_shift` et `shock`, et les stress partagent les tirages du central.
- `TerminalTools.product_market` construit les `MarketInputs` (vol 252 j, dividende, corrélation du panier, taux selon la devise **et la maturité** : Trésor 2, 5 ou 10 ans en USD).
- L'historique complet (`max`) de chaque valeur d'un panier est déjà en cache (`long_series`), téléchargé avec `auto_adjust=False` : la clôture est ajustée des divisions mais pas des dividendes, ce qui correspond au rendement prix d'un sous-jacent de produit.
- Les cartes du produit portent `productId`, `basketId` et `params`. `PRODUCT_CARD_TYPES` sert à la fois à reconnaître un ajustement de produit, à forcer la sélection (`ALWAYS_KEPT["structuring"]`) et à remplacer les cartes sur place (`_rebuilt_product`).

## Goals / Non-Goals

**Goals :**
- Chiffres strictement cohérents entre cartes : la cellule centrale de la grille, le central des sensibilités et le coupon trouvé par le solveur égalent exactement ceux de la term sheet recalculée.
- Aucune nouvelle source de données, aucun appel réseau pendant le tour.
- Temps de calcul ajouté de l'ordre de quelques secondes dans le pire cas.

**Non-Goals :**
- Accélérer le moteur (quasi-Monte Carlo, réduction de variance, parallélisme).
- Persister les résultats d'analyse : ils se recalculent avec le produit.

## Decisions

### 1. Un module pur à côté du moteur
`backend/app/product_analytics.py` (numpy, sans cache ni I/O) contient `pricing_grid`, `solve`, `sensitivities` et `backtest`. Il appelle `simulate_paths`, `cashflows` et `_fair` de `structurer.py` plutôt que de les dupliquer : les paiements du backtest et de la grille sont donc, par construction, ceux de la term sheet.
- *Alternative écartée* : tout mettre dans `structurer.py`. Le module passerait 900 lignes et mêlerait pricing et analyses.

Seule retouche de `structurer.py` : `Paths` gagne `min_levels` (trajectoires × observations), le minimum du panier agrégé depuis le départ à chaque observation, rempli seulement pour une barrière américaine. `touched` reste calculé comme aujourd'hui et vaut `min_levels[:, -1] < barrière`. Ce minimum cumulé permet de tester plusieurs barrières et plusieurs maturités sur les mêmes trajectoires : pour `k` observations, la barrière est touchée si `min_levels[:, k − 1] < barrière`.

### 2. Les mêmes tirages pour toutes les cellules : une simulation tronquée
`simulate_paths` tire ses chocs observation par observation (et sous-pas par sous-pas). À fréquence égale, les `k` premières observations d'une simulation de 60 mois sont donc **identiques au bit près** à une simulation de `k` observations, à condition que le taux soit le même. La grille simule une fois à la maturité la plus longue, puis tronque `levels[:, :k]` (et `min_levels[:, :k]` pour la barrière américaine) pour chaque colonne ; chaque ligne de barrière ne relance que `cashflows`, qui est vectorisé et coûte quelques millisecondes.
- *Alternative écartée* : 25 simulations indépendantes. Plus lent, et les cellules ne partageraient pas leurs tirages : la grille serait bruitée et la cellule centrale ne garantirait pas l'égalité exacte avec la term sheet.

### 3. Un taux par maturité : une simulation par taux distinct
Le taux USD dépend de la maturité (2, 5 ou 10 ans), et il entre dans la dérive. Une seule simulation tronquée donnerait donc, pour une colonne à 60 mois, un autre chiffre que la term sheet du même produit. Le module reçoit `rates: dict[int, float]` (maturité en mois → taux continu), calculé par `TerminalTools.risk_free_rate` pour chaque maturité candidate. Il regroupe les maturités par taux et lance une simulation tronquée par groupe : au plus 3 en USD, 1 en EUR ou au taux de repli.

### 4. Axes de la grille
- Lignes : la valeur du produit (barrière de protection, ou plancher de la note) puis ±5 et ±10 points. Si une valeur sort des bornes (`BOUNDS`), toute la série glisse pour rester dedans et garder 5 valeurs.
- Colonnes : la maturité du produit puis ±12 et ±24 mois, avec le même glissement dans 12 à 96 mois. Des écarts de 12 mois restent des multiples de toutes les périodes, donc chaque colonne garde un nombre entier d'observations.
- Phoenix : la barrière de coupon reste celle du produit. Une ligne de protection au-dessus de la barrière de coupon est calculée telle quelle, comme le permet déjà `resolve_terms`.
- Cellule : `fair` et `loss_probability`. `fair` nul ou négatif donne un tiret.

### 5. Solveur : balayage exhaustif plutôt que dichotomie
Le solveur évalue **toutes** les valeurs candidates sur les mêmes trajectoires, puis retient la plus protectrice qui atteint la cible :
- barrière de protection ou de coupon : chaque point entier de ses bornes (au plus 91 appels à `cashflows`) ; pour le Phoenix, la barrière de coupon ne dépasse pas la barrière de rappel ;
- maturité : chaque multiple de la période de 12 à 96 mois, via la simulation tronquée et les groupes de taux (décisions 2 et 3) ;
- plancher de la note : chaque point entier de 50 à 100.

Le balayage ne suppose pas que le coupon soit monotone dans le paramètre. Il donne un résultat entier exact et coûte peu. Il fournit aussi le meilleur résultat quand la cible est hors d'atteinte.
- *Alternative écartée* : dichotomie. Plus fragile (monotonie supposée, palier de bruit de Monte Carlo), et elle ne fournit pas le meilleur résultat atteignable.

Une fois la valeur trouvée, le service rejoue l'ajustement existant (`_rebuilt_product`) avec `{paramètre: valeur, couponRateAnnualPct: cible}` (sans coupon pour la note, qui n'en a pas). Comme la graine, la grille et le taux sont les mêmes, la term sheet recalculée montre exactement le coupon au pair trouvé par le solveur.

### 6. Lecture de la demande de résolution
`ProductSolve { parameter: "protection_barrier_pct" | "coupon_barrier_pct" | "maturity_months" | "capital_protection_floor_pct" | null, targetPct: float }` est ajouté à `RequestReading` (`product_solve`, nouveau produit) et à `CanvasEdit` (`product_solve`, produit affiché).

**Lecture en trois appels** (constaté à l'essai réel) : avec les paramètres produit, un schéma de lecture unique (46 propriétés) dépasse la grammaire que l'API accepte en sortie structurée stricte (« compiled grammar is too large »). La lecture devient trois appels parallèles au modèle léger, chacun avec son prompt :
- `CanvasReading` : modifications des cartes affichées (`CardEdit`, sans les termes d'un produit) et `needs_new_analysis` ; pas d'appel sans carte affichée ;
- `ScreenReading` : screening et panier ;
- `ProductReading` : `product_edit` (carte du produit affiché, termes changés et/ou résolution), `product_params` et `product_solve` d'un nouveau produit.

`merge_reading` les fusionne dans `RequestReading`, que le reste du tour lit sans changement ; un produit affiché à ajuster, seule modification, ne demande pas de nouvelle analyse. Une partie qui échoue garde ses valeurs par défaut. Filet en Python : une résolution lue comme nouvelle demande, sans valeur citée ni autre mécanisme, porte sur le produit affiché s'il est seul. Un test borne à 20 propriétés chaque schéma de lecture (le plus gros validé contre l'API). À chaud, les trois appels répondent en 2 à 4 s ; le premier appel après un changement de schéma compile la grammaire (jusqu'à environ 50 s, une fois). `parameter` nul vaut barrière de protection, ou plancher pour la note. Un paramètre sans objet pour le mécanisme est refusé par Python avec un motif, sans appel de modèle supplémentaire.
- Nouveau produit avec résolution : le service simule le produit demandé, lance la résolution, puis reconstruit le produit avec la valeur trouvée avant d'émettre les cartes. Si la cible est hors d'atteinte, il garde le produit demandé et ajoute une note.
- *Alternative écartée* : un champ `solveFor` dans `ProductParams`. Il se propagerait dans `explicit_params`, `term_changes` et les paramètres relus des cartes, alors que ce n'est pas un terme du produit.

### 7. Sensibilités : des données de marché modifiées
Le module construit des `MarketInputs` modifiés : vols ±0,02 (au moins 0,01), dividendes ±0,005 (au moins 0), une vol à +0,02 pour un seul sous-jacent. Il utilise `corr_shift=±0.10` pour la corrélation (bornée comme pour les stress). `simulate_paths` ne change pas. Même graine pour toutes : les écarts mesurent le paramètre, pas le bruit.
Coût par tour : 6 + n simulations à la maturité du produit, plus 1 à 3 pour la grille. Mesures (tâche 1.6, worst-of de 3 valeurs, 5 000 trajectoires), analyses seules, term sheet en plus :
- Phoenix 3 ans trimestriel, barrière européenne : grille 0,06 s, sensibilités 0,13 s, backtest 0,10 s (1 510 lancements sur 32 ans) ;
- Phoenix 3 ans trimestriel, barrière américaine : grille 0,25 s, sensibilités 0,9 s ;
- pire cas, Phoenix 8 ans mensuel à barrière américaine (480 sous-pas) : grille 0,9 s, sensibilités 3,6 s, backtest 0,9 s, soit 5,4 s (la term sheet seule prend 1,8 s).

Pour y arriver, `structurer.py` agrège le worst-of et le best-of colonne par colonne, et sur les log-performances avant l'exponentielle (exp(min) = min(exp)). Les résultats sont identiques au bit près, vérifiés sur dix configurations. Le repli à 2 000 trajectoires n'est pas appliqué : il dégraderait la précision de tous les produits pour gagner environ 0,5 s sur le seul pire cas, qui est atypique (une barrière américaine porte d'ordinaire sur 1 à 3 ans). Le tout tourne dans le thread de `_product`.

### 8. Backtest
- **Données** : `TerminalTools.product_closes(built)` lit `long_series` de chaque sous-jacent et rend les dates communes et la matrice des clôtures (séances × sous-jacents). Rien n'est téléchargé : le panier a déjà demandé l'historique `max`.
- **Lancements** : première séance commune de chaque semaine ISO. **Observations** : date de lancement plus `k` périodes en mois calendaires (jour ramené au dernier jour du mois si besoin), puis première séance commune à partir de cette date (`numpy.searchsorted`). Un lancement n'est retenu que si sa dernière observation tombe au plus tard à la dernière séance commune.
- **Paiements** : le module construit des `Paths` historiques : `levels` (lancements × observations) = performance agrégée selon le mode de panier ; `touched` = minimum quotidien du panier agrégé entre le lancement et la maturité, sous la barrière (américaine). Il appelle ensuite `cashflows(terms, paths, rate=0.0)` : remboursement, coupons unitaires, rappel, vie, protection perdue. Total remboursé = `redemption + coupon × unit`.
- **Indicateurs** : ceux de la spec. Le rendement annualisé moyen est la moyenne de `(total − 100) / vie`, en % par an, simple. La vie est la durée théorique (mois / 12), comme dans la simulation.
- **Comparaison** : les probabilités simulées viennent de la term sheet (`ProductStats`), au même coupon de référence.
- **Seuil** : 52 lancements, soit un an de lancements hebdomadaires. En dessous, le module rend un motif au lieu d'un résultat.
- **Frise** : un point par lancement `(date, total, issue)`. Elle reste dans la carte et n'entre pas dans les faits du Structureur.

### 9. Cartes, identifiants, sélection
- `BacktestCard`, `PricingGridCard`, `SensitivityCard` héritent de `ProductCardBase`. Leurs identifiants sont `<productId>-backtest`, `-grid` et `-sensitivity`.
- Elles rejoignent `PRODUCT_CARD_TYPES`. Viser n'importe quelle carte d'un produit pour un ajustement fonctionne donc, `ALWAYS_KEPT["structuring"]` les inclut, et `_rebuilt_product` les remplace par type.
- `_rebuilt_product` : si une carte affichée n'a plus d'équivalent frais (backtest devenu incalculable), elle est retirée et la réponse donne le motif. Une carte absente du canvas n'est pas ajoutée par un ajustement (voir Risks).
- Ordre : après la `ScenarioStressCard`, on place le backtest, la grille, puis les sensibilités. La term sheet reste en tête.
- `product_agent_facts` ajoute `backtest` (indicateurs et comparaison, sans frise), `grid` (axes et cellules) et `sensitivities`. La routine du Structureur mentionne l'écart entre simulé et historique et le sous-jacent qui fait le prix.

### 10. Rendu (`DESIGN.md` à compléter dans la même tâche)
- Badge « Simulation indicative » pour la grille et les sensibilités, « Backtest historique » pour le backtest.
- Grille : carte de chaleur non jugeante, comme celle des corrélations : teinte `--series-1` jusqu'à 28 % selon le coupon dans l'étendue de la grille. Le coupon est en Texte 1 tabulaire, la probabilité de perte en micro Texte 3. La case du produit a un filet Texte 1, une cellule sans valeur affiche « — ».
- Sensibilités : tableau de six lignes, puis tableau par sous-jacent trié par écart décroissant. Le premier sous-jacent est marqué « fait le prix ». Les écarts défavorables à l'investisseur (valeur plus basse) sont en `--down`, les favorables en `--up`, le coupon au pair sans couleur.
- Backtest : bandeau d'indicateurs, tableau « Simulé · Historique », puis frise en nuage de points de 3 px : rappelé en `--up`, échu sans perte en Texte 2, perte en `--down`, nominal en pointillé Filet fort. Infobulle avec la date, le total et l'issue. « Voir les données » déplie le tableau.

## Risks / Trade-offs

- [Biais du survivant : les constituants d'aujourd'hui ont survécu] → Mise en garde sur la carte. Pas de correction : il faudrait des compositions historiques que le projet n'a pas.
- [Lancements hebdomadaires qui se chevauchent : 900 lancements ne sont pas 900 expériences indépendantes] → Mise en garde sur la carte. La période couverte est affichée pour que le lecteur juge de la profondeur réelle.
- [Coupon d'aujourd'hui appliqué au passé : en 2008 le coupon proposé aurait été bien plus haut] → Mise en garde. Les coupons historiques sont hors périmètre.
- [Paniers multi-marchés : les séances communes sautent les jours fériés d'un seul marché, et une barrière américaine peut manquer un plus bas] → Effet faible, accepté.
- [Pire cas d'une barrière américaine longue : 6 + n + 3 simulations à sous-pas hebdomadaires, environ 5,4 s d'analyses mesurées sur 8 ans mensuel] → Accepté (décision 7). Si cela devient gênant, la piste est de lancer les simulations des sensibilités en parallèle (numpy libère le GIL), sans changer les chiffres.
- [Un ajustement n'ajoute pas une carte qui n'était pas affichée : un backtest devenu calculable après raccourcissement de la maturité n'apparaît qu'au tour de structuration suivant] → Accepté pour garder la règle simple « l'ajustement remplace ce qui est affiché » et respecter une carte retirée par l'utilisateur.
- [Grille et solveur sur une maturité qui change de taux USD (36 → 60 mois : Trésor 2 ans → 5 ans)] → Traité par la décision 3.

## Migration Plan

Pas de migration : aucune donnée persistée. Les vues sauvegardées avant ce change gardent leurs trois cartes de produit. Un ajustement les recalcule sans ajouter les nouvelles cartes (décision 9).
