# Design

> Les specs (`specs/product-structurer`, `specs/product-analytics`, `specs/ai-terminal`) ont la priorité sur ce document, sur `DESIGN.md`, sur `PLAN.md` et sur les README.

## Context

Voir proposal.md (Why). Ce qui existe :

- **Cartes candidates** (`terminal_service.py`, `_candidates`) : un tour de structuration propose toutes les cartes du produit (`product_cards` : term sheet, payoff, stress, puis backtest, grille et sensibilités), la `BasketCard`, et les cartes des valeurs (indicateurs, fondamentaux, graphique…) et des spécialistes.
- **Sélection** (`JevUISelector`, `terminal_ui.py`) : Jev décide de l'inclusion, de la priorité et de la densité de chaque carte. `ALWAYS_KEPT["structuring"]` force le panier et les six cartes du produit. Le tri place la term sheet en tête (`STOCK_TABLE_ORDER`), puis les autres cartes du produit (`PRODUCT_ORDER`).
- **État du produit** : le serveur est sans état. Le produit d'un ajustement est relu dans les cartes que le client renvoie : chaque carte de produit (`ProductCardBase`) porte `product_id`, `basket_id` et `params`. `_solve_on_shown_product` ne cherche que la `TermSheetCard` ; `_rebuilt_product` recalcule le produit et remplace par type les cartes affichées, la term sheet portant la liste des changements.
- **Lecture de la demande** (`_read_request`) : trois appels parallèles au modèle léger ; `ProductReading` donne les paramètres, une résolution ou un ajustement.
- **Structureur** (`terminal_agents.py`) : sortie `Opinion` (`headline`, `stance`, `points`, `risks`). Les règles communes demandent 3 points au plus et 1 à 2 risques ; son identité et sa routine sont celles d'un structureur qui parle à un structureur.
- **Envoi d'une demande depuis une carte** : `useTerminalActions()` (`structuring.ts`) expose `submit` et `running` ; le menu « Structurer » d'un tableau s'en sert déjà.
- **Profil** : `USER_PROFILE` (`terminal_ui.py`) décrit un structureur de banque privée. Il entre dans l'état du routage et de la sélection.
- **Payoff** : `PAYOFF_RANGE` va de −80 % à +60 % par pas de 2 points ; une barrière impaire (65 %) donne un exemple de perte hors de la grille.

## Goals / Non-Goals

**Goals :**
- Une seule règle d'affichage, déterministe : un tour de structuration montre trois cartes, plus ce que la demande nomme. Jev ne peut pas ajouter une carte de son propre chef.
- Les détails ajoutés plus tard ont exactement les chiffres du tour initial : même moteur, mêmes paramètres, même graine.
- Toute carte du produit suffit à l'ajuster, puisque la term sheet n'est plus toujours à l'écran.

**Non-Goals :**
- Changer le moteur, le backtest, la grille, les sensibilités ou la résolution.
- Rendre les détails accessibles sans le Terminal (export, impression).

## Decisions

### 1. `ProductSummaryCard` : des faits typés, des phrases composées côté frontend

La carte hérite de `ProductCardBase` (donc `product_id`, `basket_id`, `params`, mention de simulation) et porte :
- `underlyings` : nom et ticker de chaque sous-jacent, pour nommer « la moins performante des 3 valeurs » ou la valeur seule ;
- `stats` : la `ProductStats` du produit, sans l'échéancier des observations (coupon de référence, coupon juste, valeur au coupon demandé, probabilités, perte moyenne, durée de vie) ;
- `loss_example` : `{ performance, redemption }`, ou `null` pour la note (le plancher suffit) ;
- `backtest` : `{ launches, first_launch, last_launch, loss_frequency, early_recall_frequency }`, ou `null` avec `backtest_note`, la raison de son absence.

Le frontend compose les phrases dans un module pur, `productSummary.ts`, testé à part : une fonction par question et par mécanisme, avec les formats de `format.ts`.

- *Alternative écartée* : des phrases composées en Python. La typographie française (espaces fines, `−`, « % ») et les formats vivent dans `format.ts` ; les dupliquer en Python ferait deux sources de vérité. Les autres cartes du catalogue sont aussi des données typées que le frontend met en forme.

### 2. Exemple de perte calculé par le moteur

`structurer.py` expose `payoff_point(terms, coupon, participation, performance)`, le corps de la boucle de `payoff`, que `payoff` appelle pour chaque pas. L'exemple est pris à `protection_barrier_pct − 100 − 10` points, borné à −80 %, ce qui couvre une barrière impaire. Pour une barrière américaine, c'est le remboursement « barrière touchée ». Le remboursement inclut le dernier coupon quand le mécanisme le verse (reverse convertible), et la phrase le dit.

- *Alternative écartée* : interpoler la courbe du payoff. Le remboursement est linéaire par morceaux, mais une interpolation près de la barrière mélange les deux régimes.

### 3. Affichage par défaut : un filtre avant Jev

Pour l'intention `structuring`, `_candidates` ne propose que les cartes autorisées :
- toujours : la `ProductSummaryCard`, la `PayoffDiagramCard` et la synthèse du Structureur ;
- en plus, les détails nommés par la demande, lus dans `ProductReading.details` : `terms`, `basket`, `stress`, `backtest`, `grid`, `sensitivities`, `analyst` (avis du Financial Analyst).

`ALWAYS_KEPT["structuring"]` couvre tous ces types : ce qui est proposé est affiché, et Jev ne décide plus que de la priorité et de la densité. Un ordre propre à `structuring` remplace celui du tour : résumé, payoff, Structureur, puis term sheet, panier, stress, backtest, grille, sensibilités, Financial Analyst.

Si le produit n'a pas pu être simulé, la synthèse du Structureur (qui en donne la raison) et la `BasketCard`, s'il y en a une, sont proposées, pour que l'utilisateur voie sur quoi le produit a échoué.

- *Alternative écartée* : confier le choix à Jev, avec une consigne « préfère trois cartes ». Le profil et la demande d'un structureur l'ont jusqu'ici poussé à tout retenir. La spec exige un affichage prévisible, que seul un filtre garantit.

### 4. Détails demandés ensuite : une modification du produit affiché

`ProductReading` gagne `details`. Comme `_solve_on_shown_product`, une nouvelle fonction `_details_on_shown_product` convertit des détails demandés sans nouveau produit (aucune valeur citée, pas d'autre mécanisme), avec un seul produit affiché, en une `CanvasEdit` sur une carte de ce produit, sans nouvelle analyse. `CanvasEdit` gagne `show_details`.

Dans `_apply_edits`, une telle modification :
- reconstruit le produit à partir des `params` de la carte, sur son panier (`build_basket`, comme `_rebuilt_product`) ;
- renvoie, pour chaque détail demandé absent du canvas, la carte fraîche de `product_cards`, ou la `BasketCard` du panier reconstruit ;
- ne renvoie rien pour un détail déjà affiché, ni pour un backtest incalculable (la réponse en donne la raison).

Les cartes ajoutées passent par `card_ready`, comme les cartes modifiées.

Les cartes d'un produit visé par une modification ne sont pas élaguées au même tour : le payoff et l'avis restent à côté du détail demandé.

`analyst` n'est pas accepté ici : l'avis du Financial Analyst demande un spécialiste.

### 5. Ajustements depuis n'importe quelle carte du produit

`PRODUCT_CARD_TYPES` inclut `ProductSummaryCard`. `_solve_on_shown_product` et `_details_on_shown_product` cherchent les produits affichés par `product_id` sur toutes ces cartes, et non plus la seule term sheet. Dans `_rebuilt_product`, la liste des changements et les notes passent à la `ProductSummaryCard` (à défaut, à la term sheet), et les autres cartes reçoivent « recalculée ».

### 5b. Groupe « Produit » sur le canvas

Le canvas range les cartes du dernier tour en groupes (`groupCards`, `useTerminal.ts`) : « Valeurs » (tableaux), « Synthèse IA » (opinions), puis « Données vérifiées ». La term sheet tombait dans le dernier, sous les opinions. Un groupe « Produit », avec la `ProductSummaryCard` et la `PayoffDiagramCard` du dernier tour, s'insère entre « Valeurs » et « Synthèse IA » : le résumé et le payoff se lisent avant l'avis, et la règle « Tableau des valeurs en tête du canvas » (spec ai-terminal) reste vraie quand le panier est demandé. Les détails restent dans « Données vérifiées ».

- *Alternative écartée* : ranger le résumé dans « Valeurs ». Le titre du groupe mentirait sur son contenu.

### 6. Boutons de détail

La carte lit, via `useTerminalActions()`, les cartes du canvas, qu'on ajoute au contexte, et masque les détails déjà affichés pour son `productId`. Chaque bouton envoie une demande fixe par `submit` :

| Bouton | Demande |
| --- | --- |
| Term sheet | « Montre la term sheet de ce produit » |
| Panier | « Montre le panier de ce produit » |
| Stress test | « Montre le stress test de ce produit » |
| Backtest | « Montre le backtest de ce produit » |
| Grille des coupons | « Montre la grille des coupons de ce produit » |
| Sensibilités | « Montre les sensibilités de ce produit » |

Ces demandes entrent dans `evals/routing_structurer.jsonl`, avec un produit affiché sur le canvas : elles ne doivent pas lancer de nouvelle analyse.

### 7. Termes expliqués

Un dictionnaire `PRODUCT_TERMS` dans `help.ts` (barrière, remboursement anticipé, worst-of, effet mémoire, coupon juste), rendu par le mécanisme d'infobulle existant (`useTooltip`) sur les mots de la carte. Ces termes ne sont soulignés qu'à leur première occurrence dans la carte.

### 8. Structureur en clair

- Identité : le même expert, qui explique son avis à un investisseur non spécialiste.
- Règles de sortie : `headline` = verdict en une phrase ; 1 risque ; 2 points au plus, dont la variante et ce qu'elle change (coupon ou risque) ; les termes du métier sont remplacés par des mots courants (« la moins performante des valeurs », « remboursé par anticipation »), ou expliqués.
- La routine (lecture des faits) ne change pas : il voit toujours stress, backtest, grille et sensibilités.
- La carte du Structureur tronque ses listes à 2 points et 1 risque, pour que la limite tienne même si le modèle la dépasse.

### 9. Profil utilisateur inchangé

Un profil d'investisseur non structureur (« Investor who uses equity structured products … without being a structurer … wants short, plain-language answers ») a été essayé, puis écarté. Mesuré le 2026-12-09 sur les 18 demandes de structuration du jeu d'évaluation, deux passes identiques chacune :
- profil actuel (structureur de banque privée) : 15 / 18 ;
- profil d'investisseur : 14 / 18, « Quel coupon pour un autocall Athena sur Airbus, Safran et Thales ? » classée `general` ;
- avec « Athena » ajouté : 14 / 18 ; avec « asks for products to be designed or priced » : 8 / 18, les six demandes de détail comprises.

Le routage est trop sensible à ce texte pour un gain incertain : les réponses en clair viennent de l'affichage réduit et des consignes du Structureur, qui ne dépendent pas du profil. `USER_PROFILE` reste celui du structureur.

## Risks / Trade-offs

- [Le modèle léger ne reconnaît pas une demande de détail formulée librement (« et si ça tourne mal ? »)] → Les boutons envoient des demandes fixes, couvertes par le jeu d'évaluation ; une demande libre non reconnue lance une analyse ordinaire, sans perte.
- [Un détail recalculé à la demande coûte une simulation complète (backtest, grille, sensibilités compris)] → Même coût qu'un ajustement aujourd'hui, quelques secondes ; le moteur est déterministe, donc les chiffres sont ceux du tour initial.
- [Remplacer une valeur du panier sans la carte du panier à l'écran n'est plus possible directement] → Hors périmètre, dit dans la proposition : « montre le panier » d'abord, ou un nouveau produit.
- [Des vues sauvegardées contiennent des cartes du produit sans `ProductSummaryCard`] → Elles s'affichent comme avant ; un ajustement fonctionne, puisque toute carte du produit porte ses paramètres.
- [Phrases composées côté frontend : un mécanisme futur demandera ses propres phrases] → Une fonction par mécanisme dans `productSummary.ts`, testée ; un mécanisme inconnu tombe sur les chiffres seuls.

## Migration Plan

Aucune donnée à migrer : la nouvelle carte entre dans le catalogue, les anciennes restent valides. Retour arrière : `git revert`. Les vues sauvegardées après le changement qui contiennent une `ProductSummaryCard` ne se relisent plus après un retour arrière (validation stricte du catalogue) ; elles se recréent en relançant la demande.
