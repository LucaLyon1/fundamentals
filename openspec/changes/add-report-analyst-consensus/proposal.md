# Proposal

## Why

En relisant le rapport PDF avec le structureur (2026-12-18), il a demandé que l'analyse de chaque sous-jacent donne le consensus des analystes et le potentiel. Ces deux chiffres existent déjà dans la fiche de chaque actif, mais en deux petites cases parmi cinq : une note de 1 à 5 sans nombre d'analystes, et un pourcentage sans l'objectif de cours dont il découle. Le client final ne peut ni les lire comme l'avis des analystes, ni juger s'il est solide.

## What Changes

- Chaque fiche d'action du rapport gagne un bloc **« Consensus des analystes »**, sous les indicateurs :
  - l'avis en mots dans son ton (Achat fort, Achat, Conserver, Vente, Vente forte), la note moyenne sur 5 et le nombre d'analystes : « Achat · 1,8 / 5 · 32 analystes » ;
  - la répartition des votes en barre proportionnelle Achat / Conserver / Vente, avec le nombre de votes écrit sur chaque part ;
  - l'objectif de cours moyen, dans la devise de la valeur, et le potentiel (objectif / dernier cours − 1), signé et dans son ton.
- Les cases « Analystes » et « Potentiel » des cinq indicateurs en ligne sont retirées : le bloc les remplace. Il reste trois indicateurs : Vol. 30 j, Vol. 1 an et PEG.
- Une valeur sans couverture affiche « Pas de couverture d'analystes » à la place du bloc ; une donnée manquante s'affiche « — ».
- La note sous les fiches donne la source et la date du consensus (Yahoo Finance, à la date des données du rapport).
- **Ajout du 2026-12-23** : la partie « Détails par actif & corrélation » vient juste après la page de garde, avant les paramètres et le diagnostic (« la présentation des sous-jacents doit venir presque en premier »).

## Hors périmètre

- La fourchette des objectifs (plus bas, plus haut) et l'historique du consensus sur trois mois : ils sont dans la page d'une valeur, et le rapport reste court.
- Le consensus d'un indice : un indice n'en a pas (change `add-index-underlyings`), sa fiche n'a pas de bloc.
- Une moyenne du consensus sur le panier : la page de tête donne déjà le potentiel moyen.
- L'écran (Diagnostic, Produit) : le PDF seulement.
- Les libellés anglais de l'application (STRONG BUY…) : le PDF est remis au client final et garde l'avis en français.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `product-report` :
  - « Détails par actif » : le bloc de consensus remplace la note des analystes et le potentiel ;
  - nouvelle exigence « Consensus des analystes du rapport » ;
  - « Sections du rapport » : les fiches viennent juste après la page de garde. Le delta part de la version de `add-rolled-backtest` (partie Backtest historique).

## Impact

- Backend :
  - `product_report.py` : `asset_details` lit le libellé, le nombre d'analystes, la répartition et l'objectif déjà présents dans la fiche (`StockSnapshot`) ;
  - gabarit `product_report.html` et ses styles ;
  - tests `test_product_report.py`.
- **Dépend de `add-index-underlyings`** (en cours), qui modifie la même exigence « Détails par actif » pour les indices. Le delta ci-dessous part de sa version. Si ce change est archivé après celui-ci, il faudra reporter le bloc de consensus dans son delta.
- Docs : `DESIGN.md` (« PDF du rapport »).
- Aucun nouvel appel à Yahoo, aucun changement d'endpoint ni du frontend.
