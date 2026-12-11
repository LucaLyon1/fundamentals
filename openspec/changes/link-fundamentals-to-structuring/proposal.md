# Proposal

## Why

À l'entretien du 11 décembre 2026, le structureur a dit que le PEG et la volatilité sont les facteurs qui comptent le plus pour choisir les sous-jacents d'un produit. La volatilité rémunère le coupon, et le PEG dit si la croissance est payée cher. Aujourd'hui, l'application ressemble à deux outils séparés : l'analyse fondamentale d'un côté, la structuration de l'autre. Ce change les relie.
- On choisit ses sous-jacents là où on lit les fondamentaux, puis on les envoie au produit.
- La volatilité des tableaux devient celle que le pricing utilise. Aujourd'hui, les tableaux montrent des volatilités à 10, 30 et 50 jours, alors que le produit est pricé sur la volatilité à 1 an.

## What Changes

- **Volatilité 1 an partout** : la couche légère calcule `vol252`, la volatilité sur 252 séances, sur l'historique de 2 ans qu'elle récupère déjà. Le Dashboard et le Screener l'affichent (colonne « 1 an » de la famille Volatilité), et le Screener la propose comme critère.
- **Sélection pour structurer** : une case à cocher par ligne dans le tableau du Dashboard et dans les résultats du Screener, dix valeurs au plus. L'action « Structurer » ouvre l'onglet Structuration avec ces valeurs pour sous-jacents. Les paramètres du produit en cours sont gardés.
- **Carte PEG × volatilité** dans le Screener :
  - une vue des résultats en nuage de points, PEG en abscisse, volatilité 1 an en ordonnée, avec les repères PEG = 1 et volatilité médiane ;
  - un clic sur un point le sélectionne pour la structuration ;
  - les résultats du Screener affichent aussi PEG et volatilité 1 an par défaut.
- **Page d'une valeur** : bouton « Ajouter au produit », qui ajoute la valeur aux sous-jacents du produit en cours.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `universe-quotes` : « Champs calculés sur l'historique », avec `vol252`.
- `stock-snapshot` : nouvelle exigence « Volatilité 1 an », reprise de la couche légère.
- `screener-table` :
  - « Colonnes et familles » : colonne « 1 an » ;
  - nouvelle exigence « Infobulle de la volatilité 1 an » ;
  - nouvelle exigence « Sélection des valeurs à structurer ».
- `stock-screener` :
  - « Indicateurs de la couche légère » : `vol252` ;
  - nouvelle exigence « PEG et volatilité dans les résultats du Screener » ;
  - « Disposition de l'onglet Screener » : bascule tableau / carte ;
  - nouvelles exigences : sélection dans les résultats, carte PEG × volatilité, points de la carte dans l'endpoint.
- `stock-page` : nouvelle exigence « Ajout au produit ».
- `product-builder` : nouvelle exigence « Sous-jacents reçus d'un autre onglet » (capacité créée par `add-product-builder`).

## Impact

- **Backend** :
  - `universe.py` et `models.py` : `vol252` ;
  - fiche d'un indice : `vol252` repris de la couche légère ;
  - `sorting.py` et le catalogue du Screener : nouvelle clé ;
  - `POST /api/screener` : mode « points » ;
  - tests.
- **Frontend** :
  - `columns.tsx` (colonne et sélection) ;
  - `StocksTable.tsx`, `ScreenerTable.tsx`, `ScreenerPage.tsx` (bascule, carte, barre de sélection) ;
  - `StockPage.tsx` (bouton) ;
  - `screenerCatalog.ts`, `help.ts`, `useProduct` (réception des sous-jacents), `app.css` ;
  - tests.
- **Données** : aucun appel Yahoo supplémentaire, `vol252` vient de l'historique déjà récupéré.
- **Documentation** : `DESIGN.md` (colonne, sélection, carte), `PLAN.md`.

## Hors périmètre

- La volatilité implicite (voir le design de `add-product-builder` : Yahoo ne la donne pas pour l'Europe ni le Japon, et elle est peu fiable aux États-Unis).
- Une carte PEG × volatilité sur le Dashboard ou dans le sous-onglet Produit.
- Un score combinant PEG et volatilité, ou des zones nommées sur la carte.
- Retirer les colonnes de volatilité 10, 30 et 50 jours.
- La sélection dans le tableau des secteurs ou dans le calendrier.
