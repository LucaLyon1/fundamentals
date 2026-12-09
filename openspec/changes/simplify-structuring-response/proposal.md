# Proposal

## Why

Un tour de structuration affiche aujourd'hui huit cartes : term sheet et échéancier, panier, payoff, stress, backtest, grille, sensibilités et l'avis du Structureur, soit une douzaine de tableaux et de graphiques. C'est l'établi d'un structureur, alors que l'utilisateur du Terminal est un investisseur qui veut savoir, en clair, ce que le produit rapporte, ce qu'il peut faire perdre, s'il est bien payé et comment il se serait comporté par le passé. Le profil utilisateur lu par System One décrit même l'utilisateur comme un structureur de banque privée, ce qui oriente tout le Terminal vers des réponses d'expert.

## What Changes

- **Nouvelle carte « Le produit en clair »** (`ProductSummaryCard`), en tête de chaque tour de structuration. Elle répond, en phrases et en quelques chiffres, à quatre questions :
  - ce que vous recevez : coupon, rythme, condition de versement, remboursement anticipé, durée maximale ;
  - ce que vous pouvez perdre : probabilité simulée de perte en capital, perte moyenne, et un exemple chiffré (« si la moins performante finit à −50 %, vous récupérez 50 % ») ;
  - le prix : coupon juste hors marge, ou valeur du coupon demandé face au coupon juste ;
  - le passé : fréquence des pertes et des remboursements anticipés au backtest, ou la raison de son absence.
- **BREAKING (Terminal)** : un nouveau tour de structuration n'affiche plus que trois cartes : « Le produit en clair », le payoff et l'avis du Structureur. Term sheet, panier, stress, backtest, grille, sensibilités et avis du Financial Analyst ne sont plus affichés par défaut.
- **Détails sur demande** : ces cartes restent calculées à chaque tour (le Structureur s'en sert). Elles s'affichent quand l'utilisateur les demande, dans la demande initiale (« … et montre le backtest ») ou ensuite (« montre le stress test »), sans relancer les spécialistes. La carte « Le produit en clair » porte des boutons de détail qui envoient ces demandes comme une demande tapée.
- **Termes expliqués** : barrière, remboursement anticipé (autocall), worst-of, effet mémoire et coupon juste (au pair) portent une infobulle en langage courant dans la carte « Le produit en clair ».
- **Avis du Structureur pour un non-spécialiste** : un verdict en une phrase, le risque principal en une phrase, une variante avec ce qu'elle coûte ou rapporte, sans jargon non expliqué.
- Les ajustements et les résolutions (« baisse la barrière à 50 % », « quelle barrière me donne 8 % ? ») portent sur le produit affiché, quelle que soit la carte du produit à l'écran, et remplacent sur place toutes ses cartes affichées.
- La simulation, le backtest, la grille, les sensibilités et les chiffres des cartes existantes ne changent pas.

**Hors périmètre :**
- une bascule « vue simple / vue experte » ou un réglage par l'utilisateur ;
- les calculs : moteur de simulation, backtest, grille, sensibilités et résolution restent tels quels ;
- remplacer une valeur du panier quand la carte du panier n'est pas affichée : l'utilisateur l'affiche d'abord (« montre le panier ») ou demande un nouveau produit ;
- les vues sauvegardées existantes, qui gardent leurs cartes telles qu'enregistrées ;
- les autres intentions du Terminal (panier, screening, valeurs, macro) ;
- le profil utilisateur lu par System One, inchangé : un profil d'investisseur non structureur dégradait le routage des demandes de structuration (design, décision 9) ;
- un glossaire général des produits structurés hors des infobulles de la carte.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `product-structurer` :
  - ajout de la carte « Le produit en clair » et de son contenu (ce que l'on reçoit, sous-jacent nommé en clair, exemple de perte, prix du coupon, le produit dans le passé), de ses termes expliqués, de ses boutons de détail, de l'affichage des détails sur demande et de l'avis du Structureur en clair ;
  - « Intention de structuration », « Sélection des cartes du produit », « Ajustement d'un produit affiché » et « Avertissement de simulation indicative » adaptés à l'affichage réduit.
- `product-analytics` : « Cartes d'analyse dans le canvas » est retirée, remplacée par « Cartes d'analyse sur demande ».
- `ai-terminal` :
  - « Structuration depuis un tableau de valeurs » : le tour affiche la carte « Le produit en clair ».

## Impact

- **Backend** :
  - `terminal_ui.py` : modèle `ProductSummaryCard`, son rôle dans `CARD_PURPOSE`, ordre du canvas, cartes toujours retenues pour `structuring` ;
  - `terminal_service.py` : cartes candidates d'un tour de structuration, lecture des détails demandés, ajout des détails sur un produit affiché, ajustements et résolutions à partir de n'importe quelle carte du produit ;
  - `terminal_edit.py` : détails demandés dans une modification de carte ;
  - `terminal_agents.py` : règles de sortie du Structureur ;
  - tests : `test_terminal_ui.py`, `test_terminal_tools.py`, `test_api_terminal.py`, `test_api_structurer.py`, `test_terminal_agents.py`, `test_terminal_edit.py`, et `evals/routing_structurer.jsonl` pour les demandes de détail.
- **Frontend** :
  - nouveau rendu de la carte dans `ProductCards.tsx`, avec boutons de détail et infobulles ;
  - types (`terminalTypes.ts`), libellés (`terminalLabels.ts`), `GenUIRenderer.tsx` ;
  - tests associés.
- **Documentation** : section Terminal de `DESIGN.md` (anatomie de la carte), nouvelle ligne de `PLAN.md`.
