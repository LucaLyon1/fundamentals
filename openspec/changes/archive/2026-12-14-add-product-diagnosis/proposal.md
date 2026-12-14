# Proposal

## Why

Une fois le produit composé (`add-product-builder`), le structureur le diagnostique avant de le proposer. À l'entretien du 11 décembre 2026, il a donné l'ordre de sa lecture :
- d'abord le panier : volatilité moyenne, corrélation moyenne, dividende moyen, potentiel moyen d'après les analystes, nombre de secteurs ;
- juste en dessous, pour un worst-of, les risques du worst-of : le risque moyen des valeurs face au risque du panier ;
- la durée de vie espérée du produit, paramètre important du diagnostic.

Il veut aussi pouvoir lancer lui-même une simulation de Monte Carlo et en voir les résultats.

## What Changes

- Nouveau sous-onglet **« Diagnostic »** (`/structuration/diagnostic`), dans l'ordre de lecture du structureur :
  - **Panier** : volatilité 1 an moyenne, corrélation moyenne, dividende moyen, potentiel moyen, nombre de secteurs et leur liste, puis une ligne par sous-jacent ;
  - **Risque worst-of** (panier worst-of seulement) :
    - pour chaque valeur, la probabilité de finir sous la barrière de protection à l'échéance et celle d'être la moins performante ;
    - le risque moyen des valeurs face à celui du panier worst-of ;
  - **Produit** :
    - la durée de vie espérée en tête ;
    - les probabilités de rappel anticipé, d'aller à l'échéance, de perte en capital, la perte moyenne en cas de perte, le franchissement de la barrière, la part des coupons versés et les quantiles du total remboursé ;
    - l'échéancier avec les probabilités de rappel et de coupon à chaque date.
- Nouveau sous-onglet **« Monte Carlo »** (`/structuration/monte-carlo`) :
  - lancé à la demande sur 5 000, 20 000 ou 50 000 trajectoires ;
  - il montre la convergence du coupon au pair, la distribution du total remboursé, la distribution de la durée de vie et un échantillon de trajectoires du panier face aux barrières.
- Les chiffres du Diagnostic sont ceux de la simulation de référence du sous-onglet Produit : 5 000 trajectoires, graine 42. Une simulation de 5 000 trajectoires dans le sous-onglet Monte Carlo les retrouve exactement.
- Deux nouveaux endpoints : `POST /api/products/diagnosis` et `POST /api/products/monte-carlo`.

## Capabilities

### New Capabilities

- `product-diagnosis` : le sous-onglet Diagnostic, ses agrégats de panier, ses risques worst-of, ses indicateurs de produit et son endpoint.
- `product-monte-carlo` : le sous-onglet Monte Carlo, la simulation à la demande, ses graphiques et son endpoint.

### Modified Capabilities

Aucune. Le moteur de `product-structurer` garde ses règles ; la simulation expose en plus la performance de chaque valeur, ce qui ne change aucun comportement spécifié.

## Impact

- **Backend** :
  - `structurer.py` : performances de chaque valeur conservées par la simulation, simulation par blocs de 5 000 trajectoires ;
  - service du produit : agrégats de panier repris de `basket.py`, risques worst-of, endpoints ;
  - `models.py` et tests.
- **Frontend** : sous-onglets Diagnostic et Monte Carlo, graphiques (histogramme, barres, faisceau de trajectoires, convergence), `api.ts`, `app.css`, tests.
- **Documentation** : `DESIGN.md`, `PLAN.md`.

## Hors périmètre

- Le backtest, la grille de sensibilité, le solveur inverse et les sensibilités (`product-analytics`), qui existent dans le moteur mais n'ont pas été demandés.
- Les scénarios de stress (volatilité × 1,5, corrélations − 0,2…) et toute modification des hypothèses de marché dans le Monte Carlo.
- Une simulation de plus de 50 000 trajectoires, une graine choisie par l'utilisateur, l'annulation d'une simulation en cours.
- Un PEG moyen du panier : le PEG de chaque valeur reste dans sa ligne.
- Le rapport PDF (`add-product-report`).
