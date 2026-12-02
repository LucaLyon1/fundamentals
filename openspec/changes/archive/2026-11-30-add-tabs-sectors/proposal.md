# Proposal

## Why

L'écran de l'indice ne montre qu'une vue, le tableau des valeurs. Pour comprendre la structure d'un indice (quels secteurs pèsent, lesquels sont chers ou plébiscités par les analystes), l'utilisateur doit aujourd'hui filtrer secteur par secteur et comparer de tête. Ce change introduit une navigation par onglets sous la synthèse. Il y ajoute un onglet Secteurs, qui agrège l'indice par secteur. L'onglet Calendrier corporate viendra avec le change `add-corporate-calendar`.

## What Changes

- **Navigation par onglets**, placée sous la synthèse et au-dessus de la barre de recherche et de filtres :
  - « Dashboard » : le tableau actuel ;
  - « Secteurs » : le nouvel onglet.

  Chaque onglet a son URL (`/` et `/secteurs`) : on peut le recharger et le partager, et le bouton retour du navigateur fonctionne.
- **Synthèse, onglets puis filtres** : la synthèse reste au-dessus des onglets et porte toujours sur tout l'indice. La barre de filtres est commune aux onglets, et ses filtres s'appliquent à l'onglet affiché.
- **Onglet Secteurs**, un tableau d'une ligne par secteur de l'indice :
  - nombre de valeurs ;
  - poids dans la capitalisation de l'indice ;
  - variation du jour moyenne ;
  - PER (moyenne harmonique), DIV%, consensus, Vol. 30 j et potentiel moyens, calculés comme la synthèse.

  Le tableau est triable, par défaut par poids décroissant, et respecte l'échelle de connotation et les infobulles de méthode. Un clic sur un secteur ouvre le Dashboard filtré sur ce secteur.
- **Nouvel endpoint** `GET /api/markets/{market}/indices/{index}/sectors`. Il accepte les mêmes filtres que la liste des valeurs, et les agrégats portent sur les valeurs retenues.
- **Retour depuis la page d'une valeur** : le lien de retour ramène à l'onglet quitté, et plus seulement au tableau.

## Capabilities

### New Capabilities
- `index-tabs` : navigation par onglets de l'écran d'un indice, URL de chaque onglet, et ordre des zones (synthèse, onglets, filtres, contenu).
- `sector-overview` : agrégats par secteur, côté API et dans l'onglet Secteurs.

### Modified Capabilities
- `index-filters` (créée par `add-search-filters`) : la barre de filtres se place sous les onglets et s'applique à l'onglet affiché.
- `stock-page` : le lien de retour ramène à l'onglet quitté.

## Impact

- **Backend** :
  - `main.py` : nouvel endpoint ;
  - `summary.py` : la synthèse est réutilisée par secteur ;
  - `models.py` ;
  - nouveaux tests.
- **Frontend** :
  - `router.ts` : route `/secteurs` ;
  - nouveaux composants `TabNav` et `SectorsTable` ;
  - nouveau hook `useIndexSectors` ;
  - `App.tsx` : dernier onglet consulté et ordre des zones ;
  - `StockPage` : cible du lien de retour ;
  - `app.css`.
- **Documentation** : DESIGN.md (écran de référence, onglets, tableau des secteurs) et PLAN.md (API, feuille de route).
- **Dépendance** : `add-search-filters` doit être implémenté et archivé avant ce change.

## Hors périmètre

- L'onglet Calendrier corporate : change `add-corporate-calendar`.
- L'onglet Screener, un vrai screener d'actions aux filtres avancés : change à proposer. Ici, l'onglet de base s'appelle « Dashboard » et garde le tableau de l'indice avec ses filtres simples.
- Les graphiques de répartition sectorielle (barres, camembert ou treemap).
- La comparaison d'un secteur entre plusieurs indices, et les sous-secteurs (industries Yahoo).
- La conversion de devise des capitalisations : le poids ignore les rares valeurs cotées dans une autre devise que celle de l'indice (voir design.md).
- La conservation de l'onglet d'une session à l'autre, au-delà de l'URL.
