# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation. Ce change suppose `add-universe-refresh` implémenté, avec l'endpoint `/api/universe`.

État actuel :
- **`Refresher._refresh_one(market, constituent, previous)`** :
  - il récupère une valeur avec `with_retry` ;
  - il construit sa fiche (`build_snapshot`) et ses données approfondies (`build_details`) ;
  - il écrit le tout en cache, ou passe la fiche précédente à `stale` en cas d'échec.
- **Verrou par marché** : `Refresher._running` contient les marchés en cours de rafraîchissement.
- **Cache** : chaque fiche a son `as_of`, la date de sa dernière récupération réussie, lisible par marché avec `read_market`.
- **Démarrage** : `create_app()` assemble les dépendances, sans gestionnaire de cycle de vie FastAPI.
- **Limitation de débit** : `RETRYABLE_ERRORS` contient `YFRateLimitError`, levée par yfinance quand Yahoo limite le débit.

## Goals / Non-Goals

**Goals :**
- Réutiliser à l'identique la récupération d'une valeur du `Refresher` : une seule façon de produire une fiche.
- Un processus déterministe et testable sans thread ni horloge réelle, grâce à une méthode `step()` et à l'injection de `sleep` et `clock`.
- Ne jamais ajouter de requêtes pendant une rafale de marché.

**Non-Goals :**
- Pas d'ordonnanceur externe ni de file persistante : l'ordre se déduit du cache à chaque pas.
- Pas de parallélisme : une valeur à la fois.

## Decisions

### Une valeur par pas, l'ordre relu dans le cache

`DeepTrickle.step()` fait un pas :
1. Si un marché est en cours de rafraîchissement (`refresher.any_running()`), il renvoie « en attente ».
2. Il lit, pour toutes les valeurs de l'univers, leur `as_of` dans le cache. C'est une lecture SQLite de 542 lignes, négligeable.
3. Il choisit la valeur la plus prioritaire : `as_of` inconnu d'abord, puis le plus ancien. À égalité, l'ordre de l'univers départage.
4. Si cette valeur a moins de 24 h, tout est frais : il renvoie le temps d'attente jusqu'à ce qu'elle atteigne 24 h.
5. Sinon, il appelle `refresher.refresh_one(market, constituent)`, l'actuel `_refresh_one` rendu public, qui relit lui-même la fiche précédente.

Relire le cache à chaque pas évite tout état à resynchroniser : une fiche écrite entre-temps par un rafraîchissement de marché est vue aussitôt, et n'est pas reprise.

**Alternative écartée** : une liste calculée une fois par passage. Elle reprendrait les fiches qu'un rafraîchissement de marché vient d'écrire.

### Boucle et pauses

`DeepTrickle.run()` tourne dans un thread démon :
- **après une récupération** : pause de `interval` ;
- **« en attente »** : nouvelle vérification au bout de 5 s ;
- **« tout est frais »** : attente du délai renvoyé, plafonné à 10 minutes, pour rester réactif ;
- **limitation de débit persistante** : pause de 10 minutes.

`with_retry` relève l'erreur après ses tentatives, et `refresh_one` la signale. Pour distinguer la limitation des autres échecs, `refresh_one` renvoie un résultat typé : `ok`, `failed` ou `rate_limited`. Il ne renvoie plus un simple booléen. `Refresher._refresh` n'utilise que la distinction entre succès et échec, qu'on garde.

L'arrêt passe par un `threading.Event` : `stop()` le lève, et les pauses sont des `event.wait(timeout)`. Le thread s'arrête donc immédiatement.

### Réglages

`interval = max(3, float(os.environ.get("FUNDAMENTALS_TRICKLE_INTERVAL", 3)))`.

`FUNDAMENTALS_TRICKLE=off` empêche le démarrage. Les tests `TestClient` le positionnent dans `conftest.py`, et la commande en ligne ne démarre jamais le compte-gouttes.

### Cycle de vie

`create_app()` reçoit `trickle: DeepTrickle | None`. Un gestionnaire `lifespan` FastAPI appelle `trickle.start()` au démarrage et `trickle.stop()` à l'arrêt. Avec `uvicorn --reload`, chaque rechargement relance donc un seul compte-gouttes, qui s'arrête avec l'ancien processus.

### Couverture

`/api/universe` ajoute `deep` : `fresh` compte les `as_of` de moins de 24 h sur l'univers, et `running` reflète l'état du compte-gouttes (désactivé ou en pause après limitation, ou non). Le calcul réutilise la lecture du pas : pas de nouvelle table.

## Risks / Trade-offs

- [2 200 requêtes par jour, même étalées, peuvent un jour déplaire à Yahoo.] → Une pause plancher de 3 s, la pause de 10 minutes après limitation, et l'arrêt possible par variable d'environnement. L'intervalle peut être allongé sans code.
- [Le serveur ne tourne que quand l'utilisateur l'a lancé : la couverture dépend du temps de fonctionnement.] → Elle est affichée, et le Screener le dira quand des valeurs sont écartées faute de données. Un passage complet prend environ 30 minutes.
- [Deux processus uvicorn en concurrence, observés pendant le développement le 30/11, doubleraient le rythme.] → Le rythme reste borné à 2 × 1,3 requête par seconde. Ce cas ne se présente qu'en développement.
- [Le compte-gouttes et un rafraîchissement de marché pourraient écrire la même fiche en même temps.] → La pause pendant les rafraîchissements de marché l'évite. Sinon, l'écriture SQLite est atomique par fiche, et la dernière écrite gagne, avec les mêmes données.

## Migration Plan

Pas de migration. Au premier démarrage après déploiement, le compte-gouttes commence par les valeurs jamais récupérées, puis par les plus anciennes.
