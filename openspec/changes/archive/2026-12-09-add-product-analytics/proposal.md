# Proposal

## Why

Le Terminal sait pricer un produit structuré (`product-structurer`) : coupon au pair, probabilités neutres au risque, payoff et cinq stress. Il manque trois questions que le structureur se pose à chaque produit :
- **« Qu'est-ce qui serait arrivé au client ? »** Le Monte Carlo neutre au risque donne une valeur, pas une expérience vécue. Un backtest sur l'historique réel du panier y répond, et les études du marché montrent que le résultat d'un autocall dépend fortement de sa date de lancement.
- **« Que faut-il bouger pour atteindre le coupon que veut le client ? »** Aujourd'hui, il faut ajuster la barrière à tâtons, un tour après l'autre.
- **« Quel paramètre fait le prix ? »** Les stress existants mesurent des chocs extrêmes, pas la sensibilité fine du coupon à la corrélation, à la volatilité, au dividende ou à un sous-jacent.

Les trois réutilisent le moteur de `structurer.py` et les historiques complets déjà en cache pour le panier : aucune nouvelle source de données.

## What Changes

- **Backtest sur dates de lancement glissantes** : le produit affiché, au coupon de référence, est relancé à chaque semaine de l'historique commun du panier, sur les clôtures réelles. Python calcule la fréquence de rappel par observation, la fréquence de perte, la perte moyenne, le pire cas, la durée de vie moyenne et le rendement annualisé moyen, et les met en regard des probabilités simulées. Nouvelle carte `BacktestCard`, avec la frise des résultats par date de lancement.
- **Grille de sensibilité** : le coupon au pair (ou la participation de la note protégée) et la probabilité de perte sur une grille de 5 × 5, barrière de protection (ou plancher) × maturité, centrée sur le produit affiché. Nouvelle carte `PricingGridCard`.
- **Solveur inverse** : « Quelle barrière me donne 8 % ? » Python cherche la valeur la plus protectrice d'un paramètre (barrière de protection, barrière de coupon, maturité, plancher) qui atteint le coupon (ou la participation) cible, puis ajuste le produit sur place. Si la cible est hors d'atteinte, le produit reste inchangé et la réponse donne le meilleur résultat possible.
- **Sensibilités** : la variation du coupon au pair et de la valeur du produit pour ±10 points de corrélation, ±2 points de volatilité et ±0,5 point de dividende, puis l'effet de +2 points de volatilité sur chaque sous-jacent pris seul, pour nommer celui qui fait le prix. Nouvelle carte `SensitivityCard`.
- **Intégration au Terminal** : les trois cartes accompagnent toujours un produit, elles sont recalculées et remplacées sur place à chaque ajustement du produit ou de son panier, et leurs faits sont transmis au spécialiste Structureur.
- **Avertissement** propre au backtest : performance passée, composition actuelle du panier (biais du survivant), lancements qui se chevauchent, coupon d'aujourd'hui appliqué au passé.

## Capabilities

### New Capabilities
- `product-analytics` : analyses d'un produit structuré au-delà de son pricing (backtest historique, grille de sensibilité, solveur inverse, sensibilités aux paramètres de marché), leurs cartes et leur place dans le Terminal.

### Modified Capabilities
_Aucune._ Les cartes, la sélection et l'ajustement existants de `product-structurer` ne changent pas ; ce change n'ajoute que des exigences.

## Impact

- **Prérequis** : `add-product-structurer` archivé (sa spec `product-structurer` devient la base de celle-ci).
- **Backend** :
  - nouveau module pur `backend/app/product_analytics.py` (numpy) : backtest, grille, solveur, sensibilités ;
  - `structurer.py` : la simulation garde aussi le minimum cumulé du panier à chaque observation (barrière américaine sur la grille et le solveur) ; rien d'autre ne change ;
  - `terminal_tools.py` : clôtures quotidiennes du panier alignées sur les dates communes, lues dans l'historique complet en cache ;
  - `terminal_service.py` et `terminal_edit.py` : calcul des analyses avec le produit, demande de résolution (`productSolve`), remplacement sur place ;
  - `terminal_ui.py` : trois cartes, sélection et ordre du canvas ;
  - `terminal_agents.py` : faits du Structureur ;
  - `evals/routing_structurer.jsonl` : demandes de résolution.
- **Frontend** : `terminalTypes.ts`, `components/terminal/ProductCards.tsx` (ou un fichier voisin), `GenUIRenderer.tsx`, `styles/app.css`.
- **Dépendances** : aucune nouvelle.
- **Temps de calcul** : une dizaine à une vingtaine de simulations de plus par tour de structuration (voir design, décision 7).

## Hors périmètre

- Optimiseur de sous-jacents (choix du panier qui maximise le coupon sous contraintes) : change suivant.
- Carnet de produits vivants, suivi du cycle de vie, alertes de barrière.
- Volatilité implicite, skew, spread de financement de l'émetteur, marge de structuration : le pricing reste celui de `product-structurer`.
- Axes de la grille choisis par l'utilisateur : les axes sont fixes (barrière de protection ou plancher × maturité).
- Résolution sur la barrière de rappel, la dégressivité ou la fréquence d'observation ; résolution de plusieurs paramètres à la fois.
- Backtest avec les coupons historiques de chaque époque, coûts, risque de crédit de l'émetteur, ou TRI exact tenant compte des dates de coupon.
- Scénarios PRIIPs, indicateur SRI, export PDF.
