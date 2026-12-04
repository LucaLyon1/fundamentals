# Proposal

## Why

Le Terminal sert d'abord des structureurs : ils composent des paniers de sous-jacents et ont besoin, d'un coup d'œil, des données qui comptent pour un produit structuré (volatilité, corrélation, solidité des fondamentaux, distance au plus haut historique, drawdowns). Aujourd'hui, le Terminal ne construit un panier que par le screening des baisses. Il ne connaît ni la corrélation, ni le plus haut historique (seulement le plus haut 52 semaines), et le moteur System One (Laya) route une demande de panier comme une simple comparaison.

Les spécialistes ajoutent désormais leurs propres visuels (spec `agent-visuals`) à partir de jeux de données liables, dont `basket`. Ce change passe par ce mécanisme : il enrichit le panier et ajoute un jeu `correlation`, plutôt que de créer des cartes graphiques dédiées.

## What Changes

- **Panier construit dans le Terminal**, de trois façons :
  - en citant les valeurs (« panier ASML, SAP, LVMH, TotalEnergies ») ;
  - par critères, le Terminal proposant les valeurs (« 4 valeurs européennes peu corrélées, vol < 30 %, fondamentaux solides ») ;
  - en modifiant un panier affiché (« remplace SAP par Siemens », « ajoute Nestlé »), le panier et ses visuels étant recalculés sur place.
- **Données du panier**, toutes calculées par des outils Python déterministes :
  - volatilités réalisées (30 jours, 90 jours, 1 an) ;
  - matrice de corrélation des rendements, corrélation moyenne et volatilité du panier équipondéré ;
  - verdict de fondamentaux (« Solides », « Mixtes », « Fragiles », « Inconnus ») issu de tests explicites et affichés ;
  - technique : écart au plus haut historique, drawdown maximal sur 1 an et 5 ans, position dans le range 52 semaines, avec repères « Proche du plus haut historique » et « Forte baisse » ;
  - rendement du dividende, prochaine publication de résultats, devise.
- **Historique complet à la demande** (`max`) pour les valeurs d'un panier construit : il porte le plus haut historique et sert aussi aux volatilités et corrélations. Le screening des baisses garde son historique d'un an.
- **Une carte de plus, `BasketCard`** : le tableau du panier et ses agrégats. C'est un tableau de valeurs : il vient en tête du canvas, dans le groupe « Valeurs », avec la capitalisation.
- **Visuels du panier par la bibliothèque des spécialistes** :
  - le jeu `basket` gagne les métriques du panier ;
  - un nouveau jeu `correlation` porte la matrice, rendue par la carte de chaleur existante, étendue à 10 × 10 ;
  - trois modèles intégrés : « Corrélations du panier » et « Volatilités du panier » (Financial Analyst), « Plus haut historique et drawdowns » (Technical Analyst) ;
  - pour un panier construit, « Corrélations du panier » est toujours le premier visuel du Financial Analyst.
- **Réglage de Laya pour les structureurs** :
  - nouvelle intention `basket`, distincte de `comparison` ;
  - questions de routage et de sélection des cartes réécrites, avec le profil « structureur » dans l'état envoyé au moteur ;
  - jeu d'évaluation d'une trentaine de demandes types de structureurs et commande qui mesure les erreurs de routage du moteur réel.
- Le **Financial Analyst** est toujours activé pour un panier construit. Il commente le panier (dispersion, risque worst-of, niveau de volatilité) sans produire de chiffre.

## Capabilities

### New Capabilities
- `basket-analytics` : construction d'un panier (valeurs citées, critères, modification), métriques du panier (volatilités, corrélation, fondamentaux, technique, dividende, résultats), carte `BasketCard`, transmission du panier aux spécialistes.

### Modified Capabilities
- `ai-terminal` :
  - routage System One : intention `basket` et profil structureur ;
  - catalogue GenUI : `BasketCard` en plus ;
  - tableaux de valeurs en tête du canvas et capitalisation : `BasketCard` incluse ;
  - fetch à la demande : historique `max` ;
  - nouvelle exigence : jeu d'évaluation du routage System One.
- `agent-visuals` :
  - jeux de données liables : `basket` enrichi, nouveau jeu `correlation` ;
  - limites de rendu : carte de chaleur de 10 × 10 ;
  - modèles intégrés : trois modèles de panier ;
  - choix des visuels : « Corrélations du panier » en premier pour un panier construit.

## Impact

- **Backend** :
  - nouveau module pur `backend/app/basket.py` (alignement des séries, rendements, volatilités, corrélation, drawdowns, verdict de fondamentaux, sélection par critères) ;
  - `terminal_tools.py` : historique `max` à la demande, outils de panier ;
  - `terminal_service.py` : intention `basket`, lecture des paramètres de panier par le modèle léger, profil structureur dans l'état de routage, faits du panier transmis aux spécialistes et aux visuels ;
  - `terminal_ui.py` : `BasketCard`, rôle des cartes lu par Laya ;
  - `visual_grammar.py` et `visual_library.py` : champs du panier, jeu `correlation`, carte de chaleur de corrélation, trois modèles intégrés ;
  - `terminal_edit.py` : modification d'un panier avec recalcul de la carte et de ses visuels ;
  - `terminal_agents.py` : consigne panier du Financial Analyst ;
  - `cli.py` et `backend/evals/` : jeu d'évaluation du routage et commande d'évaluation.
- **Frontend** : `terminalTypes.ts`, `GenUIRenderer.tsx`, composant `BasketCard`, rendu de la carte de chaleur de corrélation dans `visuals.tsx`, styles dans `app.css`.
- **Dépendances** : aucune (calculs en Python pur sur au plus 10 séries).
- **Ordre** : ce change se fonde sur `add-specialist-agents` et `add-agent-visuals`, archivés le 2026-12-03.
- **`add-product-structurer`** : ce change lui fournit le panier construit et le jeu `correlation`. Il faudra le mettre à jour pour les réutiliser, au lieu de définir sa propre `CorrelationMatrixCard`.

## Hors périmètre

- **Carte de matrice de corrélation dédiée** : la matrice est un visuel du Financial Analyst, rendu par la carte de chaleur de la grammaire.
- **Historique `max` pour le screening des baisses** : le panier retenu par le screening garde 1 an de clôtures.
- **Ré-entraînement des poids de Laya** (`laya-train`). On ne l'envisage que si le jeu d'évaluation montre des erreurs de routage que la réécriture des questions ne corrige pas, et dans un change dédié.
- **Volatilité implicite** et surfaces de volatilité : aucune source dans le cache.
- **Pricing de produits structurés** (payoffs, Monte Carlo, coupons, barrières) : reste dans `add-product-structurer`.
- **Pondérations libres** : le panier est équipondéré.
- **Sauvegarde d'un panier** hors des vues sauvegardées existantes du Terminal.
- **Panier hors univers** : seules les 542 valeurs des 5 indices sont acceptées.
