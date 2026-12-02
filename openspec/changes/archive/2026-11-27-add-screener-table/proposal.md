# Proposal

## Why

Le backend sert les données (change `add-market-data-layer`), mais rien ne les affiche encore. Ce change livre l'écran central de l'outil : l'utilisateur choisit un marché puis un indice, et lit toutes les valeurs dans un tableau dense, conforme à la direction artistique de DESIGN.md. Tous les changes suivants (filtres, synthèse, calendrier) se grefferont sur cet écran.

## What Changes

- Création du frontend React + Vite + TypeScript dans `frontend/`.
- **Barre supérieure** :
  - nom de l'application (provisoire, défini en un seul endroit) ;
  - sélecteur de marché, puis d'indice ;
  - date de la dernière clôture et heure du dernier rafraîchissement ;
  - pendant un chargement, la progression (« 40 / 101 »).
- **Tableau des constituants** : les 17 colonnes de DESIGN.md, en 6 familles.
  - Identité : Société et ticker, Secteur.
  - Marché : Clôture, Cap., Vol. 10/20/30/50 j.
  - Valorisation : PER, EPS, PEG.
  - Dividende : Rendement, Ex-date.
  - Analystes : Consensus (barre colorée, libellé, nombre d'analystes), Objectif, Potentiel.
  - Agenda : Résultats.
- **Règles de DESIGN.md** appliquées au tableau :
  - format fr-FR, avec le vrai signe moins ;
  - unités dans l'en-tête, la devise n'apparaissant dans la cellule que pour les exceptions ;
  - « — » pour une valeur absente ;
  - précision fixe par colonne ;
  - colonne Société figée ;
  - tri par clic, par défaut sur la capitalisation décroissante.
- **Infobulle sur chaque en-tête de colonne**, en deux parties : pourquoi l'indicateur compte, puis nos choix le concernant.
- **Chargement progressif** : le tableau interroge l'API toutes les 2,5 s tant que `refreshing` vaut `true`, et les lignes se remplissent au fur et à mesure. Les lignes encore vides affichent un skeleton (basse priorité).
- **Pied de tableau** : définitions des indicateurs et source des données.
- **Backend** : deux petits ajouts au contrat d'API, nécessaires pour afficher les bonnes unités.
  - `financialCurrency` dans chaque fiche : l'EPS est exprimé dans la devise des comptes, qui peut différer de la devise de cotation (HSBC : USD, pour un cours en pence).
  - `currency` sur chaque indice dans `GET /api/markets` : c'est la devise de référence affichée dans les en-têtes. Elle doit être connue même au démarrage à froid, quand aucune ligne n'a encore de données.

## Capabilities

### New Capabilities

- `index-navigation` : la barre supérieure. Elle couvre le choix du marché puis de l'indice, et l'affichage de la fraîcheur et de la progression du chargement.
- `screener-table` : le tableau des constituants. Il couvre les colonnes, le formatage, les unités, le tri, la barre de consensus, les infobulles, le chargement progressif et le pied de tableau.

### Modified Capabilities

- `stock-snapshot` : ajout de `financialCurrency`, et précision des unités de `eps` et de `marketCap`. Pour une valeur cotée en pence, la capitalisation est exprimée en livres.
- `market-universe` : ajout de la devise de référence (`currency`) à chaque indice de `GET /api/markets`.

## Hors périmètre

- Recherche et filtres avancés (change n° 3). La zone « Filtres » de DESIGN.md n'est pas construite.
- Synthèse agrégée au-dessus du tableau (change n° 4).
- Calendrier corporate (change n° 5).
- Les trois réglages de DESIGN.md : palette daltonisme, teinte des mouvements forts et densité. La densité est fixée en compacte (40 px).
- Le nom définitif de l'application.
- La conservation du marché et de l'indice choisis après rechargement de la page (URL, stockage local). L'écran s'ouvre toujours sur US, puis S&P 100.
- Les pages individuelles par valeur. Les lignes ne sont pas cliquables.
- La conversion de devises.
- Le responsive mobile : l'écran cible 1 440 px, fluide sur desktop.
- Le déploiement : le front tourne en développement via le serveur Vite, avec un proxy vers l'API.

## Impact

- Nouveau code : `frontend/` (Vite, React, TypeScript, Vitest).
- Nouvelles dépendances npm : `react`, `react-dom`, `vite`, `typescript`, `@fontsource-variable/archivo` (police auto-hébergée), et `vitest` avec `@testing-library/react` pour les tests.
- Backend :
  - `app/source_yahoo.py` : lecture de `financialCurrency` ;
  - `app/models.py` : ajout de `financial_currency` aux fiches et de `currency` aux indices ;
  - `app/markets.py` : devise de référence de chaque indice.

  Les fiches déjà en cache n'ont pas `financialCurrency` (valeur `null`) jusqu'au prochain rafraîchissement de leur marché.
- Contrat d'API : deux champs ajoutés, aucun retiré ni renommé. Le changement est rétrocompatible.
