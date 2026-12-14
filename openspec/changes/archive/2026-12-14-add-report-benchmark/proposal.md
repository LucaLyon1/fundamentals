# Proposal

## Why

Le client final d'un produit structuré se demande ce qu'il aurait obtenu avec un placement simple. Le rapport PDF montre aujourd'hui le produit seul : rien ne le met en regard de l'investissement direct dans ses sous-jacents ou d'un compte à terme. Le structureur l'a demandé (2026-12-14) pour ses rendez-vous clients.

## What Changes

- Le rapport PDF gagne une section **« Face à des placements simples »**, après le profil de remboursement. Elle compare, sur **les mêmes trajectoires** que la simulation de référence (5 000, graine 42) :
  - le **produit**, au coupon saisi, sinon au coupon au pair ;
  - l'**investissement direct dans les sous-jacents** : panier équipondéré acheté au départ, sans rééquilibrage, dividendes réinvestis (la valeur seule pour un produit sur une valeur) ;
  - un **compte à terme** au taux sans risque du produit.
- Chaque placement court **jusqu'à l'échéance du produit** : après un rappel anticipé, le montant reçu du produit est placé au taux sans risque jusqu'à l'échéance. (Un premier choix, détenir chaque placement le temps de vie du produit, annualisait les gains de rappels de quelques mois : 95e centile de l'investissement direct de +106 % à +325 % par an sur des paniers réels ; écarté le 2026-12-14.)
- Pour chacun : rendement annualisé au 5e centile, médian et au 95e centile, sur une barre de dispersion à l'échelle commune, et probabilité de perte en capital. Puis deux constats en fréquences sur 10 : le produit fait mieux que l'investissement direct, et que le compte à terme.
- Une note explique la simulation neutre au risque : en valeur actualisée moyenne, les trois placements se valent (100 % du nominal pour un produit au coupon au pair) ; la comparaison porte sur la dispersion des issues, pas sur un rendement espéré.

Hors périmètre :
- un ETF sur un indice (Euro Stoxx 50, S&P 500…), qui demanderait de simuler l'indice avec les sous-jacents ;
- un fonds en euros à un taux saisi ;
- une dérive « monde réel » (rendement historique ou potentiel des analystes) : les trajectoires restent celles de la valorisation ;
- l'affichage à l'écran (sous-onglets Diagnostic ou Monte Carlo) : le PDF seulement ;
- les frais, la fiscalité, le réinvestissement des coupons versés en cours de vie ;
- la comparaison sur les trajectoires du Monte Carlo à la demande : la simulation de référence seulement.

## Capabilities

### New Capabilities
- `report-benchmark`: comparaison du produit, dans le rapport PDF, avec des placements simples (investissement direct dans les sous-jacents, compte à terme) sur les mêmes trajectoires simulées.

### Modified Capabilities

## Impact

- Backend : un calcul pur de la comparaison (`product_diagnosis.py`, à côté de `worst_of_risk`), la simulation de référence de `ProductService._simulate` qui garde les niveaux de chaque sous-jacent pour tous les paniers (aujourd'hui pour les worst-of seulement), `product_report.py` (mise en forme) et le gabarit `product_report.html`, tests.
- Dépend du change `add-product-report` (en cours, 14/18) : la section s'insère dans son ordre des sections, sans en modifier les exigences.
- Docs : `DESIGN.md` (PDF du rapport), `PLAN.md`.
- Aucun endpoint nouveau, aucun changement du frontend.
