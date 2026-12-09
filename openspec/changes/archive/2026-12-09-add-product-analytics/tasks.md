# Tasks

## 0. Prérequis

- [x] 0.1 Terminer l'essai réel (tâche 4.3) de `add-product-structurer` puis l'archiver ; vérifier que `openspec/specs/product-structurer/spec.md` existe et que `openspec validate add-product-analytics --strict` passe toujours.

## 1. Moteur d'analyse (`backend/app/product_analytics.py`, module pur)

- [x] 1.1 `structurer.py` : ajouter `min_levels` à `Paths` (minimum cumulé du panier agrégé à chaque observation, barrière américaine seulement) ; vérifier par un test que `touched` est inchangé et que tous les tests existants de `test_structurer.py` passent.
- [x] 1.2 Grille de sensibilité : axes glissants (barrière ou plancher × maturité), simulation tronquée par groupe de taux, coupon au pair (ou participation) et probabilité de perte par cellule ; tests : axes du Phoenix par défaut et axes décalés (spec), cellule centrale **égale au bit près** au coupon au pair de `structure()` en barrière européenne et américaine, tirets sans coupon positif, troncature identique à une simulation directe.
- [x] 1.3 Solveur : balayage des barrières, de la maturité et du plancher, valeur la plus protectrice qui atteint la cible, meilleur résultat si hors d'atteinte, refus d'un paramètre sans objet ; tests : barrière trouvée puis term sheet recalculée au même coupon au pair, maturité qui change de groupe de taux USD, cible hors d'atteinte, barrière de coupon du Phoenix plafonnée à la barrière de rappel, BRC sans barrière de coupon.
- [x] 1.4 Sensibilités : six chocs de marché et +2 points de volatilité par sous-jacent, mêmes tirages ; tests : central égal à la term sheet (valeur 100 % sans coupon donné), corrélation − 10 points plus chère pour un worst-of, sous-jacent le plus volatil nommé (corrélations égales), pas de section par sous-jacent pour une valeur seule.
- [x] 1.5 Backtest : lancements hebdomadaires, observations au calendrier, `Paths` historiques passés à `cashflows`, indicateurs, comparaison au simulé, seuil de 52 lancements, frise ; tests sur séries synthétiques : dates d'observation (exemple de mars 2008 de la spec), lancement trop récent exclu, barrière américaine franchie en séance, fréquences qui totalisent 100 %, motif sous 52 lancements, reproductibilité.
- [x] 1.6 Mesurer le temps de calcul d'un tour (Phoenix worst-of de 3 valeurs, barrière européenne puis américaine mensuelle sur 8 ans) ; noter les chiffres dans le design, et appliquer le repli de la décision 7 si le calcul dépasse 5 s.

## 2. Terminal

- [x] 2.1 `terminal_tools.py` : `product_closes(built)` (dates communes et matrice des clôtures, lues dans `long_series`) et taux par maturité candidate ; tests : panier Europe et Japon restreint aux séances communes, aucun appel réseau (adaptateur de test).
- [x] 2.2 `terminal_ui.py` : `BacktestCard`, `PricingGridCard`, `SensitivityCard` (mentions incluses), ajout à `PRODUCT_CARD_TYPES`, rôle pour Jev, ordre après la carte de stress ; test de sélection et d'ordre du canvas.
- [x] 2.3 `terminal_service.py` : calcul des analyses dans `_product`, cartes émises avec le produit, motif du backtest absent dans la réponse, faits du Structureur (`product_agent_facts`, sans frise) et routine du Structureur dans `terminal_agents.py` ; test `TestClient` : tour Phoenix complet avec les six cartes du produit dans l'ordre, puis panier à historique court sans `BacktestCard`.
- [x] 2.4 Résolution : `ProductSolve` dans `RequestReading` et `CanvasEdit`, `READING_PROMPT`, résolution sur un produit affiché et dans une demande de nouveau produit, réponse avec la valeur trouvée ou le meilleur résultat ; tests `TestClient` : « Quelle barrière me donne 8 % ? », maturité la plus courte sur un nouveau produit, cible hors d'atteinte sans changement des cartes.
- [x] 2.5 Ajustement : `_rebuilt_product` remplace les cartes d'analyse affichées et retire celle devenue incalculable avec son motif ; tests : maturité allongée qui fait tomber le backtest, valeur remplacée dans le panier qui recalcule les six cartes.
- [x] 2.6 `evals/routing_structurer.jsonl` : demandes de résolution sur un nouveau produit (intention `structuring`) ; vérifier que le jeu se charge et que les demandes de panier restent `basket`.

## 3. Frontend

- [x] 3.1 `terminalTypes.ts` : types des trois cartes ; vérifier par `npm run build`.
- [x] 3.2 `ProductAnalyticsCards.tsx` : backtest (bandeau, tableau « Simulé · Historique », frise avec infobulle et « Voir les données »), grille (carte de chaleur, case du produit, tirets), sensibilités (chocs, par sous-jacent, « fait le prix ») ; enregistrement dans `GenUIRenderer.tsx` ; styles dans `app.css` conformes à `DESIGN.md` ; tests Vitest des trois cartes (mentions, case mise en évidence, couleurs des issues, absence de la section par sous-jacent pour une valeur seule).
- [x] 3.3 `DESIGN.md` (paragraphe « Produit structuré ») et `PLAN.md` : les trois cartes et la résolution ; relecture.

## 4. Validation

- [x] 4.1 Exécuter `openspec validate add-product-analytics --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`.
- [ ] 4.2 Essai réel : Phoenix worst-of sur trois grandes valeurs US (long historique), puis « Quelle barrière me donne 8 % ? », puis passage à 5 ans ; vérifier la cohérence des chiffres entre term sheet, grille et sensibilités, la plausibilité du backtest (2008 et 2020 visibles dans la frise) et le temps de réponse.

## Workflow follow-up

- Archivé le 2026-12-09 sans l'essai réel 4.2, à la demande de l'utilisateur : l'essai est repris dans `simplify-structuring-response`, qui change l'affichage de ces cartes.
- Change suivant pressenti : optimiseur de sous-jacents (coupon × fondamentaux).
