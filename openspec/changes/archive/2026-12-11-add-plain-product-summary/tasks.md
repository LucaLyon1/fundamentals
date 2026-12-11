# Tasks

## 1. Retrait de l'ancien change

- [x] 1.1 Supprimer le dossier `openspec/changes/simplify-structuring-response`. Vérifier que `openspec list --json` ne le montre plus, et que `openspec validate add-plain-product-summary --strict` passe.

## 2. Sélection expert (backend)

- [x] 2.1 Dans `terminal_ui.py` (design, décision 1) :
  - supprimer `structuring_slot`, `STRUCTURING_ORDER` et `structuring_cards` ;
  - rétablir `STOCK_TABLE_ORDER` avec la term sheet en tête, et `PRODUCT_ORDER` ;
  - mettre la `ProductSummaryCard` en dernier dans `PRODUCT_CARD_TYPES` ;
  - rétablir `ALWAYS_KEPT["structuring"]` : panier et cartes du produit, sans la carte en clair ni `ThesisSynthesisCard` ;
  - rétablir le tri unique de `JevUISelector.select`.

  Vérifier par `test_terminal_ui.py` que la term sheet passe en tête, suivie du panier et des autres cartes du produit dans l'ordre de la spec.
- [x] 2.2 Réduire `DetailKind` à `"summary"` et `DETAIL_CARD_TYPES` à la carte en clair (design, décision 2). Dans `terminal_service.py` :
  - écarter la `ProductSummaryCard` des candidates sauf si `"summary"` est demandé ;
  - retirer le filtre `structuring_cards` et la condition `"analyst" in details` sur les visuels ;
  - réécrire la consigne `details` de `PRODUCT_READING_PROMPT` ;
  - simplifier `_details_on_shown_product` et `_detail_results` (branches `basket` et `analyst` retirées).

  Vérifier par `test_api_structurer.py` les scénarios « Tour sans demande d'explication », « Explication demandée d'emblée », « Explication demandée ensuite » (aucun `agent_started`, mêmes chiffres que la term sheet) et « Carte déjà affichée », puis « Phoenix sur trois valeurs citées » et « Ordre du canvas » de la spec en vigueur. Retirer les tests des détails supprimés.
- [x] 2.3 Dans `_carrier`, préférer la term sheet, puis la carte en clair ; dans `_shown_product`, retirer le tri du résumé en tête (design, décision 3). Vérifier par `test_api_structurer.py` le scénario « Barrière et fréquence » (changements portés par la term sheet) et « Term sheet élaguée » (résolution sur le payoff et la carte en clair seuls).
- [x] 2.4 Mettre à jour `evals/routing_structurer.jsonl` (design, décision 7) et le nombre de demandes dans `backend/README.md`. Vérifier que le jeu se recharge (`read_rows`) sans erreur.

## 3. Structureur d'expert à expert (backend)

- [x] 3.1 Rétablir l'identité et les `output_rules` du Structureur d'avant le commit 5de5bd1 dans `terminal_agents.py`, et retirer la troncature à 2 points et 1 risque dans `terminal_service.py` (design, décision 6). Vérifier par `test_terminal_agents.py` que le prompt n'exige plus de mots courants, et par test qu'une sortie à 3 points et 2 risques est gardée entière.

## 4. Canvas et carte (frontend)

- [x] 4.1 Étendre `PRODUCT_HEAD` dans `useTerminal.ts` à toutes les cartes du produit, dans l'ordre de la spec (design, décision 4). Vérifier par `useTerminal.test.ts` et `TerminalCanvas.test.tsx` les scénarios « Groupe « Produit » » (term sheet en tête, stress et sensibilités dans le groupe, pas dans « Données vérifiées ») et « Carte en clair dans le groupe ».
- [x] 4.2 Supprimer `DetailButtons` de `ProductCards.tsx`, et le champ `cards` du contexte `TerminalActions` (`structuring.ts`, `TerminalPage.tsx`) (design, décision 5). Vérifier par `ProductCards.test.tsx` que la carte en clair garde phrases, chiffres clés, infobulles et mention, sans bouton, et que `npm run lint` ne signale aucun import ou symbole orphelin.
- [x] 4.3 Mettre à jour la section Terminal de `DESIGN.md` : affichage expert d'un tour de structuration, groupe « Produit », carte en clair à la demande et sans boutons. Vérifier `npm run build`.

## 5. Intégration

- [x] 5.1 Remplacer la ligne 21 de `PLAN.md` par `add-plain-product-summary` (avec la mention du retrait de `simplify-structuring-response`), puis exécuter `openspec validate add-plain-product-summary --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`. Vérifier que tout passe.
- [ ] 5.2 Essai réel avec `.\start.ps1`, idéalement avec le structureur : Phoenix worst-of sur trois grandes valeurs US. Vérifier :
  - panier, puis groupe « Produit » avec la term sheet en tête, puis l'avis du Structureur d'expert à expert ;
  - « Explique-moi ce produit en clair » ajoute la carte en dernier du groupe, avec des phrases justes face à la term sheet ;
  - « Quelle barrière me donne 8 % ? » puis le passage à 5 ans remplacent toutes les cartes affichées, carte en clair comprise ;
  - temps de réponse d'un tour et d'une explication.

  Noter ce que le structureur utilise, ignore ou réclame.

  Non fait : après l'entretien du 11 décembre 2026, le Terminal est mis en pause (change `pause-terminal`). Le change est archivé sans cet essai.

## Workflow follow-up

- Archiver le change après l'essai réel et la revue.
