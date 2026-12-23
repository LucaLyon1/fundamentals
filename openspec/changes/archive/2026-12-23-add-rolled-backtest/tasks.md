# Tasks

## 1. Moteur du roulement (backend, module pur)

- [x] 1.1 Extraire `launch_paths` du `backtest` existant de `product_analytics.py` et le faire appeler par celui-ci ; vérifier : `pytest tests/test_product_analytics*.py` passe sans modification des tests
- [x] 1.2 Écrire `rolled_backtest(terms, dates, closes, reference, horizon)` : départ selon l'horizon, boucle des rolls, relance à la séance de fin, réinvestissement du total, roll en cours (décision 2), refus sans roll terminé ; vérifier par des tests sur des clôtures synthétiques : rappel puis relance, échéance avec perte (facteur 0,66), barrière américaine touchée, roll en cours, historique plus court que l'horizon
- [x] 1.3 Calculer les montants de coupon datés (décision 3) et la courbe en paliers ; vérifier par un test que leur somme égale `reference × unit` pour un Phoenix avec et sans mémoire, et que le bonus est rapporté au prix juste
- [x] 1.4 Calculer le panier détenu équipondéré, les rendements annualisés jusqu'à la fin du dernier roll terminé, les pires baisses, les compteurs d'issues et le pire roll ; vérifier par des tests de valeurs attendues calculées à la main

## 2. Service et endpoints

- [x] 2.1 `ProductService.backtest(request, horizon)` : contexte, coupon de référence (décision 4) et libellé saisi / au pair, clôtures communes, refus motivés ; vérifier dans `test_api_products.py` (ou un nouveau `test_api_backtest.py`) : résultat sur un panier du fixture, refus sans valeur au pair, deux appels identiques
- [x] 2.2 Route `POST /api/products/backtest` avec 422 par champ, horizon compris (5, 10, 20, max) ; vérifier par un test de l'horizon de 7 ans refusé et par l'absence d'appel source (fetch simulé qui échoue au moindre appel)
- [x] 2.3 Commentaire : prompt et `BacktestCommentary`, route `POST /api/products/backtest/commentary`, `{available: false}` sans clé ou sur exception ; vérifier avec `ReplayLLMClient` (commentaire rendu, prompt sans chiffres absents du résultat) et sans clé (200, indisponible)

## 3. Frontend

- [x] 3.1 Types et appels dans `api.ts`, sous-onglet dans `router.ts`, `useBacktest` dans `useProduct.ts` (clé produit + horizon, résultat périmé, commentaire après les chiffres) ; vérifier dans `useProduct.test.ts` : périmé après changement de coupon ou d'horizon, commentaire demandé une fois par lancement
- [x] 3.2 `ValueChart` dans `ProductCharts.tsx` (paliers du produit, ligne du panier, points d'issue colorés) ; vérifier par un test de rendu : un point par fin de roll, couleur selon l'issue
- [x] 3.3 `BacktestPanel.tsx` : horizon, bouton (inactif avec infobulle si le produit est incalculable), indicateurs côte à côte, référence appliquée, « historique disponible depuis », table des rolls, commentaire « Rédigé par l'IA » ou « Commentaire IA indisponible », avertissements ; vérifier dans `BacktestPanel.test.tsx` les scénarios de la spec (ouverture sans calcul, roll en cours, commentaire indisponible, résultat périmé)
- [x] 3.4 Brancher le sous-onglet dans `StructuringPage.tsx` et mettre à jour `DESIGN.md` (écran Backtest) ; vérifier : `npm test` et `npm run build` passent, et une capture headless du sous-onglet sur un Phoenix ASML / Toyota sur 10 ans est conforme à DESIGN.md

## 4. Intégration

- [x] 4.1 Bout en bout sur l'app lancée : composer un Phoenix sur l'Euro Stoxx 50 (ou deux valeurs), lancer le backtest sur 10 ans puis sur « Tout l'historique », vérifier la cohérence avec le Diagnostic (coupon appliqué = coupon au pair affiché) et la présence du commentaire avec une clé configurée

## 5. Durée de vie et crises (demande du 2026-12-23)

- [x] 5.1 Moteur : `average_life_years`, `CRISES`, `_crises` (bornes, rolls touchés, produit et panier jusqu'à la fin des rolls touchés), `crisis_rolls` et `crisis_losses` ; vérifier par un test sur un Covid synthétique (barrière américaine touchée)
- [x] 5.2 Écran : cartes « Durée de vie moyenne » et « Pertes en crise », bandes sur la courbe et légende, table « Crises traversées » ; vérifier dans `BacktestPanel.test.tsx`
- [x] 5.3 `DESIGN.md` et capture headless sur 20 ans

## 6. Backtest dans le rapport PDF (demande du 2026-12-23)

- [x] 6.1 `ReportIn.horizon` (422 hors 5, 10, 20, max), `_backtest(ctx, horizon)` partagé avec l'écran, `ReportParts.backtest` ; vérifier dans `test_api_report.py` (horizon refusé, partie avant l'avertissement)
- [x] 6.2 `backtest_svg` (paliers, panier, crises, fins de roll, échelle log), partie « Backtest historique » du gabarit ; vérifier dans `test_product_report.py` (chiffres, crises, refus motivé)
- [x] 6.3 Bouton Rapport : horizon du sous-onglet Backtest envoyé et nommé dans la note ; `DESIGN.md` ; vérifier dans `ProductDiagnosis.test.tsx`

## Workflow follow-up

- Montrer le sous-onglet au structureur et noter ses retours avant d'archiver.
- Archiver le change (`openspec archive add-rolled-backtest`) une fois validé.
