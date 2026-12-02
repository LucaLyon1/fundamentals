# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation.

État actuel :
- **Endpoint de l'indice** (`list_stocks` dans `main.py`) :
  - il lit le marché entier depuis SQLite (≤ 225 fiches) et complète les valeurs absentes par `identity_snapshot` ;
  - il calcule `summary`, `okCount`, `lastCloseDate` et `total` sur la liste complète ;
  - il trie avec `sort_stocks`, module pur, puis découpe `[offset : offset + limit]`.
- **Secteur** : il ne vient que de la fiche Yahoo. Le CSV de l'indice ne contient que le ticker et le nom, si bien qu'une valeur `unavailable` n'a pas de secteur.
- **Front** :
  - `useIndexStocks(market, index, sort, order)` repart toujours de l'offset 0 avec `limit = pages × 20`, et revient à une page quand l'indice change, grâce à la clé `pagesKey`, ajustée pendant le rendu ;
  - le tri vit dans `App`, ce qui le conserve au retour depuis la page d'une valeur ;
  - `LoadMore` reçoit `shown` et `total`.

## Goals / Non-Goals

**Goals :**
- Le filtrage s'insère dans la chaîne existante sans la réorganiser : **liste complète → métadonnées → filtre → tri → découpe**.
- Une seule requête par mise à jour, comme aujourd'hui. Les filtres sont de simples paramètres de plus.
- Un module de filtrage pur et testé sans HTTP, sur le modèle de `sorting.py`.

**Non-Goals :**
- Pas de filtrage en SQL, ni d'index texte : on filtre en Python, sur au plus 225 fiches.
- Pas d'état dans l'URL (hors périmètre du proposal).

## Decisions

### Ordre des opérations côté serveur

`list_stocks` :
1. construit la liste complète, comme aujourd'hui ;
2. calcule `total`, `okCount`, `lastCloseDate`, `summary` et `sectors` sur cette liste complète ;
3. applique `filter_stocks`, puis calcule `matchCount` ;
4. trie et découpe.

Calculer les métadonnées avant le filtre garantit, par construction, l'exigence « Métadonnées de l'indice indépendantes des filtres ».

**Alternative écartée** : calculer la synthèse sur la liste filtrée. L'utilisateur l'a écartée : la synthèse reste un repère sur tout l'indice.

### Module `app/filtering.py`

Le module contient deux fonctions pures.

`filter_stocks(stocks, q, sectors, labels, positive_upside)` ne garde que les fiches qui passent tous les filtres :
- `q` est normalisé comme les clés texte du tri : NFKD, sans diacritiques, puis `casefold()`, après `strip()`. On le compare par `in` au nom et au ticker normalisés. On réutilise `_text_key` de `sorting.py` en le rendant public (`text_key`), plutôt que de le dupliquer ;
- les secteurs sont comparés à l'identique (`s.sector in sectors`). Les noms viennent de `sectors` dans la réponse : pas de normalisation, pas d'ambiguïté ;
- `labels` est comparé à `recommendation_label` ;
- `positive_upside` garde les fiches où `upside_pct is not None and upside_pct > 0`.

`index_sectors(stocks)` renvoie une liste de `SectorOut(name, count)`, triée par `text_key(name)`, sans les fiches à secteur `None`.

### Paramètres FastAPI

- `q: str | None = Query(None, max_length=100)` : au-delà de 100 caractères, l'API répond 422 sans code dédié ;
- `sector: list[str] = Query([])` ;
- `consensus: list[RecommendationLabel] = Query([])` : on réutilise le `Literal` des étiquettes, s'il existe dans `models.py`, sinon on le crée. Une valeur hors liste donne 422 ;
- `positive_upside: bool = Query(False, alias="positiveUpside")`, en camelCase comme les champs JSON.

On garde la syntaxe répétée (`sector=A&sector=B`). Les noms de secteur Yahoo contiennent des espaces, mais pas de virgule : une liste séparée par des virgules serait possible, mais la répétition est native dans FastAPI et dans `URLSearchParams.append`.

### Réponse

`IndexStocksOut` gagne deux champs :
- `match_count: int`, sérialisé `matchCount` ;
- `sectors: list[SectorOut]`.

Les clients actuels les ignorent : le changement est rétrocompatible.

### Front : état des filtres

- **Type** : `Filters = { q: string; sectors: string[]; consensus: RecommendationLabel[]; positiveUpside: boolean }`.
- **État** : il est tenu dans `App`, à côté de `sort`. Il survit donc au changement d'indice et au passage par la page d'une valeur, comme le tri aujourd'hui.
- **Debounce** : `FilterBar` garde la saisie brute dans un état local et ne remonte `q` qu'après 300 ms sans frappe. Échap et « Effacer » remontent immédiatement. Tout le reste remonte au clic.
- **`useIndexStocks`** : le hook prend `filters` en paramètre :
  - la clé de retour à une page devient `${market}/${index}|${filtersKey}`, où `filtersKey` est une sérialisation stable : listes triées, `q` après `trim` ;
  - les dépendances de l'effet portent sur `filtersKey` et non sur l'objet, pour ne pas relancer de requête à chaque rendu ;
  - les données de l'indice courant sont gardées pendant le changement de filtre : on ne vide le tableau qu'au changement d'indice, comme pour le tri. Cela évite un clignotement à chaque frappe.
- **`fetchIndexStocks`** : il ajoute `q` s'il n'est pas vide, `sector` et `consensus` par `params.append`, et `positiveUpside=true` si « Positif » est choisi dans le menu Potentiel.

### Front : barre de filtres

`FilterBar` reçoit `filters`, `onChange`, `sectors`, `matchCount` et `total`. Elle tient sur une seule rangée : le champ de recherche (280 px), les menus Secteur, Consensus et Potentiel, puis, poussés à droite, le décompte « N valeurs sur total » en micro et le bouton « Effacer les filtres ».

**Révision (30/11/2026)** : la première version présentait les choix en pastilles visibles en permanence, sur deux rangées. L'utilisateur a demandé des menus déroulants, à choix multiples.

**Composant `FilterMenu`**, générique : un libellé, un résumé de la sélection et le contenu du panneau.
- **Motif « disclosure »** plutôt que `role="menu"` :
  - le bouton porte `aria-expanded` et `aria-controls` ;
  - le panneau, `role="group"` nommé par `aria-label` (« Secteur », « Consensus », « Potentiel »), contient des `<input type="checkbox">` (Secteur, Consensus) ou `type="radio"` (Potentiel) natifs, chacun dans son `<label>`. Fermé, il reste dans le DOM avec l'attribut `hidden`, pour que `aria-controls` désigne toujours un élément.

  Les cases natives donnent l'annonce « coché » et la navigation par Tab sans code dédié. Le motif `menu` d'ARIA imposerait une gestion des flèches et un focus itinérant, inutiles pour une liste de cases.
- **Fermeture** : à Échap, qui rend le focus au bouton, au second clic sur le bouton, et au `pointerdown` en dehors du composant, écouté sur `document` tant que le panneau est ouvert.
- **Un seul menu ouvert** : `FilterBar` tient l'identifiant du menu ouvert (`openMenu`) et le passe à chaque `FilterMenu`. Ouvrir un menu ferme donc l'autre.
- **Résumé** : une fonction pure `menuSummary(name, choices)`, dans `format.ts`, renvoie « Nom », « Nom : choix » ou « Nom · N ». Elle est testée seule.
- **Noms accessibles** : le bouton garde son texte visible pour nom (« Secteur », « Consensus : Buy »), comme le veut WCAG 2.5.3. Les en-têtes de colonnes « Secteur » et « Consensus » du tableau portent les mêmes noms, mais ils sont dans un autre repère, le tableau. La barre est une `region` nommée « Recherche et filtres ».

Rendu, conforme à DESIGN.md :
- **Bouton au repos** : 32 px de haut, texte en Texte 2, filet 1 px Filet fort, fond transparent, coins à 5 px, chevron ▾ en Texte 3.
- **Bouton avec une sélection** : texte en Texte 1, fond Survol, filet Texte 2. Aucune couleur vive : la couleur ne signifie que des données (DESIGN.md, « Principe »).
- **Panneau** : fond Panneau, filet 1 px Filet fort, coins à 4 px, 8 px de marge intérieure, ombre portée sombre, 4 px sous le bouton. Il est positionné en absolu, par-dessus le tableau.
- **Lignes du panneau** : 36 px de haut, case à gauche, libellé, et décompte en micro Texte 3 aligné à droite (Secteur). Au survol, la ligne prend le fond Survol.
- **Consensus** : chaque libellé est dans la pastille du tableau (`.cons-pill` et la couleur du cran). C'est une donnée connotée, la couleur y est donc justifiée.
- **Secteur** : la liste peut compter 11 lignes. Le panneau fait au plus 420 px de haut : les 11 secteurs de Yahoo tiennent sans défilement, et la liste défile au-delà.

### Front : aucun résultat

Quand `matchCount` vaut 0, `StocksTable` affiche une ligne unique qui couvre toutes les colonnes, avec le message et le bouton. Les en-têtes et leurs infobulles restent visibles : l'utilisateur garde ses repères, et le tri reste possible. `LoadMore` affiche alors « 0 sur 0 », sans bouton.

## Risks / Trade-offs

- [Pendant un premier chargement, les valeurs sans données n'ont pas de secteur : un filtre de secteur les masque, et la liste grossit au fil des réponses.] → Comportement assumé et cohérent avec le tri, qui met les valeurs nulles en fin de liste. L'interrogation périodique porte les filtres, et le tableau se complète seul.
- [Une recherche à chaque arrêt de frappe envoie une requête.] → Le debounce de 300 ms limite ce coût. La réponse vient de SQLite, sans appel à Yahoo, et les requêtes obsolètes sont déjà annulées par `AbortController`.
- [Les filtres conservés au changement d'indice peuvent donner un tableau vide (secteur absent du nouvel indice).] → L'état vide l'explique et propose d'effacer les filtres. Le secteur reste proposé et coché dans le menu, avec un décompte de 0, et le bouton affiche « Secteur : Utilities » : on comprend pourquoi.
- [`sectors` alourdit chaque réponse, interrogation périodique comprise.] → Une dizaine d'entrées, ce qui est négligeable.

## Migration Plan

Pas de migration : aucune donnée ni aucun schéma de cache ne change. Les nouveaux paramètres sont facultatifs, et les nouveaux champs de réponse sont ignorés par un client plus ancien.
