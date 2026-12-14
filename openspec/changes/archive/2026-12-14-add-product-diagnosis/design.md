# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- `structurer.simulate_paths` ne garde que le niveau du panier à chaque observation (`levels`), plus le minimum courant pour une barrière américaine. Les risques par valeur du worst-of ont besoin de la performance de chaque valeur.
- `structurer.stats` donne déjà presque tous les indicateurs du produit : durée de vie moyenne, rappel par date, coupon par date, perte, perte moyenne, franchissement, part des coupons, P10/P50/P90.
- `basket.py` donne volatilités, matrice de corrélation et agrégats (moyennes équipondérées, dividende absent à 0).
- Le service et l'endpoint de calcul viennent de `add-product-builder`.

## Goals / Non-Goals

**Goals :**
- Réutiliser `stats` et `basket.py` sans dupliquer de calcul.
- Un Monte Carlo à 50 000 trajectoires qui tient en mémoire et en quelques secondes, même sur 10 valeurs, 8 ans, barrière américaine.

**Non-Goals :**
- Calcul parallèle ou en tâche de fond, barre de progression.

## Decisions

### 1. La simulation garde la performance de chaque valeur
- `simulate_paths` ajoute à `Paths` un tableau `asset_levels` (trajectoires × observations × valeurs), en plus de `levels`.
- Pour 5 000 trajectoires, 96 observations mensuelles et 10 valeurs, il pèse 38 Mo. D'où les blocs de la décision 2.
- Le tirage aléatoire ne change pas : les chiffres actuels restent identiques au bit près, ce que les tests existants vérifient.

### 2. Monte Carlo par blocs de 5 000, graines 42 + i
- Chaque bloc est simulé et réduit à ses agrégats avant le suivant :
  - sommes pour le coupon au pair : valeur actualisée moyenne du remboursement et d'un coupon unitaire ;
  - compteurs par observation ;
  - histogramme du total remboursé ;
  - échantillon de trajectoires, pris dans le bloc 0.
- Le coupon au pair cumulé après chaque bloc donne la convergence.
- Le bloc 0 est exactement la simulation de référence : 5 000 trajectoires redonnent le Diagnostic.
- Les quantiles du total remboursé sur 50 000 trajectoires sont calculés sur les totaux gardés par bloc, soit 50 000 flottants, sans difficulté.

Alternative écartée : une seule simulation à `paths=50 000`. Le tableau `asset_levels` atteindrait 380 Mo, et les 5 000 premières trajectoires ne seraient plus celles de la référence.

### 3. Risques du worst-of sur la même simulation
- Pour chaque valeur :
  - probabilité de finir sous la protection : part des trajectoires où sa performance à la dernière observation (l'échéance, que le produit ait été rappelé ou non) est sous la barrière ;
  - probabilité d'être la moins performante : part des trajectoires où elle a la plus faible performance à l'observation de fin de vie (rappel ou échéance).
- Risque moyen : moyenne des probabilités par valeur.
- Comparaisons :
  - probabilité que le minimum finisse sous la protection, calculée de la même façon, sans le rappel ;
  - probabilité de perte en capital du produit, tirée de `stats`.

Ces définitions sont une lecture de « risque moyen » à valider avec le structureur. Elles ne changent ni l'API ni l'écran si on remplace la mesure.

### 4. Diagnostic : un endpoint, la simulation de référence
- `POST /api/products/diagnosis` repart du service de produit. Le cache mémoire du calcul (clé : tickers, paramètres, date des historiques) évite de resimuler quand on passe de Produit à Diagnostic.
- Le frontend appelle le diagnostic à l'ouverture du sous-onglet et après chaque recalcul du produit pendant qu'il est affiché.

### 5. Monte Carlo : requête synchrone, état côté client
- La requête est synchrone. Le bouton est inactif pendant le calcul, avec « Simulation en cours… » et le temps écoulé.
- Le dernier résultat et l'empreinte du produit simulé sont gardés en mémoire dans l'état de l'onglet, pas dans `localStorage`. Une empreinte différente de celle du produit courant marque le résultat comme périmé.

### 6. Graphiques
Histogramme, barres de durée de vie, faisceau de trajectoires et convergence sont tracés en SVG avec les utilitaires de `chart.ts`, comme le graphique de cours, sans nouvelle bibliothèque, aux couleurs de `DESIGN.md`.

### 7. Profil du produit
- Demandé après la première application : un profil « Prudent », « Équilibré » ou « Agressif » en tête du Diagnostic, expliqué par des valeurs colorées.
- Trois facteurs notés 0, 1 ou 2 (volatilité moyenne, corrélation moyenne du worst-of, probabilité de perte en capital), somme convertie en profil ; une perte au-dessus de 25 % donne toujours Agressif.
- Calculé par le backend (`product_diagnosis.py`) : le rapport PDF (`add-product-report`) reprendra le même verdict sans dupliquer les seuils.
- Couleurs : l'échelle de connotation existante (Favorable, Neutre, Très défavorable). Exception assumée à `DESIGN.md`, qui ne colore pas les volatilités d'une valeur : dans le profil d'un produit, la volatilité est un facteur de risque.

## Risks / Trade-offs

- [50 000 trajectoires, barrière américaine, 10 valeurs, 8 ans : environ 10 s] → mesurer pendant l'application. Au-delà de 15 s, retirer 50 000 des choix proposés plutôt que de complexifier le calcul.
  - Mesuré le 2026-12-11 (Phoenix worst-of, 10 valeurs, 96 mois, mensuel, barrière américaine) : 3,4 s pour 20 000 trajectoires, 8,7 s pour 50 000. On garde 50 000. Un Phoenix trimestriel de 3 ans sur 3 valeurs : 0,1 s pour 50 000.
- [« Risque moyen » mal interprété] → définition isolée dans une fonction, libellés explicites à l'écran, validation avec le structureur à l'essai réel.
- [Diagnostic recalculé à chaque frappe] → il n'est demandé que quand le sous-onglet est affiché, après le recalcul du produit.
