# Design

> Les specs (`specs/product-structurer`) ont la priorité sur ce document, sur `DESIGN.md`, sur `PLAN.md` et sur les README.

## Context

Voir proposal.md (Why). Le code de `simplify-structuring-response` est en place (commit 5de5bd1), et ce change le réoriente plutôt qu'il ne repart du code d'avant :

- **Sélection** (`terminal_ui.py`) :
  - `structuring_slot`, `STRUCTURING_ORDER` et `structuring_cards` filtrent les candidates d'un tour `structuring` à trois cartes, plus les détails nommés dans `ProductReading.details` (`DetailKind` : `terms`, `basket`, `stress`, `backtest`, `grid`, `sensitivities`, `analyst`) ;
  - le tri de `JevUISelector.select` suit `STRUCTURING_ORDER` ;
  - avant ce commit, `STOCK_TABLE_ORDER` plaçait la term sheet en tête et `PRODUCT_ORDER` rangeait les autres cartes du produit ;
  - `ALWAYS_KEPT["structuring"]` gardait le panier et toutes les cartes du produit.
- **Cartes** : `product_cards` produit déjà la `ProductSummaryCard` en tête, avec les six autres cartes du produit.
- **Détails sur un produit affiché** (`terminal_service.py`) :
  - `_details_on_shown_product` convertit les détails demandés en `CanvasEdit.show_details` ;
  - `_detail_results` ajoute les cartes absentes ;
  - `_carrier` choisit la carte qui porte la liste des changements : le résumé, à défaut la term sheet.
- **Ajustement depuis toute carte** : `_shown_product` cherche le produit sur toutes les `PRODUCT_CARD_TYPES`, résumé compris. C'est déjà le comportement voulu.
- **Canvas** (`useTerminal.ts`) : `PRODUCT_HEAD` range le résumé et le payoff dans le groupe « Produit » ; les autres cartes du produit tombent dans « Données vérifiées », sous les opinions.
- **Frontend** : `DetailButtons` dans `ProductCards.tsx` lit les cartes du canvas via `useTerminalActions()`. C'est sa seule utilisation du champ `cards` du contexte.
- **Structureur** (`terminal_agents.py`) : identité et `output_rules` réécrites pour un non-spécialiste, carte tronquée à 2 points et 1 risque.

## Goals / Non-Goals

**Goals :**
- Revenir à l'affichage expert d'avant le commit 5de5bd1, avec la term sheet en tête du groupe « Produit » sur le canvas, et non plus sous les opinions.
- Garder un seul mécanisme « à la demande », réduit à la carte en clair.
- Retirer le code devenu inutile, plutôt que de le laisser inactif.

**Non-Goals :**
- Toucher aux phrases de la carte en clair (`productSummary.ts`), à l'exemple de perte (`payoff_point`) ou aux infobulles (`PRODUCT_TERMS`) : ils sont repris tels quels.
- Réafficher à la demande une carte de détail élaguée (« remontre la term sheet ») : on relance le produit.

## Decisions

### 1. Sélection : retour à l'ordre expert, sans filtre

On supprime `structuring_cards`, `structuring_slot` et `STRUCTURING_ORDER`, et on rétablit le tri d'avant :
- `STOCK_TABLE_ORDER` : la term sheet, puis les tableaux de valeurs ;
- `PRODUCT_ORDER` : les cartes du produit, dans l'ordre de `PRODUCT_CARD_TYPES`.

`ALWAYS_KEPT["structuring"]` redevient le panier et les cartes du produit, sauf la `ProductSummaryCard`. Le Financial Analyst et les cartes des valeurs (indicateurs, fondamentaux, cours) redeviennent des candidates ordinaires, que Jev retient ou non.

`PRODUCT_CARD_TYPES` met la `ProductSummaryCard` en dernier : la carte suit les cartes d'analyse dans le flux comme sur le canvas.

La carte en clair n'entre dans les candidates que si `"summary"` figure dans `reading.details` ; sinon `_candidates` l'écarte. Elle est alors toujours retenue.

- *Alternative écartée* : garder `structuring_cards` avec un ensemble « par défaut » élargi. Ce filtre écarterait encore les cartes des valeurs et l'avis de l'analyste, que le structureur peut vouloir voir : c'est sa vue fondamentale des sous-jacents.

### 2. Un seul détail : `summary`

`DetailKind` devient `Literal["summary"]`. On garde les champs `ProductReading.details` et `CanvasEdit.show_details`, ainsi que `_details_on_shown_product` et `_detail_results`, mais réduits à ce cas :
- la consigne du modèle léger ne décrit plus que « summary : une explication en clair du produit, pour un non-spécialiste (« explique-le en clair », « comment l'expliquer à un client ») » ;
- `DETAIL_CARD_TYPES` vaut `{"summary": "ProductSummaryCard"}` ;
- les branches `basket` et `analyst` disparaissent.

- *Alternative écartée* : un booléen `summary: bool`. Plus lisible, mais il faut alors réécrire la lecture, la fusion des trois lectures, `CanvasEdit` et leurs tests. La liste réduite garde le code en place, et un autre détail reste facile à ajouter si le structureur en demande un.

### 3. La term sheet porte les changements

`_carrier` cherche la term sheet, à défaut la carte en clair, à défaut la carte visée. `_shown_product` ne trie plus le résumé en tête : la première carte du produit affichée suffit. L'ajustement depuis toute carte (décision 5 de l'ancien change) est conservé tel quel.

### 4. Groupe « Produit » : toutes les cartes du produit

`PRODUCT_HEAD` (`useTerminal.ts`) devient l'ordre complet : term sheet, payoff, stress, backtest, grille, sensibilités, carte en clair. Le groupe se place toujours entre « Valeurs » et « Synthèse IA ». Le panier reste en tête dans « Valeurs », conformément à la règle « Tableau des valeurs en tête du canvas » (spec ai-terminal) : on lit les sous-jacents, puis le produit, puis les avis.

- *Alternative écartée* : mettre « Produit » au-dessus de « Valeurs ». Il faudrait modifier la spec ai-terminal, alors que le panier, court, ne gêne pas la lecture de la term sheet.

### 5. Retraits côté frontend

`DetailButtons` et ses tests sont supprimés. Le champ `cards` du contexte `TerminalActions` n'a plus d'autre lecteur : il est retiré avec son alimentation dans `TerminalPage.tsx`. La carte en clair garde ses phrases, ses chiffres clés, ses infobulles et sa mention.

### 6. Structureur : retour au texte d'avant

On rétablit l'identité et les `output_rules` du Structureur telles qu'avant le commit 5de5bd1 (`git show 5de5bd1^:backend/app/terminal_agents.py`), et on retire la troncature de sa carte à 2 points et 1 risque. Ses faits (backtest, grille, sensibilités) ne changent pas.

### 7. Jeu d'évaluation

Dans `evals/routing_structurer.jsonl` :
- on retire les six demandes des boutons de détail et la demande « … avec le backtest » ;
- on ajoute « Explique-moi ce produit en clair » et « Comment je l'explique à un client ? », avec un produit affiché (modification, sans nouvelle analyse) ;
- on ajoute « Structure-moi un Phoenix worst-of sur ASML, SAP et LVMH, et explique-le en clair » (`structuring`, détail `summary`).

## Risks / Trade-offs

- [Le modèle léger lit encore d'anciennes formulations comme des détails : « montre le stress test » sur un produit affiché] → Avec un seul détail possible, il ne peut plus en tirer qu'une carte en clair à tort. Le jeu d'évaluation garde une demande de ce type, avec pour attente « aucun détail ».
- [Un tour expert affiche à nouveau une douzaine de tableaux et de graphiques, ce que `simplify-structuring-response` voulait éviter] → C'est voulu pour un structureur. L'essai réel avec lui dira s'il faut alléger, et quoi.
- [Des vues sauvegardées sous l'ancien change n'ont qu'un résumé, un payoff et un avis] → Elles s'affichent telles quelles, et un ajustement fonctionne, puisque toute carte du produit porte ses paramètres.

## Migration Plan

- Aucune donnée à migrer.
- Le dossier `openspec/changes/simplify-structuring-response` est supprimé : ses deltas n'ont jamais été fusionnés dans `openspec/specs/`, et l'historique git le conserve.
- Retour arrière : `git revert` du commit de ce change.
