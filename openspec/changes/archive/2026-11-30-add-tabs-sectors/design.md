# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation. Ce change suppose `add-search-filters` implémenté :
- l'endpoint des valeurs filtre, et renvoie `matchCount` et `sectors` ;
- l'état des filtres vit dans `App` ;
- `FilterBar` existe.

État actuel :
- **Routeur maison** (`router.ts`) : deux routes, `table` (`/`) et `stock` (`/valeur/{ticker}`). `navigate(path)` fait un `pushState`, et `useRoute` repose sur `useSyncExternalStore`.
- **`App`** :
  - il interroge l'indice via `useIndexStocks` tant que la route est `table`, et passe l'indice à `null` sur la page d'une valeur pour suspendre le chargement sans perdre l'état ;
  - la barre supérieure lit `refreshing`, `okCount`, `total`, `lastCloseDate` et `lastRefreshedAt` dans cette réponse ;
  - la synthèse lit `summary` dans cette même réponse.
- **Lien de retour** de `StockPage` : il est codé en dur vers `/`.
- **`summary.index_summary(stocks)`** : fonction pure qui ne dépend que de la liste reçue. Elle peut donc servir telle quelle pour un secteur.

## Goals / Non-Goals

**Goals :**
- Les onglets sont des routes : l'URL, l'historique et le rechargement fonctionnent sans code dédié.
- Une seule source pour l'en-tête de l'écran (barre supérieure, synthèse, décompte et secteurs des filtres) : la réponse de l'endpoint des valeurs, interrogée quel que soit l'onglet.
- Les agrégats sectoriels sont calculés par le serveur avec le code de la synthèse, sans le dupliquer.

**Non-Goals :**
- Pas de bibliothèque de routage : le routeur maison suffit pour trois chemins de plus.
- Pas de tri côté serveur des secteurs : il y en a 11 au plus.

## Decisions

### Les onglets sont des routes

`Route` gagne `{ name: 'sectors' }`, sur `/secteurs`. Le change suivant ajoutera `{ name: 'calendar' }`. Un helper `isIndexTab(route)` regroupe les routes d'onglet, et remplace les tests `route.name === 'table'` d'`App`.

`TabNav` est un `<nav aria-label="Vues de l'indice">`, qui contient des `Link` portant `aria-current="page"` sur l'onglet courant.

**Alternative écartée** : le motif ARIA `tablist`, avec des flèches gauche et droite et un état local. Nos onglets changent l'URL et l'historique : ce sont des liens de navigation, et le motif « navigation avec page courante » est le bon sémantiquement. Il est aussi plus simple : pas de gestion du focus au clavier.

### Une requête d'en-tête dans tous les onglets

`useIndexStocks` reste actif sur tous les onglets d'indice. Il fournit :
- la synthèse ;
- la fraîcheur et la progression de la barre supérieure ;
- `matchCount` et `sectors` pour la barre de filtres.

Sur l'onglet Secteurs, il continue de demander les lignes chargées du Dashboard. C'est 20 fiches dans le cas courant, un coût négligeable, et l'état du Dashboard est intact au retour : tri, pages et données.

L'onglet Secteurs ajoute une seconde requête, `useIndexSectors(market, index, filters)`. Elle a la même mécanique que `useIndexStocks` : `AbortController`, réponse obsolète ignorée et interrogation toutes les 2,5 s tant que `refreshing` vaut `true`. Le hook n'est monté que sur l'onglet Secteurs, et l'interrogation s'arrête quand on le quitte.

**Alternative écartée** : ajouter les agrégats sectoriels à la réponse des valeurs, avec un paramètre `include=sectors`. On n'aurait plus qu'une requête, mais la réponse des valeurs, déjà large, mêlerait deux contrats. Les deux endpoints restent indépendants et testables séparément.

**Alternative écartée** : calculer les agrégats côté client à partir de toutes les fiches (`limit=500`). Cela dupliquerait en TypeScript la logique de `summary.py`, ce qui irait contre le principe « une seule source pour les agrégats » posé par `add-summary-colors-pagination`.

### Endpoint des secteurs

Les deux endpoints de liste partagent leur préambule : validation du marché et de l'indice, `ensure_fresh`, construction de la liste et paramètres de filtre. On en fait une dépendance FastAPI, `index_stocks(market_id, index_id)`, et une dépendance de filtres `Filters`, plutôt que de copier le corps de `list_stocks`.

Le calcul vit dans `app/sectors.py` (fonction pure `sector_stats(all_stocks, retained, index_currency)`) :
- on groupe `retained` par `sector`, en ignorant `None` et les fiches sans données ;
- pour chaque groupe, on calcule `summary = index_summary(groupe)` et `dayChangePct = _mean(...)`. `_mean` est rendu public dans `summary.py` ;
- le dénominateur du poids est la somme des `market_cap` de `all_stocks`, non filtrées, dont la devise des comptes correspond à celle de l'indice. On ramène GBp à GBP, comme le fait déjà `currencyContext` côté front. La règle est dupliquée côté serveur : elle tient en une ligne et ne justifie pas un module partagé.

La devise de l'indice est déjà connue du serveur (`Index.currency` dans `markets.py`).

**Alternative écartée** : convertir les capitalisations en une devise commune. Il faudrait des taux de change, une nouvelle source de données, et ce serait hors périmètre. Au 27/11/2026, seules 3 valeurs du FTSE 100 sont concernées (DESIGN.md, « Points à vérifier »).

### Tableau des secteurs

`SectorsTable` réutilise :
- `HeaderCell`, pour l'infobulle et le tri. Il attend aujourd'hui une `Column` du Dashboard : on réduit sa prop au strict nécessaire (identifiant, aide « Pourquoi » et « Nos choix »), pour qu'il serve aux deux tableaux ;
- `DayChange` ;
- le rendu de pastille et score de la tuile Consensus de la synthèse (`CONSENSUS_LABELS` et `.cons-pill`). On n'utilise pas `ConsensusCell`, qui attend une fiche et dessine la barre de votes, qu'un secteur n'a pas ;
- les fonctions de cran de `colorScale.ts` ;
- les formats de `format.ts`.

Le tri est local, sur au plus 11 lignes, avec la même règle que le serveur : les valeurs absentes restent en fin de tableau. Pas de pagination ni de colonne figée : le tableau tient en largeur à 1 440 px.

Le nom du secteur est un `Link` vers `/`. Son `onClick` remplace `filters.sectors` par `[nom]` avant la navigation.

### Dernier onglet consulté

`App` mémorise le chemin du dernier onglet d'indice affiché (`lastTabPath`).
- **Lien de retour** : `StockPage` reçoit `backTo={lastTabPath}`, au lieu du `/` codé en dur.
- **Changement de marché ou d'indice depuis la barre supérieure** : `navigate(lastTabPath)`. On reste sur l'onglet courant, ou on y revient depuis la page d'une valeur.
- **Ouverture directe d'une valeur** : `lastTabPath` vaut `/` par défaut.

### Rendu des onglets (DESIGN.md)

- **Libellés** : 16 px, graisse 600, en Texte 2.
- **Onglet courant** : Texte 1, souligné d'un trait de 2 px en Texte 1, posé sur le filet de la nav.
- **Nav** : filet de 1 px Filet fort sur toute la largeur, et 24 px avant et après, comme entre deux blocs.
- **Survol** : Texte 1.
- **Focus clavier** : contour standard de DESIGN.md.

Aucune couleur vive : la nav n'est pas une donnée.

## Risks / Trade-offs

- [Deux requêtes par cycle d'interrogation sur l'onglet Secteurs pendant un chargement.] → Les deux réponses sont servies depuis SQLite, sans appel à Yahoo, avec au plus 225 fiches en mémoire. C'est acceptable.
- [Les deux réponses peuvent être décalées d'un cycle : synthèse à 40 valeurs, secteurs à 38.] → C'est transitoire pendant un chargement et invisible une fois `refreshing` à `false`. On ne synchronise pas les deux réponses.
- [Le poids ignore les valeurs cotées dans une autre devise.] → L'infobulle de Poids l'indique. Les cas sont rares et listés dans DESIGN.md.
- [Le front et le serveur ont chacun une règle « GBp → GBP ».] → Elle tient en une ligne et elle est testée des deux côtés.

## Migration Plan

Pas de migration : nouvel endpoint, nouvelles routes. Les URL existantes (`/` et `/valeur/{ticker}`) gardent leur comportement.
