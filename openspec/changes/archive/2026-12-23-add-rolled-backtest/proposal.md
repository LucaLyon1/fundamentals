# Proposal

## Why

Le structureur veut savoir comment le produit qu'il compose se serait comporté s'il avait été détenu pendant plusieurs années, en le relançant à chaque rappel ou échéance, comme le ferait un client qui le renouvelle. Aujourd'hui, l'onglet Structuration ne donne que des probabilités simulées : rien ne montre le parcours réel d'un investissement sur l'historique du panier. Le backtest du Terminal (spec `product-analytics`) répond à une autre question, la fréquence des issues sur des lancements hebdomadaires qui se chevauchent, et le Terminal est en pause.

## What Changes

- Nouveau sous-onglet **« Backtest »** dans Structuration (`/structuration/backtest`), après « Monte Carlo ».
- **Un seul investissement de 100, relancé en continu** : le produit du formulaire est lancé au début de l'horizon. À chaque rappel anticipé ou échéance, il est relancé à la séance même, avec **les mêmes termes** (coupon, barrières, maturité, fréquences, mode de panier) et un strike remis au cours de ce jour. Tout ce qui a été remboursé, capital et coupons, est réinvesti à la relance.
- **Horizon** au choix : 5, 10 (par défaut) ou 20 ans, ou tout l'historique commun du panier. S'il est plus court que l'horizon demandé, le backtest part de la première séance commune et le dit.
- **Résultat** :
  - la courbe de valeur (base 100) du produit roulé, face au panier équipondéré détenu sur la même période ;
  - le rendement annualisé, la valeur finale et la pire baisse, pour l'un et l'autre ;
  - le nombre de rappels, d'échéances sans perte et d'échéances avec perte ;
  - le roll le plus défavorable ;
  - la table des rolls : lancement, issue, fin, total remboursé.
  - Le dernier produit, pas encore arrivé à son terme, est marqué « en cours » sans être valorisé.
- **Commentaire IA** : un paragraphe court, rédigé par Claude, qui lit uniquement les chiffres calculés. Il arrive après les chiffres. Sans clé API ou si l'appel échoue, l'écran reste complet, sans le commentaire.
- **Avertissements** : les performances passées ne préjugent pas des performances futures ; le panier est celui d'aujourd'hui (biais du survivant) ; les termes d'aujourd'hui sont appliqués au passé ; la performance est sans dividendes.
- Deux endpoints : `POST /api/products/backtest` (calcul) et `POST /api/products/backtest/commentary` (commentaire).

## Hors périmètre

- Recalculer le coupon à chaque relance avec la volatilité et les taux de l'époque. Décision de l'utilisateur, 2026-12-23 : les mêmes termes à chaque roll.
- Valoriser le produit entre deux dates de paiement : la courbe n'avance qu'aux paiements.
- Rémunérer le cash entre un coupon et la relance : il reste à 0 %.
- Les frais d'émission, le risque de crédit de l'émetteur, et les dividendes du panier détenu.
- Le backtest roulé dans le rapport PDF et dans la Comparaison des variantes.
- Le backtest du Terminal (`product-analytics`), qui reste inchangé.
- Un agent conversationnel qui composerait le produit à partir d'une phrase : seul le commentaire est rédigé par l'IA.

## Capabilities

### New Capabilities

- `product-backtest` : le sous-onglet Backtest de Structuration. Il couvre le roulement continu sur l'historique réel du panier, les indicateurs, la courbe face au panier détenu, la table des rolls, le commentaire IA, les avertissements et les endpoints.

### Modified Capabilities

- `product-builder` : la rangée des sous-onglets de Structuration gagne « Backtest », après « Monte Carlo ».
- `product-report` : le rapport PDF gagne la partie « Backtest historique », avant l'avertissement, sur l'horizon choisi dans le sous-onglet ; l'endpoint reçoit cet horizon.

## Impact

- **Backend** :
  - `product_analytics.py` : roulement continu, qui réutilise la planification des observations (`add_months`) et le moteur de paiements (`cashflows`) du backtest existant ;
  - `product_service.py` : contexte du produit, clôtures communes (`BasketData.product_closes`), coupon de référence ;
  - `main.py` : deux routes, et le client Anthropic déjà construit pour le Terminal (niveau `fast`).
- **Frontend** :
  - `router.ts` : nouveau sous-onglet ;
  - nouveau `BacktestPanel.tsx` (courbe, indicateurs, table, commentaire), sur le modèle du `MonteCarloPanel` (lancement à la demande, résultat périmé) ;
  - `api.ts`, `useProduct.ts` ;
  - `DESIGN.md` : le nouvel écran.
- **Données** : aucune nouvelle source. Le backtest lit l'historique complet déjà en cache pour les sous-jacents d'un produit.
- **Dépendances** : aucune nouvelle (`anthropic` est déjà installé).
