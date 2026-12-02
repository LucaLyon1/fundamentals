# Proposal

## Why

Le Dashboard filtre un indice à la fois, sur trois critères simples. Pour trouver, sur toute la cote suivie, « les valeurs européennes et japonaises à PER inférieur à 15, ROE supérieur à 15 % et dette mesurée », il faut un vrai screener. Il doit pouvoir poser des critères sur tous les indicateurs, sur tous les marchés à la fois, et comparer les tailles dans une même devise.

Les changes `add-universe-refresh` (couche légère de tout l'univers, capitalisations en euros) et `add-deep-data-trickle` (données approfondies pour tout l'univers) fournissent les données. Ce change construit l'onglet.

## What Changes

- **Onglet « Screener »**, deuxième onglet, à l'URL `/screener`. L'ordre devient : Dashboard, Screener, Secteurs, Calendrier corporate.
- **Univers** : les 542 valeurs des trois marchés, dédoublonnées. Le Screener ne dépend pas de l'indice choisi. Sur cet onglet, la barre supérieure n'affiche pas les sélecteurs de marché et d'indice, mais la fraîcheur de l'univers. La synthèse et la barre de filtres simples de l'indice n'y figurent pas.
- **Constructeur de critères** : une liste de critères, qu'on ajoute, modifie ou retire.
  - Critère numérique : un indicateur, et une borne minimale, maximale, ou les deux. C'est le cas des plages min / max.
  - Critère de liste : marché, indice, secteur ou consensus, avec un ou plusieurs choix.
  - Une bascule combine les critères : « Toutes les conditions » (ET) ou « Au moins une » (OU).
- **Indicateurs** :
  - couche légère : Cap. en euros, Var. j, PER, PER prévisionnel, cours / valeur comptable, DIV%, score de consensus, Vol. 10, 30 et 50 j, Perf. 1 et 3 mois, écarts au plus haut et au plus bas sur 52 semaines, écart à la moyenne mobile 200 jours ;
  - couche approfondie : PEG, Potentiel, nombre d'analystes, croissance du chiffre d'affaires et des bénéfices, marges brute, opérationnelle et nette, ROE, dette / fonds propres, bêta.
- **Données manquantes** : une valeur dont un indicateur nécessaire est inconnu est écartée. L'écran indique combien de valeurs l'ont été pour cette raison, et quelle part de l'univers a des données approfondies à jour.
- **Euros, toujours indiqués** : la capitalisation est en euros, au format compact de `compact-market-cap`, et chaque cellule porte le symbole € (« 1,21 T€ », « 84,3 Md€ »). Une note précise les taux de conversion et leur date (« 1 € = 1,10 $ · 0,85 £ · 160 ¥, au 30/11/2026 »).
- **Résultats** :
  - un tableau des valeurs retenues : Société, Marché, Secteur, Cap., une colonne par indicateur utilisé dans les critères, puis PER, DIV%, Consensus et Potentiel ;
  - triable, 20 lignes puis 20 de plus ;
  - lien vers la page de la valeur, dont le lien de retour ramène au Screener.
- **Filtrage côté serveur** : `POST /api/screener` reçoit les critères, la combinaison, le tri et la pagination, et renvoie les valeurs retenues et les décomptes.
- **État conservé** : les critères, le tri et les lignes chargées survivent au changement d'onglet et au passage par la page d'une valeur.

## Capabilities

### New Capabilities
- `stock-screener` : catalogue des indicateurs, critères et leur combinaison, endpoint de filtrage, constructeur de critères, tableau des résultats, données manquantes et affichage des euros.

### Modified Capabilities
- `index-tabs` (exigences mises à jour par `add-corporate-calendar`) :
  - l'onglet Screener s'ajoute en deuxième position, à l'URL `/screener` ;
  - l'ordre des zones et la synthèse commune ne valent que pour les onglets d'un indice.
- `index-navigation` : sur l'onglet Screener, la barre supérieure masque les sélecteurs et affiche la fraîcheur de l'univers.
- `stock-page` : le lien de retour s'intitule « ← Screener » quand on vient du Screener.

## Impact

- **Backend** :
  - nouveau module pur `screener.py` : catalogue, validation et application des critères, fusion des deux couches ;
  - `models.py` ;
  - `main.py` : `POST /api/screener` ;
  - `cache.py` : lecture groupée des fiches et des données approfondies de l'univers ;
  - tests.
- **Frontend** :
  - `router.ts` : route `/screener` ;
  - `TabNav` ;
  - `TopBar` : variante pour le Screener ;
  - nouveaux composants `ScreenerPage`, `CriteriaBuilder`, `CriterionRow` et `ScreenerTable` ;
  - nouveau hook `useScreener` ;
  - catalogue des indicateurs et aides dans `help.ts` ;
  - `App.tsx` : état du Screener, lien de retour ;
  - `app.css`.
- **Documentation** : DESIGN.md (onglet Screener, constructeur, note des euros) et PLAN.md (API, feuille de route).
- **Dépendances** : à archiver d'abord `add-corporate-calendar`, `add-universe-refresh` et `add-deep-data-trickle`.

## Hors périmètre

- Les screens prédéfinis et la sauvegarde des screens : change `add-screener-presets`.
- Les groupes imbriqués de conditions, comme « (A et B) ou C ». On combine tous les critères en ET ou tous en OU.
- La conversion en euros d'autres montants que la capitalisation, et les indicateurs exprimés en devise (cours, EPS, FCF).
- L'export des résultats (CSV, Excel), le partage par URL et les alertes.
- L'élargissement de l'univers au-delà des listes d'indices (screener Yahoo).
- Le Dashboard et ses filtres simples, inchangés.
