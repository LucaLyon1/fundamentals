# Tasks

## 1. Backend : calculs du panier (module pur)

- [ ] 1.1 Créer `backend/app/basket.py` avec l'alignement des séries aux dates communes, les rendements logarithmiques quotidiens et hebdomadaires (dernière clôture de chaque semaine ISO), les volatilités 30/90/252 séances, la matrice de corrélation (seuil de 60 rendements communs) et la volatilité du panier équipondéré. Vérifier par `pytest tests/test_basket.py` : séries synthétiques à corrélation connue, diagonale à 1, symétrie, `null` sous 60 observations, volatilité du panier inférieure ou égale à la moyenne, et choix du mode hebdomadaire dès que le panier mêle `asia` et `us` ou `europe`.
- [ ] 1.2 Ajouter dans `basket.py` le plus haut historique et sa date, l'écart au plus haut, le drawdown maximal sur 252 et 1 260 séances (sur l'historique disponible s'il est plus court, avec `historyStart`), la position dans le range 52 semaines, et les repères « Proche du plus haut historique » (≥ −5 %) et « Forte baisse » (≤ −30 %). Vérifier par des tests aux bornes (−5 %, −30 %, historique de 3 ans).
- [ ] 1.3 Ajouter le verdict de fondamentaux (six tests, « Inconnus » sous 4 tests connus, seuils 80 % et 40 %, détail `pass|fail|unknown`) et les agrégats du panier (devises multiples, moyennes, paires extrêmes, prochaine publication, décomptes de verdicts). Vérifier par des tests couvrant 5/6, 4/4, 3/4, 2/6 et 3 tests connus, et un rendement 0 % compté dans la moyenne.
- [ ] 1.4 Ajouter la sélection par critères : filtre (une donnée manquante exclut la valeur), top 15 par capitalisation en euros, départ par les valeurs imposées ou la plus grande capitalisation, glouton selon `low|high|any`, égalités départagées par capitalisation puis ticker. Vérifier par des tests de reproductibilité, de préférence forte et faible, de valeur imposée, de valeur exclue, et de candidates insuffisantes ou absentes.

## 2. Backend : outils, historique `max` et cartes

- [ ] 2.1 Étendre `terminal_tools.py` : `max` dans les périodes longues (clé `history_long:{ticker}:max`, fraîcheur 24 h), lecture de la série la plus longue (`max`, puis `5y`, puis `2y`), et outils `build_basket(tickers)` et `propose_basket(params)` qui lisent le cache, planifient les fetchs manquants et renvoient les faits du panier avec leur provenance (`asOf` le plus ancien, `stale`). Vérifier dans `tests/test_terminal_tools.py`, avec un faux `fetch_history` : un seul appel par valeur, aucun appel si le cache a moins de 24 h, et métriques d'historique à `null` avec signalement en cas d'échec.
- [ ] 2.2 Ajouter `BasketCard` et `CorrelationMatrixCard` dans `terminal_ui.py` (union `TerminalCard`, validateur de matrice carrée, symétrique, diagonale à 1, valeurs dans [−1, 1], et `CARD_PURPOSE` en vocabulaire de structureur). Vérifier dans `tests/test_terminal_ui.py` : carte valide acceptée, matrice de mauvaise taille ou asymétrique refusée, vue sauvegardée contenant les deux cartes relue sans erreur.

## 3. Backend : routage, pipeline et modification du panier

- [ ] 3.1 Dans `terminal_service.py`, ajouter l'intention `basket`, reformuler `comparison`, ajouter la constante `USER_PROFILE` dans l'état de routage et dans celui de `JevUISelector`, et reformuler les questions `keep_card_*` des cartes de panier. Vérifier dans `tests/test_api_terminal.py`, avec le client rejoué, que l'état envoyé au moteur contient le profil et que l'intention `basket` est proposée.
- [ ] 3.2 Ajouter `basket_params` à `RequestReading` (consigne du modèle léger incluse), en déduire le mode (au moins 2 valeurs citées ou critères, avec `include`), garder la priorité de `wants_screen`, appeler les outils de panier avec les événements `data_fetching`, forcer la `BasketCard` dans la sélection, et transmettre les faits du panier au Financial Analyst (consigne panier dans `terminal_agents.py`). Vérifier par des tests de flux SSE : panier de valeurs citées (ordre, valeur hors univers, plus de 10 valeurs tronquées), panier par critères, aucune candidate, `drop_screen` prioritaire, et `BasketCard` affichée même si le moteur la note bas.
- [ ] 3.3 Dans `terminal_edit.py`, déclarer `BasketCard`, recalculer le panier et la `CorrelationMatrixCard` du même `basketId` (identifiants conservés, position de la valeur remplacée gardée), émettre `data_fetching` pour les valeurs ajoutées, retirer les deux cartes sous 2 valeurs, et refuser au-delà de 10. Vérifier dans `tests/test_terminal_edit.py` et `tests/test_api_terminal.py` : remplacement, ajout avec fetch, panier réduit à une valeur, ajout au-delà de 10.
- [ ] 3.4 Documenter dans `backend/README.md` (section Terminal IA) le panier, l'historique `max`, la méthode de corrélation et le profil structureur. Vérifier que les noms de variables et de commandes cités existent dans le code.

## 4. Laya : jeu d'évaluation et réglage

- [ ] 4.1 Vérifier le format attendu par `laya.train.read_data` (`expected` d'un `choice`, tolérance d'un champ `meta`), puis écrire `backend/evals/routing_structurer.jsonl` : au moins 30 demandes en français couvrant paniers de valeurs citées, paniers par critères, suivis et modifications de panier (canvas dans l'état, `keep_card_*` attendu), comparaisons pièges, screenings des baisses, macro et analyse d'une valeur. Vérifier en chargeant le fichier avec `read_data` depuis le venv de Laya, sans erreur.
- [ ] 4.2 Ajouter `python -m app.cli eval-routing [--file …]` : taux d'intentions correctes, taux de `keep_card` correct, liste des erreurs (demande, attendu, obtenu), durée moyenne par appel, et code de sortie non nul avec message lisible si le moteur est injoignable. Vérifier dans `tests/test_cli.py` avec un faux client : rapport correct, et moteur injoignable avec code non nul.
- [ ] 4.3 Lancer `eval-routing` contre `laya-serve`, corriger les libellés d'intention, le profil et les questions jusqu'à ce que les erreurs restantes soient comprises, et ne toucher aux seuils que si l'évaluation le justifie. Noter le taux avant et après, et toute décision de seuil, dans `backend/README.md`. Vérifier que le rapport final est reproduit dans le README.

## 5. Frontend : cartes du panier

- [ ] 5.1 Étendre `frontend/src/terminalTypes.ts` avec `BasketCard` et `CorrelationMatrixCard`, miroir strict des modèles Pydantic. Vérifier avec `npm run build` (vérification des types).
- [ ] 5.2 Créer `BasketCard.tsx` (bandeau d'agrégats, tableau `tnum`, verdict avec infobulle de détail des tests, repères techniques, « — » pour `null`, 0 % pour un rendement nul, dates `JJ mmm AA`) et `CorrelationMatrixCard.tsx` (grille à échelle divergente faite des jetons de `DESIGN.md`, méthode et fenêtre affichées), puis les enregistrer dans `GenUIRenderer.tsx` et ajouter leurs styles dans `app.css`, en jetons de `tokens.css` uniquement. Vérifier par des tests Vitest de rendu : valeurs, `null`, devises multiples, verdict et infobulle, matrice et libellé de méthode.
- [ ] 5.3 Ajouter à `DESIGN.md` (section Terminal) les règles des deux cartes : échelle de la matrice, repères techniques, verdict. Vérifier que les jetons cités existent dans `tokens.css`.

## 6. Validation d'ensemble

- [ ] 6.1 Mettre à jour `PLAN.md` (panier du Terminal, historique `max`), puis exécuter `openspec validate add-basket-analytics --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.
- [ ] 6.2 Essai de bout en bout avec `.\start.ps1` : un panier de valeurs citées, un panier par critères, puis « remplace X par Y ». Vérifier que les cartes s'affichent et que les chiffres correspondent aux données de la page de chaque valeur.

## Workflow follow-up

- Mettre à jour `add-product-structurer` pour réutiliser le panier et la `CorrelationMatrixCard` de ce change au lieu de les redéfinir.
- Si `eval-routing` montre des erreurs que la réécriture des questions ne corrige pas, proposer un change dédié au ré-entraînement de Laya (`laya-train`), avec ce jeu comme point de départ.
- Archiver le change une fois validé.
