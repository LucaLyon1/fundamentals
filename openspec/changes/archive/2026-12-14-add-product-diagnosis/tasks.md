# Tasks

## 1. Moteur

- [x] 1.1 `structurer.py` : `asset_levels` dans `Paths`, sans changer le tirage. Vérifier : tous les tests existants du moteur et du backtest passent sans changer leurs valeurs attendues ; un test vérifie que le minimum des `asset_levels` redonne `levels` en worst-of
- [x] 1.2 Simulation par blocs (graines 42 + i) et agrégats cumulés : coupon au pair, compteurs, totaux, histogramme, échantillon. Vérifier par des tests : 5 000 trajectoires identiques à la simulation de référence ; deux appels identiques donnent le même résultat ; convergence à 4 points pour 20 000

## 2. Diagnostic côté backend

- [x] 2.1 Agrégats du panier (moyennes équipondérées, dividende absent à 0, potentiel sur les valeurs connues avec leur nombre, secteurs distincts, corrélation moyenne et sa fenêtre) en réutilisant `basket.py`. Vérifier par des tests : un sous-jacent donne une corrélation `null` ; potentiel « sur 3 valeurs »
- [x] 2.2 Risques worst-of (design, décision 3). Vérifier par des tests : probabilités d'être la moins performante qui totalisent 100 % ; valeur la plus volatile la plus souvent la moins performante ; risque moyen inférieur au risque du minimum avec une corrélation de 0,5
- [x] 2.3 `POST /api/products/diagnosis` avec cache mémoire partagé avec le calcul du produit. Vérifier par `test_api_products.py` : réponses identiques, `riskWorstOf` nul en équipondéré, coupon de référence égal à celui de `/price`

## 3. Monte Carlo côté backend

- [x] 3.1 `POST /api/products/monte-carlo` : nombres acceptés, indicateurs, convergence, histogramme par 5 points, distribution de la durée de vie, 100 trajectoires arrêtées à leur fin de vie. Vérifier par des tests : 30 000 donne 422 ; barres de durée de vie qui totalisent 100 % ; trajectoire rappelée tronquée
- [x] 3.2 Mesurer le temps de 50 000 trajectoires sur le pire cas (10 valeurs, 96 mois, mensuel, barrière américaine). Vérifier : temps noté dans le design ; si plus de 15 s, retirer 50 000 des choix (spec et code)

## 4. Sous-onglet Diagnostic

- [x] 4.1 Sous-onglet et route `/structuration/diagnostic`, renvoi vers Produit sans produit calculable. Vérifier par `router.test.tsx` et un test de composant
- [x] 4.2 Sections Panier, Risque worst-of (worst-of seulement) et Produit, durée de vie en chiffre clé (ans et mois), échéancier des probabilités, mention de simulation indicative, conformes à `DESIGN.md`. Vérifier par des tests de composant (équipondéré sans section worst-of, « 1,4 an » et « 17 mois ») et une capture à 1 440 × 900 px

## 5. Sous-onglet Monte Carlo

- [x] 5.1 Choix du nombre de trajectoires, bouton, état de calcul, résultat périmé et relance. Vérifier par des tests de composant avec un client API simulé
- [x] 5.2 Graphiques SVG : convergence, histogramme avec repères, distribution de la durée de vie, faisceau de trajectoires avec barrières. Vérifier par des tests de rendu (nombre de barres, repères) et une capture

## 6. Documentation et essai réel

- [x] 6.1 `DESIGN.md` : sous-onglets Diagnostic et Monte Carlo ; `PLAN.md` ; README backend : endpoints. Vérifier à la relecture
- [x] 6.2 Essai réel avec `.\start.ps1`, idéalement avec le structureur : Phoenix worst-of sur trois valeurs, Diagnostic puis Monte Carlo à 20 000 et 50 000. Vérifier les temps de calcul et noter si la lecture du « risque moyen » correspond à ce qu'il attend

## 7. Profil du produit

- [x] 7.1 Facteurs notés et profil (« Prudent », « Équilibré », « Agressif ») calculés par le backend et servis par `POST /api/products/diagnosis`. Vérifier par des tests : bornes à 25 %, 0,3 et 25 % modérées ; pas de facteur de corrélation hors worst-of ; perte au-dessus de 25 % toujours Agressif ; exemples du spec
- [x] 7.2 Profil en tête du Diagnostic, facteurs nommés avec valeur et note, valeurs colorées (profil, section Panier, volatilité de chaque sous-jacent, perte en capital), `DESIGN.md` (exception à la règle « les volatilités ne sont pas colorées »). Vérifier par des tests de composant et une capture

## 8. Lisibilité du Diagnostic

- [x] 8.1 Un seul tableau par section : comparaisons du worst-of en pied de son tableau, sous « Sous la protection » ; indicateurs du Produit en grille (durée de vie en tête), échéancier dessous. Vérifier par les tests de composant et une capture à 1 440 px
- [x] 8.2 Verdict du profil seul chiffre clé (48 px, score dessous), constat de chaque section tiré des données, chiffres proportionnels sur les grands chiffres ; `DESIGN.md`. Vérifier par des tests de composant (constats, score)

## 9. Cartes et barres

- [x] 9.1 Profil, Panier et Produit en cartes de même largeur (4 par rangée) : verdict avec barre de score, facteurs avec barre à zones aux seuils ; barres du produit seulement pour rappel et échéance partagés, perte en capital et part des coupons versés. Tableaux des sous-jacents et du risque worst-of en chiffres colorés. Vérifier par les tests de composant et une capture à 1 440 px
- [x] 9.2 Échéancier en graphique à barres avec infobulle, tableau repliable. Vérifier par des tests de composant (barres, survol) et une capture

## Workflow follow-up

- Archiver `add-product-builder` avant ce change.
