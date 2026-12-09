# Tasks

## 1. Carte « Le produit en clair » : données (backend)

- [x] 1.1 Extraire `payoff_point(terms, coupon, participation, performance)` de `payoff` dans `structurer.py` (design, décision 2), `payoff` l'appelant pour chaque pas. Vérifier par `test_structurer.py` que la courbe du payoff est inchangée sur les quatre mécanismes, et qu'un Phoenix à protection 60 % donne 50 % à −50 %, une protection à 65 % un point à −45 %, et une barrière américaine le remboursement « barrière touchée ».
- [x] 1.2 Ajouter `ProductSummaryCard` à `terminal_ui.py` (design, décision 1) : `underlyings`, `stats` sans échéancier, `loss_example`, `backtest` résumé ou `backtest_note` ; l'ajouter à `PRODUCT_CARD_TYPES`, au catalogue et à `CARD_PURPOSE`. La produire en tête de `product_cards`. Vérifier par `test_terminal_ui.py` et `test_terminal_tools.py` : validation stricte, exemple de perte d'un Phoenix à protection 60 % (−50 %, 50 %), note protégée sans exemple, résumé du backtest (900 lancements, 12 % de pertes, 71 % de rappels), raison donnée sans backtest.

## 2. Affichage réduit et détails sur demande (backend)

- [x] 2.1 Ajouter `details` à `ProductReading` et sa consigne à `PRODUCT_READING_PROMPT` (term sheet, panier, stress, backtest, grille, sensibilités, avis de l'analyste). Filtrer les candidates d'un tour `structuring` dans `_candidates`, adapter `ALWAYS_KEPT` et l'ordre propre à `structuring` (design, décision 3), avec le repli sans produit simulé. Vérifier par `test_api_terminal.py` et `test_api_structurer.py` les scénarios « Phoenix sur trois valeurs citées » (trois cartes, rien d'autre), « Ordre du canvas », « Cartes de valeurs écartées », « Détail demandé d'emblée » (backtest en plus), « Tour sans demande de détail » et un produit non simulé (Structureur et panier).
- [x] 2.2 Ajouter `show_details` à `CanvasEdit`, `_details_on_shown_product`, et son traitement dans `_apply_edits` (design, décision 4), sans élaguer les cartes du produit visé. Vérifier par `test_api_structurer.py` les scénarios « Détail demandé ensuite » (stress ajouté, mêmes chiffres qu'au tour initial, aucun `agent_started`), « Grille demandée », « Carte déjà affichée » (rien d'ajouté), le panier ajouté, et un backtest incalculable dont la réponse donne la raison.
- [x] 2.3 Ajustements et résolutions depuis n'importe quelle carte du produit (design, décision 5) : `_solve_on_shown_product` par `product_id`, changements portés par la `ProductSummaryCard` dans `_rebuilt_product`. Vérifier par `test_api_structurer.py` le scénario « Barrière et fréquence » avec seuls le résumé, le payoff et l'avis à l'écran, « Quelle barrière me donne 8 % ? » sans term sheet affichée, et « Valeur remplacée dans le panier » avec la `BasketCard` affichée.
- [x] 2.4 Ajouter à `evals/routing_structurer.jsonl` les six demandes des boutons de détail, avec un produit affiché sur le canvas (intention attendue : modification, sans nouvelle analyse), et « … avec le backtest » dans une demande de nouveau produit. Vérifier que le jeu se recharge (`read_rows`) sans erreur, et documenter le nombre de demandes dans `backend/README.md`.

## 3. Structureur (backend)

- [x] 3.1 Réécrire l'identité et les règles de sortie du Structureur (design, décision 8), et tronquer sa carte à 2 points et 1 risque. Vérifier par `test_terminal_agents.py` que le prompt contient les nouvelles règles, et par test que la carte d'une sortie à 3 points et 2 risques n'en garde que 2 et 1 (scénario « Avis en clair »).
- [x] 3.2 Mesurer avec `eval-routing` l'effet d'un profil d'investisseur non structureur sur les demandes de structuration. Fait : 15 / 18 avec le profil actuel, 14 / 18 avec le nouveau, 8 / 18 avec une variante ; profil actuel gardé (design, décision 9), sans changement de code.

## 4. Carte et boutons (frontend)

- [x] 4.1 Ajouter le type `ProductSummaryCard` à `terminalTypes.ts`, et `productSummary.ts` (design, décision 1) : phrases par mécanisme et par question, sous-jacent nommé en clair, exemple de perte, prix du coupon, passé. Vérifier par `productSummary.test.ts` les scénarios « Phoenix worst-of », « Note à capital protégé », « Effet mémoire », « Reverse convertible sur une valeur », « Protection à 60 % », « Note protégée », « Coupon demandé trop élevé », « Backtest disponible » et « Historique trop court ».
- [x] 4.2 Rendre la carte dans `ProductCards.tsx` et `GenUIRenderer.tsx` : phrases, chiffres clés (risque de perte, perte moyenne, durée de vie probable), mention de simulation, infobulles des termes (`PRODUCT_TERMS` dans `help.ts`, design, décision 7). Vérifier par `ProductCards.test.tsx` les scénarios « Ce que l'on peut perdre », « Durée de vie probable », « Infobulle de la barrière » (au clavier) et « Mention présente ». Ajouter le groupe « Produit » à `groupCards` et au canvas (design, décision 5b), et vérifier le scénario « Groupe « Produit » » dans `useTerminal.test.ts` et `TerminalCanvas.test.tsx`.
- [x] 4.3 Ajouter les cartes du canvas au contexte `TerminalActions`, et les boutons de détail (design, décision 6). Vérifier par test : « Bouton Stress test » (demande envoyée telle quelle), « Détail déjà affiché » (bouton absent), pas de bouton Panier pour une valeur seule ni Backtest sans backtest, boutons inactifs pendant un tour.
- [x] 4.4 Mettre à jour la section Terminal de `DESIGN.md` : anatomie de la carte « Le produit en clair » (phrases, chiffres clés, exemple de perte, boutons, termes soulignés) et affichage réduit d'un tour de structuration ; la description de la term sheet reste, comme détail. Vérifier `npm run lint` et `npm run build`.

## 5. Intégration

- [x] 5.1 Ajouter la ligne `simplify-structuring-response` à `PLAN.md`, puis exécuter `openspec validate simplify-structuring-response --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.
- [ ] 5.2 Essai réel avec `.\start.ps1` (reprend l'essai 4.2 d'`add-product-analytics`) : Phoenix worst-of sur trois grandes valeurs US. Vérifier :
  - trois cartes seulement, et des phrases justes face aux chiffres de la term sheet une fois demandée ;
  - le bouton « Stress test » puis « Backtest » ajoutent leurs cartes, avec les chiffres du résumé ;
  - « Quelle barrière me donne 8 % ? » puis le passage à 5 ans mettent à jour toutes les cartes affichées, le backtest retiré avec sa raison s'il devient incalculable ;
  - cohérence entre term sheet, grille et sensibilités ; 2008 et 2020 visibles dans la frise du backtest ;
  - temps de réponse d'un tour et d'un détail.

## Workflow follow-up

- Archiver le change après l'essai réel et la revue.
