# Proposal

## Why

L'utilisateur du Terminal est un structureur de banque privée. Le change `simplify-structuring-response`, appliqué mais pas archivé, partait d'une autre prémisse, un investisseur non structureur. Il masquait donc la term sheet, le panier, le stress, le backtest, la grille et les sensibilités derrière des boutons, et réécrivait l'avis du Structureur pour un non-spécialiste. Ce change remet ces outils en tête. Il garde l'explication en clair d'un produit, mais seulement à la demande : le structureur en a besoin quand il présente un produit à un conseiller ou à un client.

## What Changes

- **Affichage expert par défaut**, comme dans les specs en vigueur (`product-structurer`, `product-analytics`). Un tour de structuration montre le panier, la term sheet, le payoff, le stress, le backtest, la grille et les sensibilités, puis l'avis du Structureur et, si Jev le retient, celui du Financial Analyst.
- **Groupe « Produit » sur le canvas**, juste sous le groupe « Valeurs » et au-dessus de « Synthèse IA ». Il range les cartes du produit dans cet ordre : term sheet, payoff, stress, backtest, grille, sensibilités. Aujourd'hui, la term sheet tombe dans « Données vérifiées », sous les opinions.
- **Nouvelle carte « Le produit en clair »** (`ProductSummaryCard`), affichée seulement à la demande. On la demande dans la requête qui crée le produit (« … et explique-le en clair »), ou ensuite pour un produit affiché (« explique-moi ce produit en clair »), sans relancer de spécialiste. Elle répond en phrases à quatre questions :
  - ce que l'on reçoit ;
  - ce que l'on peut perdre, avec un exemple chiffré ;
  - le prix du coupon face au coupon juste ;
  - le passé du produit au backtest.

  Les termes du métier y portent une infobulle. Elle se range en dernier dans le groupe « Produit ».
- **Ajustement depuis n'importe quelle carte du produit** : un ajustement (« baisse la barrière à 50 % ») ou une résolution (« quelle barrière me donne 8 % ? ») vise le produit affiché, même si la term sheet a été élaguée. Toutes ses cartes affichées sont remplacées sur place, la carte « Le produit en clair » comprise.
- **Avis du Structureur d'expert à expert**, inchangé par rapport à la spec en vigueur. La réécriture pour un non-spécialiste et la troncature à 2 points et 1 risque de `simplify-structuring-response` sont retirées.
- **Retrait de `simplify-structuring-response`** : son dossier de change est supprimé sans archivage. Ses deltas de spec ne sont jamais entrés dans `openspec/specs/`. Les pièces encore utiles de son code sont reprises ici : carte « Le produit en clair », exemple de perte, termes expliqués, demande sur un produit affiché, ajustement depuis toute carte, groupe « Produit ». Le reste est retiré du code : affichage réduit, boutons de détail, cartes de valeurs écartées, Structureur en clair.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `product-structurer` :
  - ajout de la carte « Le produit en clair », avec son contenu (réception, perte, prix, passé, termes) et son affichage à la demande ;
  - « Sélection des cartes du produit » : groupe « Produit » et place de la carte en clair ;
  - « Ajustement d'un produit affiché » : depuis toute carte du produit, et toutes ses cartes affichées remplacées ;
  - « Avertissement de simulation indicative » : la carte en clair porte aussi la mention.

## Impact

- **Code déjà en place** (commit 5de5bd1), à ajuster plutôt qu'à réécrire.
- **Backend** :
  - `terminal_ui.py` : ordre et sélection d'un tour `structuring` (retour à l'ordre expert, `ALWAYS_KEPT` d'avant), carte en clair hors des candidates sauf à la demande ;
  - `terminal_service.py` : `details` réduit à la carte en clair, filtrage de `_candidates` retiré, liste des changements portée par la term sheet ;
  - `terminal_agents.py` : identité et règles de sortie du Structureur rétablies, troncature retirée ;
  - `evals/routing_structurer.jsonl` : demandes de détail remplacées par des demandes d'explication en clair.
- **Frontend** :
  - `useTerminal.ts` : contenu et ordre du groupe « Produit » ;
  - `ProductCards.tsx` : boutons de détail retirés ;
  - `structuring.ts` : cartes du canvas retirées du contexte `TerminalActions` si plus rien ne s'en sert.
- **Tests** : `test_api_structurer.py`, `test_api_terminal.py`, `test_terminal_agents.py`, `ProductCards.test.tsx`, `useTerminal.test.ts`, `TerminalCanvas.test.tsx`.
- **Documentation** : section Terminal de `DESIGN.md`, ligne 21 de `PLAN.md`, nombre de demandes du jeu d'évaluation dans `backend/README.md`.
- **Dépendances** : aucune.

## Hors périmètre

- Les calculs : moteur de simulation, backtest, grille, sensibilités et résolution restent tels quels.
- Le profil utilisateur lu par System One (`USER_PROFILE`), déjà celui d'un structureur.
- Les écarts du pricing avec une cotation d'émetteur (volatilité implicite, skew, spread de financement, marge) : à traiter après un essai avec le structureur.
- Une bascule « vue simple / vue experte », ou un réglage persistant de l'affichage.
- L'export de la carte en clair (PDF, e-mail, document client) et sa version en anglais.
- Les vues sauvegardées sous `simplify-structuring-response` : elles gardent leurs cartes telles qu'enregistrées.
- Les autres intentions du Terminal (panier, screening, valeurs, macro).
