# Design

Rappel : les specs ont toujours la priorité sur ce document, sur `DESIGN.md`, `PLAN.md` et le README.

## Context

- `product_analytics.backtest` (Terminal, spec `product-analytics`) fait déjà ce qu'il faut pour un lancement. Il prend les clôtures communes (séances × sous-jacents), place les observations (`add_months`, première séance à partir de la date cible), calcule les niveaux du panier (`_aggregate`), la barrière américaine (`touched`), le maximum du shark fin, puis les paiements du mécanisme (`structurer.cashflows`). Il traite tous les lancements hebdomadaires d'un coup, en vectoriel.
- `BasketData.product_closes` rend ces clôtures communes depuis le cache, sans appel réseau. `ProductService._prepare` assure déjà l'historique complet (`ensure_long_history`) des sous-jacents d'un produit.
- `ProductService._simulate` mémorise la simulation de référence. Le coupon de référence du rapport y est déjà choisi : le coupon saisi, sinon `measure_value`.
- Le Monte Carlo fixe le modèle du sous-onglet : un hook (`useMonteCarlo`) qui garde la clé du produit au lancement pour marquer un résultat périmé, un panneau, des graphiques SVG faits main (`ProductCharts.tsx`), aucune librairie de graphiques.
- Le client Anthropic (`AnthropicLLMClient`, niveaux `fast` et `reasoning`) est construit dans `main.py` pour le Terminal. `ReplayLLMClient` rejoue des réponses écrites à l'avance dans les tests.

## Goals / Non-Goals

**Goals :**
- Le moteur de paiements reste unique : un roll est payé par `cashflows`, comme la term sheet, le Monte Carlo et le backtest du Terminal.
- Le calcul est déterministe et rapide (environ 50 ms pour 20 ans de clôtures). L'IA ne fait que commenter.

**Non-Goals :**
- Recalculer le coupon roll par roll.
- Valoriser le produit en cours de vie.
- Garder le résultat en mémoire ou sur disque.

## Decisions

### 1. Un roll = un lancement du moteur existant, en boucle séquentielle

On extrait du `backtest` existant la préparation d'un lancement : `launch_paths(terms, closes, start, obs_idx) -> Paths`, qui calcule les niveaux aux observations, `touched` et `max_levels` pour un indice de départ. Le backtest du Terminal l'appelle (il n'y a pas de changement de comportement, ses tests le vérifient). Le roulement l'appelle une fois par roll, puis appelle `cashflows(terms, paths, 0.0)` sur une seule trajectoire.

Le lancement suivant a lieu à l'indice de la séance de fin, observation `called_at` ou dernière observation. La boucle est séquentielle, car chaque départ dépend de la fin du roll précédent. Il y a quelques dizaines de rolls au plus (20 ans de Phoenix trimestriels rappelés à la première observation : 80 rolls). C'est négligeable.

Alternative écartée : calculer les lancements quotidiens en vectoriel, puis chaîner les rolls par saut d'indice. C'est plus rapide mais inutile à cette taille, et plus difficile à relire.

### 2. Roll en cours : observations connues seulement

Les observations dont la date cible tombe après la dernière séance sont remplies avec le dernier niveau connu. On lance `cashflows` sur cette trajectoire :
- si `called_at` désigne une observation connue, le roll est terminé (rappel) ;
- sinon il est « en cours ».

C'est exact : la décision de rappel à une observation connue ne dépend que des niveaux passés, mémoire des coupons comprise. Le niveau du remplissage n'influence que la maturité, qui n'est pas lue pour un roll en cours.

### 3. Paiements datés pour la courbe

`cashflows` rend `coupon_paid` (booléens par observation) et le total `unit`, mais pas le montant de chaque coupon. La courbe en a besoin. Plutôt que de recopier les règles de coupon (mémoire, Athena, reverse convertible) dans le backtest, le moteur expose `unit_at` : les coupons unitaires de chaque observation, qu'il calcule déjà dans sa boucle. Il vaut `None` pour les mécanismes payés en entier à l'échéance. Le roulement multiplie ces coupons unitaires par la référence et les ajoute à la valeur, en cash à 0 %, jusqu'à la fin du roll.

Contrôle (test) : `unit_at` additionné égale `unit`, pour un Phoenix avec et sans mémoire, une Athena et un reverse convertible.

Pour un mécanisme mesuré au prix juste (bonus, discount), le roll est acheté au prix `P`. La valeur en fin de roll est multipliée par `redemption / P`, comme le `total` du backtest existant (`redemption × 100 / price`).

### 4. Coupon de référence

Il vient de `_simulate(ctx)`, sans nouvelle simulation :
- `coupon_rate_annual_pct` s'il est saisi ;
- sinon `measure_value`, ou `fair_price_pct` pour une mesure en prix.

Si la valeur vaut `None` (pas de valeur au pair), le backtest est refusé avec la raison du Résultat. Le libellé dit « saisi » ou « au pair ».

### 5. Panier détenu et indicateurs

- **Panier détenu** : la moyenne des `closes[t] / closes[start]` sur les sous-jacents. C'est un achat équipondéré conservé, investissable, et identique quel que soit le mode du produit. Un « worst-of détenu » ne serait pas un placement : on l'écarte.
- **Rendement annualisé** : `(V_fin / 100) ^ (365,25 / jours) − 1`, du départ à la fin du dernier roll terminé, pour le produit comme pour le panier.
- **Pire baisse** : calculée sur la courbe en paliers pour le produit, et sur les clôtures quotidiennes pour le panier. L'asymétrie est assumée et écrite dans les avertissements (décision de la spec : pas de valorisation en cours de vie).

### 6. Deux endpoints, et un commentaire qui relit les chiffres du serveur

- `POST /api/products/backtest` rend vite les chiffres.
- `POST /api/products/backtest/commentary` reçoit le même corps et recalcule le résultat. La simulation de référence est déjà mémorisée, et le roulement prend environ 50 ms sur 20 ans : une mémoire du backtest serait inutile.

Le commentaire part donc des chiffres du serveur, jamais de chiffres envoyés par le client. Le service appelle `llm.structured("fast", system, prompt, BacktestCommentary)`. Le prompt contient les indicateurs et la table des rolls en JSON (arrondis comme dans `terminal_agents.round_floats`). Le système fixe les consignes : français, 120 mots au plus, ne citer que les chiffres fournis, aucun conseil.

Si `llm.configured` est faux ou si l'appel lève une exception, la réponse est `{available: false}` avec un statut 200. Ce n'est pas une erreur de l'écran.

Alternative écartée : le commentaire dans la même réponse que le calcul. Les chiffres attendraient la réponse du modèle (1 à 3 s) pour rien.

### 7. Frontend

- `router.ts` : `{ id: 'backtest', path: '/structuration/backtest', label: 'Backtest' }` après Monte Carlo.
- `useBacktest` : copie du schéma de `useMonteCarlo`. La clé est la requête du produit plus l'horizon, ce qui sert au résultat périmé. Il lance le commentaire une fois les chiffres reçus.
- `BacktestPanel.tsx` :
  - le choix de l'horizon et le bouton ;
  - les cartes d'indicateurs (produit et panier détenu côte à côte) ;
  - `ValueChart` (nouveau, dans `ProductCharts.tsx`) : le produit en paliers et le panier en ligne quotidienne, avec un point coloré par fin de roll selon l'issue, dans les couleurs d'issue du backtest du Terminal . L'échelle est logarithmique : sur 20 ans, le panier détenu peut finir dix fois plus haut que le produit (vu sur ASML / Toyota), et une échelle linéaire écraserait le produit ;
  - la table des rolls, avec les règles de tableau de `DESIGN.md` ;
  - le commentaire et les avertissements (`PRODUCT_DISCLAIMER` complété).
- Le panier détenu est tracé au jour : environ 5 000 points sur 20 ans, ce qu'une polyline SVG trace sans peine.

### 8. Durée de vie et crises (ajout du 2026-12-23)

- Durée de vie moyenne : moyenne de `life_years` des rolls terminés, calculée par le moteur pour que le commentaire la lise aussi.
- Crises : liste fixe `CRISES` dans `product_analytics.py`, dates du plus haut au plus bas du S&P 500. Un repère commun vaut mieux qu'une détection par panier : les crises se nomment et se comparent d'un produit à l'autre. Alternative écartée : détecter les baisses du panier lui-même (seuil arbitraire, crises sans nom).
- Le produit n'est pas valorisé entre deux paiements : mesuré pendant la seule crise, il ne bougerait presque jamais. Il est donc mesuré du début de la crise à la fin du dernier roll en vie pendant la crise, face au panier détenu sur les mêmes dates ; un roll qui finit le premier jour de la crise n'est pas compté.

## Risks / Trade-offs

- [Biais du survivant et termes d'aujourd'hui appliqués au passé] → avertissements visibles ; la décision de l'utilisateur est assumée et écrite.
- [Pire baisse du produit sous-estimée, car il n'est pas valorisé en cours de vie] → dit dans les avertissements ; la courbe en paliers rend l'absence de valorisation visible.
- [Historique en cache incomplet (une valeur ajoutée hors univers n'a que 5 ans)] → l'horizon réel est affiché (« historique disponible depuis »), jamais tronqué en silence.
- [L'IA invente ou arrondit mal un chiffre] → elle ne reçoit que les chiffres arrondis comme à l'écran, avec la consigne de ne citer qu'eux. Le commentaire est marqué « Rédigé par l'IA » et placé sous les chiffres, qui font foi.
- [Coût de l'appel IA à chaque relance] → niveau `fast` et un appel par backtest lancé, jamais à l'ouverture du sous-onglet.

## Migration Plan

Aucune : nouveau sous-onglet, nouveaux endpoints, pas de donnée persistée. On revient en arrière en retirant le sous-onglet et les routes.
