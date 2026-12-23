# Design

Rappel : les specs ont toujours la priorité sur ce document, sur `DESIGN.md`, `PLAN.md` et le README.

## Context

- `sensitivity_grid` (spec `product-sensitivity`) évalue déjà des combinaisons de deux paramètres sur des tirages partagés : `paths_by_maturity` simule une fois par maturité, et `_flows` recalcule les paiements pour d'autres barrières sur les mêmes trajectoires (barrière américaine recalculée sur le minimum cumulé). La case du produit égale la term sheet au bit près.
- `SENSITIVITY_PARAMS` (product_service) liste les paramètres permis par mécanisme. `AXIS_STEPS` et `BOUNDS` donnent les pas et les bornes.
- Indicateurs de référence : `measure_value` (mesure au pair), `_loss` (perte en capital selon le mécanisme), `called_at >= 0` (rappel anticipé, comme `stats`), `life.mean()` (durée de vie espérée).

## Goals / Non-Goals

**Goals :** l'IA traduit, le code cherche et vérifie ; les chiffres sont ceux du Diagnostic.

**Non-Goals :** un solveur continu ; l'optimisation de la structure (mécanisme, panier, fréquence).

## Decisions

### 1. Sortie plate de l'IA, vérifiée par le code

`OptimizerSpec` (sortie structurée) :

```
objective: { metric, direction }
free: [{ param, min, max }]          (3 au plus)
constraints: [{ metric, op, value }]
understood
unsupported: [str]
```

`product_optimizer.check(spec, terms)` :
- écarte les paramètres hors `SENSITIVITY_PARAMS[archetype]` (la volatilité exclue) ;
- ramène les bornes à `BOUNDS` (et à la borne haute de 100 % pour une protection) ;
- écarte le rappel anticipé sans barrière de rappel ;
- nomme chaque élément écarté dans `unsupported`.

Le prompt donne le mécanisme, les paramètres permis avec leur valeur actuelle et leurs bornes, les indicateurs et leurs unités (% de 0 à 100, années). Il ne donne aucun résultat de pricing.

### 2. `optimize` à côté de `sensitivity_grid`

`optimize(terms, market, rates, axes: dict[param, list[float]], objective, constraints, paths)` reprend le schéma de `sensitivity_grid` :
- les trajectoires sont partagées par maturité si la maturité est libre, sinon une seule simulation ;
- `itertools.product` parcourt les valeurs ;
- les mêmes combinaisons impossibles sont écartées ;
- chaque combinaison est évaluée avec `_flows` et le taux de sa maturité.

Il rend toutes les évaluations. Le tri et la sélection (respect des contraintes, objectif, distance au produit actuel à égalité, dépassement total sinon) restent dans ce module pur, testés sans IA.

Les valeurs d'un axe vont de la borne basse à la borne haute au pas de `AXIS_STEPS`. Au-delà de 9 valeurs, le pas est multiplié par `ceil(n / 9)`.

Coût : 729 combinaisons au plus. Une évaluation de `_flows` sur 5 000 trajectoires prend environ une milliseconde. Il faut au plus 8 simulations, une par maturité. Le tout reste de l'ordre de la seconde.

### 3. Mesure au pair absente

Une combinaison sans valeur au pair (`measure_value` nul) ne peut pas porter un objectif ni une contrainte sur la mesure : elle est écartée de ces critères, mais comptée parmi les combinaisons essayées.

### 4. Frontend

- Sous-onglet `optimisation`, placé juste après `product` dans `STRUCTURING_TABS`.
- `useOptimizer` : schéma de `useMonteCarlo`, avec une clé produit + objectif pour le résultat périmé, gardé au niveau de l'application.
- `OptimizerPanel` :
  - le champ ;
  - la compréhension et ce qui n'est pas couvert ;
  - la carte « Proposition » : les paramètres changés en `avant → après`, et un tableau de quatre indicateurs (produit actuel, proposition) ;
  - la table des alternatives, chacune avec son bouton « Appliquer » ;
  - les décomptes.
- Appliquer : `product.setDraft` avec les valeurs en texte, comme une saisie, puis un message avec un lien vers Produit.

## Risks / Trade-offs

- [La grille rate un optimum entre deux pas] → les pas sont ceux de la matrice de sensibilité, la granularité du métier ; c'est écrit dans le résultat (« pas de 5 points »).
- [Bruit de Monte Carlo (5 000 trajectoires) entre deux combinaisons proches] → tirages communs à toutes les combinaisons, donc des écarts cohérents entre elles ; le Monte Carlo à 50 000 reste disponible pour confirmer.
- [L'IA se trompe d'objectif] → « Compris : » et la carte de l'objectif (indicateur, sens, paramètres libres, contraintes) sont affichés avant la proposition ; rien n'est appliqué sans clic.
