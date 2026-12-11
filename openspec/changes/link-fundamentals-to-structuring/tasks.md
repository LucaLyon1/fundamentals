# Tasks

## 1. Volatilité 1 an

- [ ] 1.1 `universe.py`, `models.py`, `sorting.py` : `vol252` dans la couche légère et clé de tri. Vérifier par des tests : 300 séances donnent une `vol252`, 200 donnent `null`
- [ ] 1.2 Lignes d'un indice : `vol252` reprise de la couche légère. Vérifier par `test_api_stocks.py` : AAPL porte la valeur de l'univers ; univers jamais rafraîchi donne `null`
- [ ] 1.3 Screener : `vol252` dans le catalogue des critères (`screenerCatalog.ts` et backend). Vérifier par un test de filtre « au moins 30 % »

## 2. Tableaux

- [ ] 2.1 `columns.tsx` et `help.ts` : colonne « 1 an » dans la famille Volatilité, infobulle. Vérifier par `columns.test.tsx` (18 colonnes) et le test des infobulles
- [ ] 2.2 Résultats du Screener : PEG et Vol. 1 an par défaut, entre PER et DIV%. Vérifier par `screener.test.tsx`
- [ ] 2.3 Case à cocher par ligne (Dashboard et Screener), limite de dix avec infobulle, sélection conservée au tri, au chargement et aux critères, vidée au changement d'indice (Dashboard). Vérifier par `StocksTable.test.tsx` et un test du Screener
- [ ] 2.4 Barre de sélection : compte, « Structurer », « Effacer la sélection » ; « Structurer » remplace les sous-jacents dans l'ordre de sélection et ouvre `/structuration`. Vérifier par un test d'`App` : NVDA, AAPL, MSFT arrivent dans cet ordre, paramètres gardés, retour navigateur vers le Dashboard

## 3. Carte PEG × volatilité

- [ ] 3.1 `POST /api/screener` avec `view = "points"`. Vérifier par `test_api_screener.py` : 542 points sur une requête vide, champs `ticker`, `name`, `peg`, `vol252`
- [ ] 3.2 Bascule Tableau / Carte conservée avec l'état du Screener ; carte SVG : axes, PEG hors échelle au bord, repères PEG 1 et médiane, valeurs écartées comptées, survol et focus, clic et Entrée qui cochent. Vérifier par des tests de composant et une capture à 1 440 × 900 px

## 4. Page d'une valeur

- [ ] 4.1 Bouton « Ajouter au produit » : ajout en fin de liste, « Dans le produit », inactif à dix, confirmation avec lien. Vérifier par `StockPage.test.tsx`

## 5. Documentation et essai réel

- [ ] 5.1 `DESIGN.md` : colonne 1 an, cases à cocher, barre de sélection, carte, bouton de la page d'une valeur ; `PLAN.md`. Vérifier à la relecture
- [ ] 5.2 Essai réel avec `.\start.ps1`, idéalement avec le structureur : filtrer le Screener, passer à la carte, cocher trois points, structurer, ajouter une valeur depuis sa page. Lui demander si la volatilité 1 an est celle qu'il regarde, et ce qu'il lit sur la carte

## Workflow follow-up

- Archiver `add-product-builder` avant ce change (le delta `product-builder` complète la capacité qu'il crée).
