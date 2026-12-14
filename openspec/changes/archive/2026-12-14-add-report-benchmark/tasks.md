# Tasks

## 1. Calcul de la comparaison

- [x] 1.1 Ajouter dans `backend/app/product_diagnosis.py` le modèle `Benchmark` et la fonction pure `benchmark(terms, sim, flows, market, coupon_pct)` (design, décisions 1 et 2) : multiples par trajectoire du produit, de l'investissement direct et du compte à terme à l'échéance, rendements annualisés aux 5e, 50e et 95e centiles, probabilités de perte, fréquences « fait mieux »
- [x] 1.2 Tests unitaires dans `backend/tests/test_product_diagnosis.py` : compte à terme à 2,5 % en continu → trois centiles à 2,53 % et perte 0 % ; probabilité de perte du produit égale à la part des trajectoires sous le nominal ; trajectoire rappelée : montant reçu placé au taux sans risque jusqu'à l'échéance ; moyenne actualisée de l'investissement direct ≈ 100 % (neutre au risque) ; une valeur seule

## 2. Simulation de référence

- [x] 2.1 Dans `ProductService._simulate`, passer `keep_assets=True` pour tous les paniers, choisir le taux (coupon saisi hors note, sinon taux au pair positif, sinon pas de comparaison) et ranger `entry["benchmark"]` ; exposer le résultat dans `ReportParts`
- [x] 2.2 Vérifier que les chiffres déjà rendus (calcul, Diagnostic, Monte Carlo) ne changent pas : suite backend existante verte sans retouche

## 3. Section du rapport

- [x] 3.1 Ajouter `benchmark_rows(parts)` dans `backend/app/product_report.py` : libellés (« Ce produit », « Investissement direct dans le panier » ou « … dans <valeur> », « Compte à terme à x % »), échelle commune avec repère du zéro, positions des barres, constat avec `out_of_ten`, note neutre au risque avec la valeur au coupon saisi
- [x] 3.2 Ajouter la section « Face à des placements simples » dans `backend/app/templates/product_report.html`, après le profil de remboursement et avant le Monte Carlo, omise quand la comparaison est absente ; styles des barres comme la barre des facteurs du profil
- [x] 3.3 Tests dans `backend/tests/test_product_report.py` : ordre des sections, trois lignes, phrase du constat (« 6 fois sur 10 … 8 fois sur 10 »), note avec la valeur au coupon saisi, libellé d'une valeur seule, section omise sans coupon ni taux au pair positif

## 4. Documentation et vérification

- [x] 4.1 Mettre à jour DESIGN.md (section du PDF du rapport) et la ligne `add-report-benchmark` de PLAN.md
- [x] 4.2 Lancer pytest, vitest et `openspec validate add-report-benchmark --strict`
- [x] 4.3 Générer le rapport d'un Phoenix worst-of réel, le relire (lisibilité des barres, chiffres plausibles) et le faire relire au structureur. Approuvé par l'utilisateur le 2026-12-14
