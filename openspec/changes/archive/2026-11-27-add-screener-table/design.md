# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Le backend existe : `backend/`, FastAPI, routes `GET /api/markets` et `GET /api/markets/{m}/indices/{i}/stocks`, le contrat étant décrit par les specs `market-universe`, `stock-snapshot` et `market-data-refresh`. Aucun frontend n'existe encore.

Node 24 et npm 11 sont installés sur le poste. La direction artistique est fixée par `DESIGN.md` à la racine.

Constats tirés des données réelles du 27/11/2026, qui ont orienté ce design :
- **Devises du FTSE 100** : CPG.L et IHG.L cotent en USD, MTLN.L en EUR. Les 97 autres cotent en GBp.
- **Valeurs cotées en pence** : leur `marketCap` est en GBP.
- **EPS** : il est en devise des comptes (HSBC : USD).
- **Date des résultats** : elle est vide pour 67 valeurs du FTSE sur 100.

## Goals / Non-Goals

**Goals :**
- Un écran unique, rapide, fidèle à DESIGN.md, utilisable dès le démarrage à froid grâce au chargement progressif.
- Une définition des colonnes en un seul endroit : en-tête, famille, unité, rendu, clé de tri et infobulle. Les changes suivants (filtres, synthèse) pourront la réutiliser.
- Un formatage testé unitairement : nombres fr-FR, signe moins, devises.

**Non-Goals :**
- Aucune bibliothèque de tableau, de gestion d'état ou de requêtes : 225 lignes au plus, un seul écran.
- Aucun routage : un seul écran, sans état dans l'URL.
- Aucune génération automatique des types TypeScript depuis OpenAPI : les types sont écrits à la main pour l'instant.

## Decisions

### Structure du frontend

```
frontend/
  index.html
  package.json
  vite.config.ts           # proxy /api -> http://127.0.0.1:8000
  tsconfig.json
  src/
    main.tsx
    App.tsx                # état : marché, indice, tri ; compose les zones
    config.ts              # APP_NAME (provisoire), POLL_INTERVAL_MS = 2500
    api.ts                 # types du contrat + fonctions fetch
    format.ts              # nombres, pourcentages, dates, devises (pur)
    columns.tsx            # les 17 colonnes : famille, en-tête, unité, rendu, tri, aide
    help.ts                # textes des infobulles (voir plus bas)
    useIndexStocks.ts      # chargement d'un indice + interrogation périodique + annulation
    useNavigation.ts       # marchés disponibles, sélection marché/indice
    components/
      TopBar.tsx           # nom, sélecteurs, fraîcheur, progression, erreur
      StocksTable.tsx      # tableau, surtitres, tri, colonne figée, skeleton
      ConsensusCell.tsx    # barre 64×6 + libellé + nombre d'analystes
      HeaderCell.tsx       # en-tête : bouton de tri + infobulle accessible
      TableFooter.tsx
    styles/
      tokens.css           # jetons de couleur et de typographie de DESIGN.md
      app.css
```

### Pas de bibliothèque de tableau

Un `<table>` natif suffit :
- le tri est une fonction pure : comparaison par clé, valeurs nulles toujours en fin de tableau ;
- la colonne figée s'obtient en CSS (`position: sticky; left: 0`) ;
- 225 lignes ne nécessitent pas de virtualisation.

Alternative écartée : TanStack Table. Elle apporterait une API de configuration à apprendre, pour des besoins qui tiennent en une centaine de lignes de code.

### Définition déclarative des colonnes

`columns.tsx` exporte un tableau `Column[]`. Chaque colonne a :
- `id` et `family` ;
- `header(ctx)`, où `ctx` contient les devises de l'indice, pour produire « Clôture GBp » ;
- `align` ;
- `render(stock, ctx)` ;
- `sortValue(stock)`, qui renvoie un nombre, une chaîne ou `null` ;
- `help`, une clé vers `help.ts`.

Le tableau, le tri et les infobulles lisent tous cette même définition.

### Devises et unités

La devise de cotation de l'indice vient de `GET /api/markets`, champ `currency`.

La devise des comptes de l'indice s'en déduit, avec GBp ramené à GBP. Elle sert d'unité pour Cap. et EPS.

Symboles d'en-tête : USD `$`, EUR `€`, GBP `£`, JPY `¥`, et `GBp` en toutes lettres.

Quand la devise d'une cellule diffère de celle de l'en-tête, on affiche le code ISO après le nombre, par exemple « 4 235,29 USD ». Les règles de comparaison sont celles de la spec `screener-table`.

Côté backend, les ajouts sont minimes :
- `financialCurrency` est déjà présent dans `INFO_KEYS`, et les fixtures enregistrées le contiennent. Il suffit de le porter dans `RawQuote` et `StockSnapshot`.
- La devise de référence des indices est une constante, déclarée avec chaque `Index` dans `markets.py`.

### Formatage (`format.ts`)

- `Intl.NumberFormat("fr-FR")`, avec un nombre de décimales fixe par colonne.
- On remplace ensuite le séparateur de milliers et le signe moins (U+2212). On le force pour ne pas dépendre de la version de l'ICU du navigateur.
- *Écart à l'implémentation* : le séparateur est U+2009 (espace fine) et non U+202F. Archivo n'a pas de glyphe pour U+202F, et celui de la police de secours mesure environ 1,4 px, ce qui le rend quasi invisible. Les cellules chiffrées sont en `nowrap`, donc l'espace ne coupe jamais un nombre.
- Les dates ISO s'affichent en `JJ/MM/AAAA`. L'heure de rafraîchissement s'affiche en heure locale, au format `JJ/MM/AAAA HH:MM`.
- Ce sont des fonctions pures, couvertes par des tests Vitest.

### Chargement et interrogation périodique (`useIndexStocks`)

1. À chaque changement d'indice, on annule la requête en cours avec un `AbortController`, et on ignore toute réponse dont l'identifiant de requête n'est pas le dernier.
2. Après chaque réponse, si `refreshing` vaut `true`, on programme la suivante par `setTimeout(2500)`. Le délai démarre après la réponse, ce qui évite que deux requêtes se chevauchent si l'API est lente.
3. Sur une erreur réseau ou HTTP, on garde les dernières données affichées et on remonte l'erreur à `TopBar`, qui affiche « Réessayer ».

Le tri courant est un état d'`App`, et il s'applique à chaque nouvelle réponse : une mise à jour ne réinitialise donc pas le tri.

Alternative écartée : TanStack Query. Elle gère cache et refetch, mais nos besoins se limitent à un seul endpoint, une interrogation conditionnelle et une annulation.

### Infobulles (`HeaderCell`)

- Le libellé de chaque en-tête est un bouton unique.
- L'infobulle s'ouvre au survol de l'en-tête et au focus du bouton, sans trier. Elle utilise `role="tooltip"`, et le bouton la référence par `aria-describedby`. Elle se ferme avec Échap. Le clic trie.
- *Écart à l'implémentation* : il n'y a pas de zone d'aide focalisable séparée. Elle aurait doublé les arrêts de tabulation (34 au lieu de 17), pour le même service.
- Elle est positionnée en `position: fixed` à partir du rectangle de l'en-tête, et bornée à la fenêtre. Elle n'est donc ni coupée par le défilement horizontal du tableau, ni débordante sur les dernières colonnes (vérifié à 1 440 px).
- L'unité de l'en-tête (« GBp », « Md£ ») est rendue à part, hors `text-transform: uppercase` : sinon « GBp » (pence) s'afficherait « GBP » (livres).

### Police et thème

- Archivo est auto-hébergée via `@fontsource-variable/archivo`, qui embarque les axes de graisse et de chasse. DESIGN.md signalait le risque que `tnum` disparaisse avec Google Fonts : l'auto-hébergement l'écarte.
- `font-variant-numeric: tabular-nums` s'applique à toutes les cellules chiffrées.
- Les jetons de DESIGN.md (surfaces, textes, crans de consensus) sont des variables CSS dans `tokens.css`.
- On utilise du CSS simple, sans framework CSS.

### Skeleton

Le surtitre figé (« Identité ») est limité à la colonne Société. Le reste de la famille devient une cellule de continuation non figée, qui ne recouvre donc pas les autres colonnes au défilement.

Une cellule de chargement est un bloc gris (Filet fort `#2F373F`) animé par un dégradé. Elle s'affiche uniquement pour une ligne `unavailable` pendant `refreshing`.

Elle est déclarée avec `prefers-reduced-motion` : sans animation si l'utilisateur l'a demandé.

### Développement local

- Le serveur Vite tourne sur le port 5173, avec un proxy `/api` vers `http://127.0.0.1:8000` (uvicorn). Il n'y a ni CORS à gérer ni URL d'API à configurer.
- Deux terminaux suffisent : `uvicorn app.main:app --reload` pour l'API, `npm run dev` pour le front.

### Tests

- Vitest avec jsdom et Testing Library.
- Unitaires : `format.ts`, le tri (valeurs nulles en fin de tableau), la détection des exceptions de devise.
- Composants : rendu du tableau à partir de fixtures JSON dérivées de réponses réelles, infobulles (survol, focus, absence de tri), interrogation périodique (faux timers, arrêt quand `refreshing` passe à `false`, réponse obsolète ignorée).

### Textes des infobulles (`help.ts`)

| Colonne | Pourquoi c'est important | Nos choix |
|---|---|---|
| Société | Identifie la valeur ; le ticker est son code sur Yahoo Finance. | Nom fourni par Yahoo, sinon celui de la liste de l'indice. « au JJ/MM/AAAA » signale des données conservées après un échec de mise à jour. |
| Secteur | On ne compare bien que des sociétés comparables : un PER ou une marge se lisent par secteur. | Classification sectorielle de Yahoo, qui n'est pas la nomenclature GICS ou ICB officielle. |
| Clôture | Prix de référence de tous les calculs : potentiel, ratios. | Clôture de la dernière séance terminée, c'est-à-dire le cours « At close » de Yahoo, et non son « Previous Close », qui est la séance d'avant. La séance du jour n'est retenue qu'une fois close. Devise de cotation : pence à Londres. |
| Cap. | Taille de la société, liée à sa liquidité et à son poids dans l'indice. | Fournie par Yahoo, en milliards, dans la devise locale et sans conversion (en livres pour les valeurs cotées en pence). Non comparable d'une devise à l'autre. |
| Vol. 10 j / 20 j / 30 j / 50 j | Amplitude des variations récentes, donc risque à court terme. Comparer 10 j et 50 j montre si le titre s'agite ou se calme. | Écart-type des N derniers rendements log journaliers de clôture, × √252 pour l'annualiser, en %. Vide si l'historique compte moins de N + 1 séances. |
| PER | Ce que le marché paie pour une unité de bénéfice. Il se compare au secteur et à l'historique de la société. | Trailing : cours divisé par le bénéfice par action des 12 derniers mois publiés (Yahoo), sans estimation. Vide si le bénéfice est négatif. |
| EPS | Bénéfice par action, base du PER. | Trailing, sur les 12 derniers mois publiés. Exprimé dans la devise des comptes, qui peut différer de celle du cours (HSBC publie en USD) : le code de devise est alors affiché. |
| PEG | PER rapporté à la croissance attendue des bénéfices. Un PEG proche de 1 ou inférieur est souvent lu comme un prix raisonnable au regard de la croissance. | PEG de Yahoo (`trailingPegRatio`, sinon `pegRatio`). La croissance utilisée provient des estimations relayées par Yahoo. |
| Rendement | Revenu versé chaque année, rapporté au prix. C'est une composante du rendement total. | Calculé par Yahoo sur le dividende annuel. 0 % pour une société qui ne verse rien : elle compte pour 0 dans les moyennes, comme dans un portefeuille. Vide si la donnée est inconnue. |
| Ex-date | Il faut détenir l'action la veille de cette date pour toucher le dividende ; le cours baisse d'autant ce jour-là. | Dernière date connue de Yahoo, qui peut être passée. |
| Consensus | Opinion moyenne des analystes qui suivent la valeur. | Score moyen Yahoo de 1 à 5 : Achat fort sous 1,5, Achat sous 2,5, Conserver sous 3,5, Vente sous 4,5, sinon Vente forte. La barre montre les votes du mois en cours ; le nombre est celui des analystes. |
| Objectif | Prix que les analystes attendent à 12 mois. | Moyenne des objectifs de cours relayés par Yahoo, dans la devise de cotation. |
| Potentiel | Écart entre l'objectif et le cours : la hausse, ou la baisse, que voient les analystes. | (Objectif ÷ Clôture − 1) × 100. L'écart absolu figure en petit. En ambre si l'objectif est sous le cours. |
| Résultats | Les publications de résultats font souvent fortement bouger le cours. | Première date annoncée, aujourd'hui ou plus tard (Yahoo). Vide si elle n'est pas encore annoncée, ce qui est fréquent pour Londres. |

## Risks / Trade-offs

- **[Tri par capitalisation avec devises mélangées]** → Dans le FTSE 100, CPG.L et IHG.L ont une capitalisation en USD. Elles sont triées avec les autres sans conversion, d'où un léger décalage de rang. C'est accepté : la conversion de devises est hors périmètre, et leur devise s'affiche dans la cellule.
- **[Fiches en cache sans `financialCurrency`]** → Jusqu'au prochain rafraîchissement du marché, la valeur est `null`, et l'EPS s'affiche sans code de devise, donc parfois avec une unité implicite fausse. On peut l'éviter avec `python -m app.cli refresh <marché>` après le déploiement du backend.
- **[Infobulles au survol sur écran tactile]** → Le survol n'existe pas au toucher. Le focus (tap sur la zone d'aide) ouvre l'infobulle. Le mobile est hors périmètre.
- **[17 colonnes sur 1 440 px]** → La largeur est juste. La colonne Société est figée et le défilement horizontal reste possible. Les volatilités utilisent la chasse resserrée d'Archivo (90 %) si nécessaire.
- **[Textes d'infobulles qui divergent des specs]** → Les textes reprennent les règles des specs. Toute évolution d'une règle de calcul devra mettre à jour `help.ts` dans le même change.
- **[Types TypeScript écrits à la main]** → Ils peuvent dériver du contrat. Un test compare les clés d'une fixture réelle de l'API à celles des types attendus.
