# Tasks

## 1. Taux par devise

- [x] 1.1 `macro.py` : catalogue `RATE_SERIES` des onze taux (devise, pays, série FRED, « 3 mois » ou « jour le jour »), au format des indicateurs économiques, hors de l'onglet Macro. Vérifier par un test que l'API de l'onglet Macro ne les liste pas
- [x] 1.2 `refresh.py` : les taux sont récupérés avec les séries FRED, une requête à la fois, et comptés dans le bilan du rafraîchissement. Vérifier par un test de rafraîchissement avec un FRED factice : un taux récupéré est en cache, un échec garde la version précédente
- [x] 1.3 `basket_data.risk_free_rate` : taux de la devise (pence ramené à la livre), libellé avec le pays et le mois, repli à 3 % avec sa note sinon. Vérifier par des tests les scénarios « Produit en wons », « Cours en pence », « Devise sans taux suivi » et « Taux pas encore récupéré », et que la matrice de sensibilité lit le même taux

## 2. Vérification

- [ ] 2.1 `pytest` complet et `openspec validate add-currency-risk-free-rates --strict` ; sur FRED réel, un rafraîchissement macro puis un produit sur ^KS11 et un sur ^N225 rendent leur taux (dès que le CSV de FRED répond de nouveau)
- [x] 2.2 `PLAN.md` : ligne du change
