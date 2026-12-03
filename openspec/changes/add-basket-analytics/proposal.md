# Proposal

## Why

Le Terminal sert d'abord des structureurs : ils composent des paniers de sous-jacents et ont besoin, d'un coup d'œil, des données qui comptent pour un produit structuré (volatilité, corrélation, solidité des fondamentaux, distance au plus haut historique, drawdowns). Aujourd'hui, le Terminal ne connaît ni la notion de panier, ni la corrélation, ni le plus haut historique (seulement le plus haut 52 semaines), et le moteur System One (Laya) route une demande de panier comme une simple comparaison.

## What Changes

- **Panier dans le Terminal**, construit de trois façons :
  - en citant les valeurs (« panier ASML, SAP, LVMH, TotalEnergies ») ;
  - par critères, le Terminal proposant les valeurs (« 4 valeurs européennes peu corrélées, vol < 30 %, fondamentaux solides ») ;
  - en modifiant un panier affiché (« remplace SAP par Siemens », « ajoute Nestlé »), le panier étant recalculé sur place.
- **Données du panier**, toutes calculées par des outils Python déterministes :
  - volatilités réalisées (30 jours, 90 jours, 1 an) ;
  - matrice de corrélation des rendements, corrélation moyenne et volatilité du panier équipondéré ;
  - verdict de fondamentaux (« Solides », « Mixtes », « Fragiles », « Inconnus ») issu de tests explicites et affichés ;
  - technique : écart au plus haut historique, drawdown maximal sur 1 an et 5 ans, position dans le range 52 semaines, avec repères « Proche du plus haut historique » et « Forte baisse » ;
  - rendement du dividende, prochaine publication de résultats, devise.
- **Historique complet à la demande** (`max`) pour les valeurs d'un panier : il porte le plus haut historique et sert aussi aux volatilités et corrélations.
- **Deux nouvelles cartes GenUI** : `BasketCard` (table du panier et agrégats) et `CorrelationMatrixCard` (matrice colorée).
- **Réglage de Laya pour les structureurs** :
  - nouvelle intention `basket`, distincte de `comparison` ;
  - questions de routage et de sélection des cartes réécrites, avec le profil « structureur » dans l'état envoyé au moteur ;
  - jeu d'évaluation d'une trentaine de demandes types de structureurs et commande qui mesure les erreurs de routage du moteur réel.
- Le **Financial Analyst** commente le panier (dispersion, risque worst-of, niveau de volatilité) sans produire de chiffre.

## Capabilities

### New Capabilities
- `basket-analytics` : construction d'un panier (valeurs citées, critères, modification), métriques du panier (volatilités, corrélation, fondamentaux, technique, dividende, résultats), cartes `BasketCard` et `CorrelationMatrixCard`.

### Modified Capabilities
- `ai-terminal` :
  - routage System One : intention `basket` et profil structureur ;
  - catalogue GenUI : deux cartes en plus ;
  - fetch à la demande : historique `max` ;
  - nouvelle exigence : jeu d'évaluation du routage System One.

## Impact

- **Backend** :
  - nouveau module pur `backend/app/basket.py` (alignement des séries, rendements, volatilités, corrélation, drawdowns, verdict de fondamentaux, sélection par critères) ;
  - `terminal_tools.py` : historique `max` à la demande, outils de panier ;
  - `terminal_service.py` : intention `basket`, lecture des paramètres de panier par le modèle léger, profil structureur dans l'état de routage ;
  - `terminal_ui.py` : `BasketCard`, `CorrelationMatrixCard`, rôles des cartes lus par Laya ;
  - `terminal_edit.py` : modification d'un panier avec recalcul ;
  - `terminal_agents.py` : consigne panier du Financial Analyst ;
  - `cli.py` et `backend/tests/fixtures/` : jeu d'évaluation du routage et commande d'évaluation.
- **Frontend** : `terminalTypes.ts`, `GenUIRenderer.tsx` et deux composants de carte, styles dans `app.css`.
- **Dépendances** : aucune (calculs en Python pur sur au plus 10 séries).
- **Ordre** : ce change se fonde sur `add-specialist-agents` (spécialistes, intentions, catalogue), qui doit être implémenté et archivé avant lui.
- **`add-product-structurer`** : ce change lui fournit le panier et la `CorrelationMatrixCard` qu'il prévoyait. Il faudra le mettre à jour pour les réutiliser au lieu de les redéfinir.

## Hors périmètre

- **Ré-entraînement des poids de Laya** (`laya-train`). On ne l'envisage que si le jeu d'évaluation montre des erreurs de routage que la réécriture des questions ne corrige pas, et dans un change dédié.
- **Volatilité implicite** et surfaces de volatilité : aucune source dans le cache.
- **Pricing de produits structurés** (payoffs, Monte Carlo, coupons, barrières) : reste dans `add-product-structurer`.
- **Pondérations libres** : le panier est équipondéré.
- **Sauvegarde d'un panier** hors des vues sauvegardées existantes du Terminal.
- **Panier hors univers** : seules les 542 valeurs des 5 indices sont acceptées.
