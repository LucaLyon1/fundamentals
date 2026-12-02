# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation. Ce change suppose implémentés et archivés :
- **`add-corporate-calendar`** : quatre onglets possibles, `lastTabPath` et `isIndexTab`.
- **`add-universe-refresh`** : table `universe_quotes`, taux de change, `ensure_universe_fresh()`, `GET /api/universe`.
- **`add-deep-data-trickle`** : fiches et données approfondies à jour pour tout l'univers, et champ `deep`.

État actuel du front :
- **`App`** tient l'état de l'indice : filtres, tri, horizon du calendrier et `lastTabPath`.
- **`useIndexStocks`** est suspendu (indice à `null`) hors des onglets d'un indice, ce qui conserve son état.
- **Composants réutilisables** :
  - `HeaderCell`, avec infobulle et tri facultatif ;
  - `FilterMenu`, menu déroulant à cases ;
  - `LoadMore` ;
  - `DayChange` ;
  - le rendu de la pastille de consensus ;
  - les crans de `colorScale.ts`, dont ceux des données approfondies (croissance, marges, ROE, dette, bêta).

## Goals / Non-Goals

**Goals :**
- Un catalogue des indicateurs unique côté serveur, qui sert à la validation, à l'évaluation et au tri. Son pendant côté front sert à l'affichage : libellés, unités, crans, aides.
- Une évaluation pure et testée, sur des lignes fusionnées des deux couches.
- La même mécanique que le Dashboard : une requête qui repart de l'offset 0 avec `limit = pages × 20`, l'interrogation périodique pendant un rafraîchissement, l'annulation des réponses obsolètes.

**Non-Goals :**
- Pas d'index ni de requête SQL dédiés : 542 lignes en mémoire, l'évaluation prend moins de 10 ms.
- Pas d'état dans l'URL : le partage par URL est hors périmètre.

## Decisions

### Requête en `POST`, validée par pydantic

Les critères sont une liste d'objets typés. Les passer en paramètres d'URL serait fragile. `POST /api/screener` reçoit un modèle `ScreenerQuery` :
- `match: Literal["all", "any"]` ;
- `criteria: list[Criterion]`, 20 au plus. `Criterion` est une union discriminée par `kind` :
  - `RangeCriterion` (`kind: "range"`, `metric`, `min`, `max`), avec un validateur qui exige au moins une borne et `min ≤ max` ;
  - `ListCriterion` (`kind: "list"`, `field`, `values`) ;
- `sort` : `name` ou un identifiant du catalogue ;
- `order`, `offset` et `limit` (1 à 500, 20 par défaut).

`metric`, `field` et `sort` sont des `Literal` générés depuis le catalogue. Un indicateur inconnu donne donc 422, sans code dédié. Les identifiants de marché et d'indice sont contrôlés par un validateur, contre `MARKETS`.

### Catalogue et lignes fusionnées (`app/screener.py`)

`CATALOG: dict[str, Metric]` associe chaque identifiant à sa couche (`light` ou `deep`) et à un accesseur.

`screener_rows(universe, quotes, snapshots, details)` produit une `ScreenerRow` par valeur de l'univers :
- **identité** : depuis l'univers ;
- **secteur** : depuis la fiche, la couche légère ne le fournit pas ;
- **indicateurs légers** : depuis `universe_quotes` ;
- **`peg`, `upsidePct`, `analystCount`** : depuis la fiche ;
- **croissance, marges, ROE, dette, bêta** : depuis les données approfondies ;
- **`deepAsOf`** : le `as_of` de la fiche.

Pour éviter 542 lectures, le cache gagne deux lectures groupées :
- `read_all_snapshots()` : une requête sur `snapshots` ;
- `read_all_details()` : une requête sur `stock_details`.

**Pourquoi le PER, le rendement et le score viennent de la couche légère** : elle est la plus fraîche et couvre tout l'univers. La fiche n'est à jour que si le compte-gouttes est passé.

### Évaluation à trois états

`evaluate(row, criterion)` renvoie `True`, `False` ou `None` (donnée manquante).
- **`match = all`** : une ligne est retenue si tous ses résultats valent `True`.
- **`match = any`** : une ligne est retenue si au moins un résultat vaut `True`.
- **`missingData`** : le nombre de lignes non retenues dont au moins un résultat vaut `None`.

Le tri réutilise la règle de `sort_stocks` (valeurs absentes en fin de liste, tri stable), appliquée aux `ScreenerRow`.

### Front : route, onglets et barre supérieure

- **Routes** : `Route` gagne `{ name: 'screener' }`, sur `/screener`. `TABS` est réordonné : Dashboard, Screener, Secteurs, Calendrier corporate.
- **Helpers** :
  - `isTab(route)` : tous les onglets ; il remplace `isIndexTab` pour `lastTabPath` et `TabNav` ;
  - `isIndexTab(route)` : seulement les trois onglets d'un indice ; il commande la synthèse, la barre de filtres et `useIndexStocks`.
- **Sur le Screener** :
  - `useIndexStocks` reçoit un indice à `null` : il est suspendu, comme sur la page d'une valeur, et son état est conservé ;
  - `TopBar` reçoit une prop `universe`. Quand elle est fournie, la barre masque les sélecteurs et affiche « Univers mis à jour le … », avec l'indicateur de chargement.
- **Lien de retour** : `StockPage` reçoit `backLabel = 'Screener'` quand `lastTabPath` vaut `/screener`.

### Front : état et requête

- **État** : `App` tient `screener: { match, criteria: CriterionDraft[], sort, order }` et le nombre de pages du Screener. Ils survivent ainsi au changement d'onglet et à la page d'une valeur.
- **`CriterionDraft`** : il garde la saisie brute des bornes (chaînes), pour ne pas perdre une saisie partielle comme « 1, ». `toCriteria(drafts)` en tire les critères valides et convertit les unités : Md€ en euros, virgule en point. Elle signale les erreurs par ligne. Seuls les critères valides partent dans la requête.
- **Lecture des montants** : une fonction pure `parseCap(text)`, dans `format.ts`, renvoie un montant en euros ou `null`.
  - **Normalisation** : suppression des espaces (y compris insécables et fines) et du « € », mise en minuscules, virgule remplacée par un point, « − » (U+2212) remplacé par « - ».
  - **Reconnaissance** : `^(-?\d+(\.\d+)?)(m|mio|md|mds|mrd|b|bn|t|tn)?$`. Sans unité, le nombre est en milliards. Les espaces de milliers ne posent pas de problème, puisqu'ils ont été supprimés : « 2 000 » se lit 2000.
  - **Ambiguïté assumée** : « B » et « Bn » valent le *billion* anglais (10⁹), soit un milliard, et « T » le *trillion* (10¹²). Ce sont les abréviations des terminaux financiers. Le mot français « billion » (10¹²) n'est pas reconnu, pour éviter toute confusion.
  - **Retour visuel** : sous le champ, la valeur comprise s'affiche au format compact des cellules (`formatCap`, « = 1,2 T€ »). L'utilisateur voit ainsi tout de suite comment sa saisie a été lue.
  - **Autres bornes** : `parseBound(text)` accepte en plus un « % » final ; on ne lui passe pas d'unité de montant.
- **Envoi** : une clé stable des critères valides est débouncée de 300 ms. Le hook `useScreener(query, active)` suit la même mécanique que `useIndexStocks` :
  - requête depuis l'offset 0, avec `limit = pages × 20` ;
  - retour à une page quand les critères changent ;
  - `AbortController` pour les requêtes obsolètes ;
  - interrogation toutes les 2,5 s tant que `universe.refreshing` vaut `true`.

  Il ajoute un helper `postJson` à `api.ts`.

### Front : catalogue d'affichage et constructeur

`screenerCatalog.ts` décrit chaque indicateur :
- identifiant et libellé court d'en-tête (« Marge op. ») ;
- libellé long, pour le choix de l'indicateur (« Marge opérationnelle ») ;
- famille, unité de saisie (`%`, `Md€` ou ratio) et nombre de décimales ;
- cran de couleur, en réutilisant `colorScale.ts`, et aide pour l'infobulle.

Un test vérifie que ses identifiants sont exactement ceux du catalogue serveur, figés dans une fixture de réponse.

`CriteriaBuilder` affiche une ligne `CriterionRow` par critère :
- **choix de l'indicateur** : un `<select>` natif à `<optgroup>` par famille. Il est accessible et sobre, et une soixantaine d'options s'y lisent mieux qu'une liste personnalisée ;
- **critère numérique** : deux champs, « min » et « max », suivis de leur unité ;
- **critère de liste** : un `FilterMenu`, à cases ;
- **bouton de retrait** : « × », avec `aria-label` « Retirer le critère … ».

Sous les lignes :
- « + Ajouter un critère » ;
- la bascule « Toutes les conditions » / « Au moins une », au rendu des boutons d'horizon du calendrier ;
- « Réinitialiser » ;
- la note sur les euros.

Le nouveau critère par défaut est « Cap. ≥ … Md€ », sans valeur : c'est le premier filtre qu'on pose en général, et il reste sans effet tant qu'aucune borne n'est saisie.

### Front : tableau des résultats

`ScreenerTable` construit ses colonnes :
- colonnes fixes : Société, Marché, Secteur, Cap. (`formatCap(marketCapEur, 'EUR')`, « 1,21 T€ ») ;
- colonnes des critères numériques, dédoublonnées ;
- colonnes finales : PER, DIV%, Consensus, Potentiel, s'ils ne figurent pas déjà.

Il réutilise `HeaderCell` (tri par l'API), les crans et les formats. La colonne Société est figée, et le tableau défile en largeur si les critères sont nombreux. Le libellé de Marché vient de `GET /api/markets` (« États-Unis », « Europe », « Asie »).

### Rendu (DESIGN.md)

- **En-tête de l'onglet** : « Tous les marchés · 542 valeurs » en titre de section ; la couverture en micro, en Texte 3.
- **Constructeur** : un panneau (fond Panneau, filet Filet, coins à 4 px, 16 px de marge intérieure), avec des lignes de 40 px séparées de 8 px. Champs et `<select>` de 32 px, au rendu du champ de recherche ; unité en micro, en Texte 3. Erreur de ligne en micro, en ambre (`--amber`), comme les messages d'erreur existants.
- **Décompte** : en micro, à droite au-dessus du tableau.
- **Note des euros** : en micro, en Texte 3, sous le constructeur.

## Risks / Trade-offs

- [Le catalogue existe deux fois, côté serveur pour la validation et côté front pour l'affichage.] → Un test front compare les identifiants à une fixture de réponse du serveur, et un test serveur fige la liste. Un indicateur ajouté d'un côté sans l'autre casse un test.
- [Peu de valeurs ont des données approfondies tant que le compte-gouttes n'a pas fait un passage.] → L'en-tête affiche la couverture, et le décompte les valeurs écartées : l'utilisateur sait pourquoi.
- [Un `<select>` natif ne se stylise que partiellement.] → Bordure, fond, taille et police s'appliquent ; seule la liste déroulante reste native. C'est acceptable, et le gain en accessibilité est réel.
- [Avec de nombreux critères, le tableau devient large.] → La colonne Société est figée et le tableau défile en largeur, comme le Dashboard.

## Migration Plan

Pas de migration : nouvel endpoint, nouvelle route. Les onglets existants gardent leurs URL.
