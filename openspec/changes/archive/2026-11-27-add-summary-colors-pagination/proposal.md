# Proposal

## Why

Le tableau livré par `add-screener-table` reste difficile à lire. Les chiffres sont presque tous en blanc, et rien ne signale un bon ou un mauvais ratio. Il n'y a pas de variation du jour. Rien ne résume l'indice au-dessus du tableau. Enfin, les 100 à 225 lignes arrivent toutes en une fois, et le front les redemande toutes les 2,5 s pendant un chargement. Ce change donne de la couleur aux valeurs connotées, ajoute la variation du jour et le bandeau de synthèse (change n° 4 de la feuille de route), et pagine l'API et le tableau par 20 lignes.

## What Changes

- **Variation du jour** :
  - nouveaux champs `dayChange` et `dayChangePct` dans chaque fiche, calculés sur les deux dernières séances closes, déjà présentes dans l'historique : aucun appel Yahoo de plus ;
  - nouvelle colonne « Var. j » dans la famille Marché, après Clôture. Elle est en vert ou en rouge, avec ▲▼, et un fond teinté pour les mouvements de 3 % ou plus (DESIGN.md).
  - Le tableau passe de 17 à 18 colonnes.
- **Échelle de couleur des valeurs connotées** : PER, EPS, PEG, Rendement, Vol. 10/20/30/50 j et Potentiel sont colorés sur une échelle à cinq crans, de très favorable (vert) à très défavorable (rouge). Les seuils sont fixés dans la spec et rappelés dans les infobulles. Le Potentiel quitte l'ambre pour cette échelle. Le Consensus garde son échelle violet / ambre.
  - **Amendement de DESIGN.md** : la règle 7 (« un PER élevé n'est ni bon ni mauvais, il reste en blanc ») est remplacée.
- **Bandeau de synthèse** entre la barre supérieure et le tableau : cinq tuiles (PER, Rendement, Consensus, Vol. 30 j, Potentiel), calculées par le serveur sur **toutes** les valeurs de l'indice, et pas seulement sur les lignes affichées. Chaque tuile indique sur combien de valeurs porte la moyenne, et suit l'échelle de couleur.
- **Pagination par 20** :
  - l'endpoint des valeurs accepte `offset`, `limit`, `sort` et `order`. Il trie côté serveur et renvoie `total` et `summary` ;
  - **BREAKING (comportement)** : la spec disait que l'endpoint n'assurait pas le tri. Il le fait désormais. Sans paramètre, la réponse reste identique à l'actuelle (toutes les valeurs, ordre de l'indice), ce qui ne casse aucun client.
  - Le tableau affiche 20 lignes, puis 20 de plus à chaque clic sur « Afficher 20 de plus ».
  - Le tri, l'interrogation périodique et la progression du chargement portent sur les seules lignes chargées. Le tri reste calculé sur tout l'indice.
- **Métadonnées de fraîcheur** : `okCount` et `lastCloseDate` sont ajoutés à la réponse. La barre supérieure ne peut plus les déduire des lignes, puisqu'elle n'a plus toutes les valeurs.

## Capabilities

### New Capabilities

- `index-summary` : la synthèse d'un indice, c'est-à-dire les moyennes calculées par l'API sur toutes ses valeurs, et le bandeau de tuiles qui les affiche au-dessus du tableau.

### Modified Capabilities

- `stock-snapshot` : la liste des valeurs devient paginée et triée côté serveur, et chaque fiche gagne la variation du jour (`dayChange`, `dayChangePct`).
- `market-data-refresh` : les métadonnées de fraîcheur gagnent `okCount` et `lastCloseDate`, calculés sur tout l'indice.
- `screener-table` : la colonne Var. j est ajoutée (18 colonnes), l'échelle de couleur s'applique aux valeurs connotées, le potentiel change de couleur, et les lignes arrivent par pages de 20. Le tri et le chargement progressif s'appuient désormais sur l'API.
- `index-navigation` : la date de clôture et la progression du chargement viennent des métadonnées de l'API, et non plus des lignes affichées.

> **Prérequis** : `screener-table` et `index-navigation` n'existent encore que dans le change `add-screener-table`, terminé mais pas archivé. Il faut l'archiver avant d'archiver ce change.

## Hors périmètre

- Les filtres et la recherche (change n° 3). La synthèse porte toujours sur tout l'indice.
- Le défilement infini : les lignes suivantes se chargent par un bouton, et non au défilement.
- Le réglage daltonisme (bleu / orange) et le réglage de la teinte des mouvements forts. La teinte est toujours active.
- Des seuils de couleur par secteur ou relatifs à l'indice : les seuils sont absolus et identiques pour tous les marchés.
- Une moyenne pondérée par la capitalisation : les moyennes sont équipondérées, comme un portefeuille à parts égales.
- La conversion de devises, toujours absente. Aucune tuile ne porte sur un montant (Cap., Clôture).
- Tout changement de la récupération Yahoo : un marché est toujours rafraîchi d'un bloc, au plus une fois par 24 h.
- La conservation de la page chargée ou du tri après rechargement du navigateur.
- Le calendrier corporate (change n° 5).

## Impact

- **Backend** :
  - `app/snapshot.py` et `app/metrics.py` : calcul de la variation du jour ;
  - `app/models.py` : nouveaux champs de la fiche, `IndexSummaryOut`, et nouveaux champs de `IndexStocksOut` ;
  - `app/main.py` : paramètres de requête, tri, pagination et synthèse ;
  - nouveau module `app/summary.py` pour les moyennes, fonctions pures ;
  - nouveaux tests API et unitaires.
- **Frontend** :
  - `api.ts`, `useIndexStocks.ts` (pagination, tri transmis à l'API), `App.tsx` et `columns.tsx` (Var. j, échelle de couleur) ;
  - nouveaux `components/SummaryBand.tsx` et `colorScale.ts` ;
  - `TopBar.tsx` ;
  - `help.ts` (seuils, Var. j) et `styles/` (jetons de l'échelle, tuiles, bouton) ;
  - le tri client (`sortStocks`) est supprimé.
- **Cache** : les fiches déjà en cache n'ont ni `dayChange` ni `dayChangePct` (valeur `null`) jusqu'au prochain rafraîchissement de leur marché.
- **Documents** : DESIGN.md (règle 7, couleurs, écran de référence à 18 colonnes) et PLAN.md (feuille de route, API).
