# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation.

État actuel, livré par `add-screener-table` :
- **Endpoint des valeurs** : `GET /api/markets/{m}/indices/{i}/stocks` renvoie toutes les fiches de l'indice, dans l'ordre du CSV. Il les lit d'un bloc dans SQLite (`Cache.read_market`), et complète les absentes par `identity_snapshot`.
- **Tri** : il est fait côté client (`sortStocks` dans `columns.tsx`).
- **Barre supérieure** : elle déduit la progression (`ok` / total) et la dernière clôture des lignes reçues.
- **`useIndexStocks`** : il réinterroge toute la liste toutes les 2,5 s tant que `refreshing` vaut `true`.
- **Historique** : la normalisation Yahoo garde déjà toutes les séances closes (`RawQuote.closes`), ce qui suffit pour la variation du jour.

Contraintes :
- 225 fiches au plus par indice, servies depuis SQLite.
- Yahoo n'est jamais appelé pendant une requête HTTP. Rien ne change de ce côté.

## Goals / Non-Goals

**Goals :**
- **Une seule source pour le tri et les agrégats** : le serveur, qui voit tout l'indice. Le front n'affiche que ce qu'il reçoit.
- **Des seuils de couleur en un seul endroit côté front**, testés, et repris tels quels dans les infobulles.
- **Une seule requête par mise à jour** : chargement, tri, page suivante et interrogation périodique passent tous par la même requête.

**Non-Goals :**
- Pas de pagination en SQL. On continue de lire le marché entier en mémoire (≤ 225 fiches), puis on trie et on découpe en Python.
- Pas de cache HTTP, d'ETag ni de bibliothèque de requêtes.

## Decisions

### Le serveur trie, pagine et résume

`list_stocks` construit la liste complète de l'indice comme aujourd'hui, puis :
1. calcule `summary`, `okCount`, `lastCloseDate` et `total` sur cette liste complète ;
2. la trie selon `sort` et `order` ;
3. la découpe en `[offset : offset + limit]`.

**Paramètres** : FastAPI les valide. `offset: int = Query(0, ge=0)`, `limit: int | None = Query(None, ge=1, le=500)`, `sort: SortKey | None`, `order: Literal["asc", "desc"] = "asc"`. Un paramètre invalide donne donc 422 sans code dédié. `SortKey` est un `Literal` des 18 clés de la spec.

**Tri** :
- les fiches à clé `null` sont mises de côté, le reste est trié par `sorted(..., reverse=desc)`, puis les nulles sont rajoutées en fin ;
- `sorted` est stable, mais `reverse=True` préserve lui aussi l'ordre des ex æquo : l'ordre de l'indice est donc conservé dans les deux sens ;
- `name` et `sector` sont comparés après `unicodedata.normalize("NFKD")`, sans les diacritiques, puis `casefold()` ;
- les dates (`date`) se comparent nativement.

**Agrégats** : ils vivent dans un module pur, `app/summary.py`, testé sans HTTP.

**Alternative écartée** : garder le tri côté client et ne paginer que l'affichage. Le front aurait alors toujours besoin des 225 fiches, ce qui irait contre la demande d'alléger les appels. Un tri sur les seules lignes chargées serait faux (scénario « Tri sur tout l'indice »).

**Alternative écartée** : un endpoint `/summary` séparé. Cela ferait deux requêtes par tick d'interrogation, pour des données toujours lues ensemble.

### Forme de la réponse

```jsonc
{
  "market": "us", "index": "sp100",
  "lastRefreshedAt": "…", "refreshing": false,
  "total": 101, "okCount": 101, "lastCloseDate": "2026-11-26",
  "summary": {
    "pe":                  { "value": 24.3, "count": 98 },
    "dividendYield":       { "value": 1.6,  "count": 101 },
    "recommendationScore": { "value": 2.14, "count": 100 },
    "recommendationLabel": "buy",
    "vol30":               { "value": 24.8, "count": 101 },
    "upsidePct":           { "value": 8.7,  "count": 99 }
  },
  "stocks": [ /* page demandée */ ]
}
```

Un objet `{ value, count }` par moyenne garde la valeur et son décompte ensemble. Le front les affiche côte à côte.

Le contrat reste rétrocompatible : on ajoute des champs, et sans paramètre la liste est identique à l'actuelle.

### Moyennes

- **PER** : moyenne harmonique des PER > 0, c'est-à-dire `n / Σ(1/PER)`.
  - C'est le PER d'un portefeuille à parts égales : le prix total divisé par le bénéfice total.
  - Elle résiste aux PER extrêmes : un PER de 300 pèse peu, au lieu de tirer la moyenne arithmétique vers le haut.
  - *Alternative écartée* : la médiane, qui ne correspond pas à un portefeuille.
- **Rendement** : moyenne des `dividendYield` connus, 0 compris.
  - Une société qui ne verse rien vaut 0, et le backend le garantit déjà (« Société sans dividende »).
  - `null` signifie « inconnu ». Le compter pour 0 fausserait la moyenne vers le bas pour une société qui verse peut-être un dividende. On l'exclut donc. PLAN.md écrivait « un dividende absent compte pour 0 % » : cela visait la société sans dividende, et on précise la formulation.
- **Score, Vol. 30 j et Potentiel** : moyennes arithmétiques des valeurs non nulles.
- **Arrondi** : aucun côté serveur. Le front formate.
- **Valeurs prises en compte** : celles dont `dataStatus` vaut `ok` ou `stale`. Une fiche `unavailable` n'a de toute façon que des `null`.

### Variation du jour

- `metrics.day_change(closes)` renvoie `(closes[-1] − closes[-2], (closes[-1] / closes[-2] − 1) × 100)`, ou `(None, None)` s'il y a moins de deux clôtures ou une clôture précédente ≤ 0.
- `build_snapshot` remplit `day_change` et `day_change_pct`.
- Les séances sont celles de `completed_sessions` : la variation compare bien la dernière séance close à la précédente, et non une séance en cours.

### Pagination côté front

`useIndexStocks(market, index, sort)` tient un état `pages` (1 au départ). Chaque requête demande `offset=0&limit=pages × 20&sort=…&order=…`.

| Événement | Effet |
|---|---|
| Changement d'indice | `pages = 1`, données vidées (comme aujourd'hui) |
| Changement de tri | nouvelle requête avec le même `pages` ; les lignes affichées restent jusqu'à la réponse |
| « Afficher 20 de plus » | `pages + 1` |
| `refreshing` = `true` | même requête toutes les 2,5 s |

On redemande toujours depuis l'offset 0, et non la seule page suivante :
- pendant un premier chargement, l'ordre par capitalisation change à chaque fiche arrivée. Des pages demandées séparément pourraient se chevaucher ou laisser des trous ;
- une seule requête rafraîchit d'un coup les lignes, la synthèse et la progression ;
- au pire, 225 fiches lues depuis SQLite en local : le coût est négligeable, et Yahoo n'est jamais touché.

L'annulation existante est conservée (`AbortController` et le drapeau `active`). Elle couvre aussi le changement de tri : une réponse obsolète est ignorée.

**Alternative écartée** : le défilement infini (IntersectionObserver). Il est plus fluide, mais moins prévisible, et l'utilisateur a demandé d'alléger la vue. Le bouton se remplace facilement plus tard, car il appelle la même fonction `loadMore`.

### Tri côté front

- `columns.tsx` perd `sortValue` et `sortStocks`. Chaque colonne gagne `sortKey`, la clé API : `consensus` donne `recommendationScore`, `upside` donne `upsidePct`, les autres colonnes gardent leur id.
- `SortState` reste un état d'`App`, passé à `useIndexStocks`.
- Tri par défaut : `marketCap` `desc`.

### Échelle de couleur (`colorScale.ts`)

- Un module pur exporte `type Tone = 'very-good' | 'good' | 'neutral' | 'bad' | 'very-bad'` et une fonction par indicateur : `peTone`, `pegTone`, `epsTone`, `yieldTone`, `volTone`, `upsideTone`. Chacune applique les seuils de la spec, avec `null` qui donne `null`.
- Les seuils sont des constantes exportées. `help.ts` les lit pour rédiger les infobulles, ce qui évite de recopier les chiffres à la main.
- Chaque `Column` gagne un `tone?: (s: Stock) => Tone | null`. `StocksTable` pose la classe `tone-<cran>` sur le contenu de la cellule.
- Le bandeau réutilise ces mêmes fonctions sur les moyennes.

| Jeton CSS | Hex | Contraste sur `#12161A` |
|---|---|---|
| `--tone-very-good` | `#4CCB8A` (= Hausse) | 8,8:1 |
| `--tone-good` | `#A6E4C3` | 12,6:1 |
| `--tone-neutral` | Texte 1 `#E8EBEE` | 15,2:1 |
| `--tone-bad` | `#F6A89F` | 9,5:1 |
| `--tone-very-bad` | `#F26B5E` (= Baisse) | 6,1:1 |

Le cran le plus marqué reprend les couleurs Hausse et Baisse de DESIGN.md. Les crans intermédiaires en sont des versions éclaircies : plus pâles, donc moins insistantes.

Le sens ne repose pas sur la seule couleur, car le nombre reste lisible et les seuils sont dans l'infobulle. Cela respecte l'esprit de la règle « la couleur ne porte jamais seule le sens ».

**Alternative écartée** : un fond teinté par cran, comme une heatmap. Sur 18 colonnes, cela devient vite illisible et entre en concurrence avec la pastille des mouvements forts.

### Var. j

- La colonne `dayChangePct` (famille Marché) se place après Clôture.
- Le rendu est `<span class="change up|down|flat [strong]">▲ +1,8 %</span>` : `strong` ajoute le fond à 14 % d'opacité, à partir de 3 % en valeur absolue.
- La flèche est en `aria-hidden`, et le signe porte le sens pour les lecteurs d'écran.
- Les seuils de ±0,1 % et 3 % sont ceux de DESIGN.md.

### Bandeau de synthèse (`SummaryBand.tsx`)

- Une rangée de cinq tuiles, posée sur le fond Panneau avec une bordure Filet, comme le tableau. L'espace la sépare de la barre supérieure (gouttière de 16 px) et du tableau.
- Chaque tuile contient :
  - un libellé en style en-tête (11 px, capitales) ;
  - la valeur en chiffre clé (24 px, 600, `tnum`), avec la classe de cran ;
  - « sur N valeurs » en micro.
- Elle porte une infobulle au survol et au focus : la tuile est focalisable (`tabIndex=0`) et décrite par `aria-describedby`.
- La logique de positionnement de l'infobulle de `HeaderCell` (fixed, bornée à la fenêtre) est extraite dans un petit hook `useTooltip`, partagé par les en-têtes et les tuiles.
- Le bandeau s'affiche dès que la réponse de l'indice est là, même en démarrage à froid : les tuiles montrent alors « — ».

### Barre supérieure

`TopBar` lit `okCount`, `total` et `lastCloseDate` dans la réponse, et ne parcourt plus `stocks`.

### Documents

- **DESIGN.md** :
  - règle 7 réécrite : couleur pour les variations, le consensus et les valeurs connotées (échelle à cinq crans) ;
  - nouvelle section « Échelle de connotation » ;
  - écran de référence passé à 18 colonnes, avec Var. j ;
  - case cochée « couleurs Marché sans colonne ».
- **PLAN.md** : endpoint paginé, champs ajoutés, change n° 4 marqué comme livré par ce change.

### Tests

- **Backend** :
  - `summary.py` : moyenne harmonique, dividende 0 inclus et `null` exclu, démarrage à froid ;
  - `metrics.day_change` ;
  - API : pagination, dernière page, 422 (`limit=0`, `sort=foo`, `order=up`), tri `desc` avec `null` en fin, tri accentué, `okCount` et `lastCloseDate` calculés hors de la page.
- **Frontend** :
  - `colorScale` : chaque frontière de la spec ;
  - `useIndexStocks` : `limit` = pages × 20, `loadMore`, changement de tri, interrogation sur les lignes chargées, retour à 20 au changement d'indice ;
  - `StocksTable` : Var. j (hausse, forte baisse, stable), classes de cran ;
  - `SummaryBand` : valeurs, « — », tuile Consensus ;
  - `TopBar` : progression lue dans la réponse.
- Les fixtures JSON du front sont régénérées depuis l'API, ou complétées avec les nouveaux champs. Le test « clés du contrat » les vérifie.

## Risks / Trade-offs

- **[Seuils absolus]** → Un PER de 25 est cher à Tokyo mais banal pour la tech américaine. Les seuils sont des ordres de grandeur, rappelés dans les infobulles, et regroupés en un seul module pour les ajuster facilement. Des seuils par secteur sont hors périmètre.
- **[Vert et rouge partagés entre Marché et valorisation]** → DESIGN.md réservait le vert et le rouge aux mouvements de cours. C'est la demande explicite de l'utilisateur (« bon PEG = vert »). La famille Analystes garde ses couleurs violet et ambre pour le consensus. Le Potentiel, lui, passe sur l'échelle verte et rouge. DESIGN.md est amendé.
- **[Mode daltonisme]** → L'échelle verte et rouge n'est pas lisible par tous. Le réglage bleu / orange reste hors périmètre. Les jetons `--tone-*` permettront de le brancher sans toucher aux composants.
- **[Fiches en cache sans `dayChange`]** → Var. j affiche « — » jusqu'au prochain rafraîchissement du marché. Lancer `python -m app.cli refresh <marché>` après le déploiement règle le problème.
- **[Changement de tri pendant une réponse lente]** → La réponse de l'ancien tri arriverait après coup. L'annulation et le drapeau `active` l'ignorent déjà. Le test du changement de tri le vérifie.
- **[Requête à 225 fiches après plusieurs « Afficher 20 de plus »]** → C'est la taille actuelle de la réponse : aucune régression.

## Migration Plan

1. **Prérequis** : archiver `add-screener-table`, pour que `screener-table` et `index-navigation` existent dans `openspec/specs/`.
2. Déployer le backend : les nouveaux champs sont additifs, et un client sans paramètre reçoit la même liste qu'avant.
3. Lancer `python -m app.cli refresh us` (puis les autres marchés, à quelques minutes d'intervalle) pour remplir `dayChange`.
4. Déployer le frontend.

**Retour arrière** : revenir au frontend précédent suffit, car le backend reste compatible avec lui.
