# Proposal

## Why

La tuile Consensus de la synthèse montre le score moyen de l'indice, par exemple « BUY 1,9 ». Cette moyenne écrase la dispersion : elle ne dit pas combien de valeurs les analystes recommandent vraiment. L'utilisateur demande de la remplacer par un compteur des valeurs qui sont au moins à l'achat.

## What Changes

- **API** : `summary` gagne `buyCount`, le nombre de valeurs dont le consensus est Buy ou Strong Buy (`value`), parmi celles qui ont un consensus (`count`). Il est calculé, comme les moyennes, sur toutes les valeurs de l'indice.
- **Bandeau de synthèse** : la tuile Consensus devient la tuile « Au moins Buy ». Elle montre le décompte en chiffre clé, sans couleur, et « sur N valeurs » en micro. Elle garde sa place, entre DIV% et Vol. 30 j.
- `recommendationScore` et `recommendationLabel` restent dans `summary` : la colonne Consensus de l'onglet Secteurs s'en sert.

## Capabilities

### Modified Capabilities
- `index-summary` : nouveau champ `buyCount`, tuile « Au moins Buy » à la place de la tuile Consensus.

## Impact

- Backend : `models.py` (`CountOut`, champ `buy_count`), `summary.py`.
- Frontend : type `IndexSummary`, `SummaryBand`, fixture `ftse100.json` ; le style de la pastille propre à la synthèse disparaît.
- DESIGN.md : écran de référence, bloc Synthèse.

## Hors périmètre

- La colonne Consensus de l'onglet Secteurs, qui garde le score moyen du secteur.
