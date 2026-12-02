# Tasks

## 1. Récupération d'une valeur réutilisable

- [x] 1.1 Rendre public `Refresher.refresh_one(market, constituent)`, qui relit la fiche précédente et renvoie `ok`, `failed` ou `rate_limited`, et ajouter `Refresher.any_running()`. Vérifier :
  - que toute la suite `pytest` existante passe sans changement de comportement ;
  - par un test, qu'une limitation de débit persistante renvoie `rate_limited`.

## 2. Compte-gouttes

- [x] 2.1 Créer `app/trickle.py` (`DeepTrickle`) : `step()` (lecture des `as_of`, choix de la valeur, attente si un marché se rafraîchit, délai si tout est frais), `run()`, `start()` et `stop()` sur un `threading.Event`, et lecture des réglages. Vérifier par des tests avec horloge et `sleep` injectés :
  - « Valeur jamais récupérée » et « Univers frais » ;
  - « Ouverture d'un marché » (aucun pas pendant un rafraîchissement de marché) ;
  - « Yahoo limite le débit » (pause de 10 minutes) ;
  - « Rythme par défaut » et « Pause trop courte » ;
  - une fiche écrite par un rafraîchissement de marché n'est pas reprise ;
  - `stop()` interrompt une pause en cours.
- [x] 2.2 Démarrer et arrêter le compte-gouttes dans un `lifespan` FastAPI, désactivé par `FUNDAMENTALS_TRICKLE=off` (positionné dans `tests/conftest.py`). Ajouter `deep` à la réponse de `/api/universe`. Vérifier par des tests `TestClient` :
  - « Serveur de test » ;
  - « Premier passage en cours » (`fresh`, `total`, `running`) ;
  - « Fiche visible dans le Dashboard » (fiche écrite par un pas, servie par l'endpoint de l'indice).

## 3. Vérification et documentation

- [x] 3.1 Lancer le serveur réel 15 minutes, sans ouvrir de marché. Vérifier :
  - le rythme, dans les journaux ;
  - la progression de `deep.fresh` ;
  - qu'aucune limitation de débit n'apparaît ;
  - que l'ouverture d'un marché suspend le compte-gouttes.

  Relever le nombre de valeurs récupérées par minute. Vérifier aussi que toute la suite `pytest` passe.
- [x] 3.2 Mettre à jour la documentation :
  - `backend/README.md` : compte-gouttes, réglages `FUNDAMENTALS_TRICKLE` et `FUNDAMENTALS_TRICKLE_INTERVAL`, champ `deep` ;
  - PLAN.md : architecture et feuille de route.

  Vérifier la cohérence avec la spec `deep-data-trickle`.

## Workflow follow-up

- Archiver `add-universe-refresh` avant ce change.
