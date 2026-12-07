# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Le panier construit (`basket-analytics`) fournit déjà, pour 2 à 10 valeurs de l'univers : l'historique complet (`max`), les volatilités 30, 90 et 252 jours, la matrice de corrélation (quotidienne, ou hebdomadaire quand l'Asie se mêle à l'Europe ou aux États-Unis, 60 rendements communs au moins), le rendement du dividende, la carte « Panier », le visuel « Corrélations du panier » et la modification sur place. Le Structureur part de là : il ne récupère ni ne recalcule rien de ce que le panier sait déjà.

Révision du 2026-12-04 : la première version de ce change datait d'avant le panier construit (historiques 2 ans, matrice de corrélation propre, agent qui fixait tous les paramètres). Elle est remplacée par celle-ci.

## Goals / Non-Goals

**Goals :**
- Dire ce que vaut un produit sur un panier réel : coupon au pair, probabilités, profil de remboursement, sensibilités.
- Reproductibilité exacte (graine fixe) et transparence sur les hypothèses (valeurs par défaut nommées, avertissement).
- Trois cartes sobres, conformes à `DESIGN.md`, en plus de la carte « Panier ».

**Non-Goals :**
- Modèle à volatilité locale ou stochastique, calibration sur des options cotées.
- Persistance dédiée des produits.

## Decisions

### 1. Le tour de structuration réutilise le panier construit
- Intention `structuring` décidée par System One. Le tour lit la demande avec le modèle léger (paramètres du panier et du produit), puis compose les sous-jacents par le même chemin que l'intention `basket` : au moins deux valeurs citées, panier de ces valeurs ; sinon panier par critères.
- Exception : `basketMode = "single"` (ou une seule valeur citée sans critère de panier) retient la première valeur citée, sans carte « Panier » ; ses données viennent de la même analyse (`build_basket` sur une valeur).
- Spécialistes : Structureur et Financial Analyst toujours activés (le Financial Analyst juge le panier et montre la matrice de corrélation, comme pour `basket`). Le Structureur n'a pas de question `needs_structurer` : seule l'intention l'active.

### 2. Paramètres et valeurs par défaut
Le modèle léger remplit `product_params` (champs nuls quand la demande ne les donne pas). Python complète avec les défauts du mécanisme et liste dans la term sheet les champs pris par défaut.

| Paramètre | Phoenix | Athena | BRC | Note protégée |
|---|---|---|---|---|
| Maturité | 36 mois | 36 mois | 12 mois | 60 mois |
| Observations | trimestrielles | annuelles | trimestrielles | à maturité |
| Barrière de rappel | 100 % | 100 % | — | — |
| Dégressivité par observation | 0 | 0 | — | — |
| Barrière de coupon | 70 % | — | — | — |
| Effet mémoire | oui | — | — | — |
| Barrière de protection | 60 % | 60 % | 60 % | — |
| Observation de la barrière | à maturité | à maturité | à maturité | — |
| Plancher | — | — | — | 100 % |

Panier : `worst_of` par défaut dès deux valeurs, `single` pour une seule.

### 3. Paiements (en % du nominal, performance `X_t` = niveau du panier / niveau initial)
- `worst_of` : min des performances ; `best_of` : max ; `equally_weighted` : moyenne ; `single` : la valeur.
- **Phoenix**, à chaque observation `k` : si `X ≥ rappel_k` (rappel = barrière − (k − 1) × dégressivité, rappel possible jusqu'à l'avant-dernière observation), coupon de la période (plus les coupons manqués si mémoire) et 100 %, fin. Sinon, coupon si `X ≥ barrière de coupon` (plus les manqués si mémoire). À maturité sans rappel : 100 % si la barrière de protection n'est pas franchie, sinon `100 × X_T` (plafonné à 100 %).
- **Athena** : au rappel à l'observation `k`, 100 % + `k` coupons ; à maturité sans rappel : 100 % + tous les coupons si `X_T ≥ barrière de rappel`, 100 % si la protection tient, sinon `100 × X_T`.
- **BRC** : coupon à chaque observation, sans condition ; à maturité, 100 % si la protection tient, sinon `100 × min(X_T, 1)`.
- **Note protégée** : `plancher + participation × max(X_T − 1, 0)`.
- Barrière franchie : `X_T` sous la barrière (européenne) ou un point de la trajectoire sous la barrière (américaine, observation hebdomadaire approchée).

### 4. Données de marché
- Niveau initial : dernière clôture de l'historique complet ; volatilité : `vol252` de la ligne du panier ; dividende : rendement du dividende (0 si inconnu) ; corrélation : matrice du panier.
- Volatilité ou corrélation inconnue : pas de simulation, note qui nomme la valeur ou la paire.
- Devise du produit : celle de la première valeur, sans ajustement quanto. Taux sans risque : USD, le rendement du Trésor américain le plus proche de la maturité (`us2y`, `us5y`, `us10y`) ; EUR, le taux de dépôt de la BCE (`ecb-deposit`) ; autre devise ou taux absent, 3,0 % et une note.
- Matrice non définie positive (corrélations calculées paire par paire) : valeurs propres négatives ramenées à zéro, puis diagonale remise à 1.

### 5. Simulation
- Mouvement brownien géométrique neutre au risque : dérive `r − q_i − σ_i²/2`, chocs corrélés par Cholesky, `numpy.random.default_rng(42)`, 5 000 trajectoires.
- Pas : les dates d'observation (barrière européenne) ; pour une barrière américaine, des sous-pas hebdomadaires approchés (`ceil(52 / observations par an)` par période). Les trajectoires avancent pas à pas : la mémoire reste de l'ordre de `5 000 × n`.
- Actualisation au taux `r` continu.

### 6. Coupon au pair
Pour des trajectoires fixées, la valeur actualisée est linéaire en coupon : `V(c) = A + c × B` (`A` : remboursements, `B` : coupons unitaires actualisés). Le coupon au pair est `c* = (100 − A) / B`, exact et sans itération. Même calcul pour la participation de la note : `p* = (100 − A) / B` avec `B` = valeur actualisée de `max(X_T − 1, 0)`. `c* ≤ 0` (ou `B = 0`) : pas de coupon positif au pair, dit dans la term sheet. Coupon donné par l'utilisateur : la term sheet montre aussi `V(c)`.

### 7. Indicateurs et stress
- Par observation : probabilité de rappel à cette date et probabilité de coupon. Puis : durée de vie moyenne, probabilité de perte en capital à maturité, perte moyenne en cas de perte, probabilité de barrière franchie, part moyenne des coupons versés, quantiles P10, P50, P90 du total remboursé (non actualisé).
- Stress, même graine, au coupon de référence (celui de l'utilisateur, sinon le coupon au pair) : central ; volatilités × 1,5 ; corrélations − 0,2 (bornées à −0,95) ; choc initial de −20 % sur chaque valeur ; taux − 1 point. Pour chacun : valeur du produit, probabilité de rappel anticipé, de perte en capital, durée de vie moyenne.
- Payoff à maturité : remboursement final (dernier coupon compris) pour une performance de −80 % à +60 %, par pas de 2 points ; une seconde courbe « barrière touchée » pour une barrière américaine.

### 8. Cartes et identifiants
- `TermSheetCard`, `PayoffDiagramCard`, `ScenarioStressCard` : cartes de faits, identifiant `product-<panier>` suffixé (`-terms`, `-payoff`, `-stress`), indépendant des paramètres : un ajustement remplace les cartes sur place. Elles portent `productId`, `basketId` (absent pour un sous-jacent seul) et les paramètres complets (`params`), relus pour un ajustement.
- Sélection : pour `structuring`, les trois cartes et la carte « Panier » sont toujours retenues ; la term sheet passe en tête du canvas, devant les tableaux de valeurs.

### 9. Ajustement sur place
- `describe_canvas` montre au modèle léger les paramètres de la term sheet. Une demande comme « baisse la barrière à 50 % » donne une modification `product` (champs à changer) sur la term sheet.
- Python fusionne les paramètres, relance la simulation sur le panier courant et remplace les trois cartes ; sans agent, comme une modification de tableau. Changer le mécanisme remet les défauts du nouveau mécanisme pour les champs non donnés.
- Modifier la carte « Panier » recalcule aussi les cartes du produit qui portent son `basketId`.

### 10. Spécialiste Structureur
- Faits : `product` (paramètres, coupon au pair, indicateurs, stress, données de marché), `basket`, `basketMetrics`, `correlation`, `macro`.
- Routine : lire le mécanisme et le coupon au pair ; juger l'équilibre rendement / risque (probabilité de perte, barrière, durée de vie) ; relier aux données du panier (valeur la plus volatile, paire la moins corrélée) ; une variante de paramètres à envisager, sans chiffre inventé.
- Sortie : l'opinion commune ; `stance` dit l'attrait du produit (`bullish` attractif, `neutral`, `bearish` peu attractif). Pas de bibliothèque de visuels.

## Risks / Trade-offs

- Volatilité historique au lieu d'implicite : le coupon au pair diverge d'une cotation réelle (souvent plus bas, la volatilité implicite étant plus haute). L'avertissement le dit.
- Barrière américaine observée chaque semaine : la probabilité de franchissement est un peu sous-estimée.
- Pas de période de non-rappel : la probabilité de rappel à la première date est plus haute que sur la plupart des produits réels.
