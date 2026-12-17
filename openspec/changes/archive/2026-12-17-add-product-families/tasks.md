# Tasks

## 1. Filet de non-régression

- [x] 1.1 `test_structurer.py` : figer le coupon au pair, la participation et les probabilités d'un Phoenix, d'une Athena, d'une BRC (européenne et américaine) et d'une note protégée sur un marché figé, avant tout changement du moteur. Vérifier que le test passe sur le code actuel

## 2. Moteur

- [x] 2.1 `structurer.py` : archétypes `shark_fin`, `discount_certificate` et `bonus_certificate` ; champs `cap_pct`, `bonus_level_pct`, `knock_out_barrier_pct` et `rebate_pct` ; défauts, bornes et libellés (design, décision 1). Vérifier par un test de `resolve_terms` : défauts du shark fin, champs sans objet à nul
- [x] 2.2 `simulate_paths` : sous-pas hebdomadaires d'une barrière continue sans fréquence, maximum courant d'une barrière désactivante continue (design, décision 5). Vérifier par des tests : un bonus de 24 mois touché au mois 8 est marqué touché, et le test 1.1 reste vert
- [x] 2.3 `cashflows` : paiements du shark fin, du discount et du bonus (design, décision 4). Vérifier par des tests sur des trajectoires construites à la main, qui reprennent les scénarios de `product-mechanisms`
- [x] 2.4 Mesure `price`, `measure_value`, `fair_price_pct`, pertes des certificats pour 100 investis (design, décisions 3 et 6). Vérifier par des tests :
  - un discount mono-sous-jacent au prix juste proche de Black-Scholes, S·e^(−qT) moins un call au cap, à 3 erreurs-types près ;
  - un shark fin à désactivation 200 % proche de la note protégée de même plancher ;
  - un discount remboursé à 87,4 % pour un prix de 92 % compte en perte
- [x] 2.5 `payoff_point` : trois branches, seconde courbe du bonus et du shark fin en continu (design, décision 7). Vérifier par des tests aux points des scénarios (bonus à −10 % : 115 % ; shark fin à +40 % : 105 %)

## 3. API du produit

- [x] 3.1 `product_service.py` : `BUILDER_ARCHETYPES` aux sept mécanismes ; `field_errors` sans contrainte de période pour les mécanismes sans fréquence, avec cap sous le bonus et nouvelles bornes ; `schedule` avec les barrières du mécanisme à l'échéance ; configuration aux sept mécanismes. Vérifier par `test_api_products.py` : 422 « barrière désactivante : de 101 à 200 % », 20 mois acceptés pour un discount, mécanisme inconnu refusé
- [x] 3.2 `ProductPriceOut` et diagnostic : `fairPricePct` et `fairParticipationPct` rendus ; indicateurs sans objet à `null` ; probabilité de désactivation du shark fin. Vérifier par `test_api_products.py` et `test_product_diagnosis.py` sur un shark fin et un bonus
- [x] 3.3 Sensibilité : `SENSITIVITY_PARAMS`, `STEPS` et la mesure du mécanisme dans les cases ; combinaison impossible cap sous le bonus ; refus de `main.py` généralisé (design, décision 8). Vérifier par `test_product_analytics.py` : la case du produit redonne le prix juste, et la protection d'un discount donne une 422
- [x] 3.4 Monte Carlo : convergence et résultats dans la mesure du mécanisme. Vérifier par un test : 5 000 trajectoires d'un bonus redonnent le prix juste du Diagnostic

## 4. Rapport

- [x] 4.1 `product_report.py` et gabarit : mot du fichier, ligne des termes, grille des paramètres et mesure de référence, cartes des résultats, repères du payoff, omissions sans rappel ni observation intermédiaire, paragraphe de perte en capital par mécanisme (design, décision 10). Vérifier par `test_product_report.py` : `SharkFin_TTE.PA_2026-12-17.pdf`, garde d'un shark fin, rapport d'une note sans lecture du rappel ni trajectoires, et un PDF généré pour chacun des sept mécanismes
- [x] 4.2 Benchmark : produit pris à sa mesure, certificat acheté au prix juste. Vérifier par un test : un discount au prix de 92 % remboursé à 100 % détient 108,70 pour 100

## 5. Formulaire

- [x] 5.1 `api.ts` et `product.ts` : `BuilderArchetype` aux sept mécanismes, nouveaux champs du brouillon, table `FAMILIES`, `switchArchetype` qui met à nul les champs sans objet, brouillon ancien complété. Vérifier par des tests de `product.ts` : passer d'un Phoenix à un shark fin garde la maturité, et un brouillon Phoenix conservé sans les nouveaux champs reste valide
- [x] 5.2 `StructuringPage.tsx` : bascules famille puis produit, champs selon `FIELDS[archetype]`, libellés du coupon, résultat selon la mesure (prix juste, décote ou prime, rendement maximal), échéancier d'une ligne. Vérifier par `StructuringPage.test.tsx` : famille Protection donne Capital protégé, formulaire du discount, « Participation au pair 74,00 % », décote et rendement maximal du discount
- [x] 5.3 Icônes de sensibilité selon le mécanisme et modale dans la mesure. Vérifier par un test : le discount n'a d'icônes que sur le cap et la maturité, et ses lignes de maturité ont le cap en colonnes

## 6. Sous-onglets

- [x] 6.1 `ProductDiagnosis.tsx` : indicateurs omis sans objet, désactivation du shark fin, échéancier d'une ligne sans graphique. Vérifier par `ProductDiagnosis.test.tsx` sur un shark fin et un discount
- [x] 6.2 `MonteCarloPanel.tsx` : mesure du mécanisme dans les résultats et la convergence, sans rappel pour un capital protégé. Vérifier par un test de composant
- [x] 6.3 `ProductComparison.tsx` : ligne « Au pair » dans la mesure de chaque colonne, « — » sans objet. Vérifier par `ProductComparison.test.tsx` : un Phoenix face à un shark fin
- [x] 6.4 `ProductSuggestions.tsx` : « Coupon / Participation / Prix si ajoutée » et écart en points. Vérifier par `ProductSuggestions.test.tsx` sur un discount

## 7. Documentation et essai réel

- [x] 7.1 `DESIGN.md` (bascules famille et produit, résultat d'un certificat) et `PLAN.md` (mécanismes du formulaire). Vérifier à la relecture
- [x] 7.2 Suites complètes : `pytest` dans `backend/` et `npm test` dans `frontend/`, toutes vertes ; captures du formulaire de chaque famille à 1 440 × 900 px
- [ ] 7.3 Essai réel avec `.\start.ps1` : un produit de chaque famille sur trois valeurs, Diagnostic, Monte Carlo et rapport PDF. Montrer au structureur les valeurs par défaut des nouveaux mécanismes et noter ce qu'il change

## Workflow follow-up

- Archiver le change après l'essai avec le structureur (`openspec archive add-product-families`).
