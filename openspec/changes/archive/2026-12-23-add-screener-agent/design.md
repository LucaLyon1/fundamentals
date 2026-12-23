# Design

Rappel : les specs ont toujours la priorité sur ce document, sur `DESIGN.md`, `PLAN.md` et le README.

## Context

- Le Screener envoie une `ScreenerQuery` (combinaison, critères `RangeCriterion | ListCriterion`, tri, ordre) à `POST /api/screener`. `screener.screen` filtre des `ScreenerStock`, et `sort_rows` les trie.
- Côté frontend, ouvrir un screen enregistré fait `setDrafts(fromCriteria(criteria))`, `setMatch`, `setScreenerSort` (`App.tsx`). L'agent passe par le même chemin.
- Le client Anthropic (`llm`, partagé depuis `add-rolled-backtest`) offre `structured(tier, system, prompt, Model)`.
- Les 17 grands indices sont listés dans `suggestions.INDEX_CANDIDATES` (ticker, nom, devise, région). Leur historique complet passe par `BasketData.ensure_long_history`, et le dividende d'un indice de l'application par `index_dividend` sur ses constituants.
- Les indicateurs de cours des actions sont calculés dans `universe.py` (`realized_vol`, `_perf`, `_pct`).

## Goals / Non-Goals

**Goals :** l'IA ne fait que traduire ; tout ce qui est appliqué est vérifié par le code et visible dans le constructeur.

**Non-Goals :** une mémoire de conversation ; une recherche des indices sur Yahoo.

## Decisions

### 1. Une sortie plate, convertie et vérifiée par le code

Le modèle Pydantic demandé à l'IA est plat, ce qui le rend plus robuste qu'une union discriminée en sortie structurée :

```
universe: "stocks" | "indices"
match: "all" | "any"
criteria: [{ field, min, max, values }]
sort, order
understood
unsupported: [str]
```

`to_query` convertit chaque critère en `RangeCriterion` ou `ListCriterion` et laisse Pydantic les valider (indicateur connu, valeurs de liste connues, bornes ordonnées). Un critère qui échoue va dans `unsupported`, sous la forme « champ : valeurs ». Une capitalisation est demandée en milliards d'euros, l'unité du constructeur, puis multipliée par 10⁹ pour l'API. Les autres bornes sont dans l'unité du catalogue (%, ratio, nombre).

Pour les secteurs, `ListCriterion` ne vérifie pas les valeurs. L'agent les vérifie lui-même contre les 11 secteurs Yahoo.

### 2. Le catalogue dans le prompt

Le système liste chaque indicateur : identifiant, libellé français, unité. Il liste aussi les marchés, les indices de l'application, les 11 secteurs, les étiquettes de consensus, et les indicateurs valables pour les indices.

Les libellés recopient `screenerCatalog.ts`. C'est un doublon assumé : le prompt est du texte, et un test vérifie que chaque `MetricId` du backend y figure. Le prompt ne contient aucune donnée de valeur : seule la phrase de l'utilisateur et le catalogue partent chez Anthropic.

### 3. Les indices sont des `ScreenerStock`

`ProductService.index_rows()` construit un `ScreenerStock` par indice de `INDEX_CANDIDATES` :
- `market` = région ;
- `vol252`, `perf1m`, `perf3m` par les fonctions de `universe.py` ;
- `from_high52w` / `from_low52w` sur les 252 dernières clôtures ;
- `from_ma200` sur les 200 dernières ;
- `dividend_yield` par `index_dividend` pour les indices de l'application, sinon `None`.

Le filtre et le tri sont alors exactement ceux du Screener (`screen`, `sort_rows`). Les critères sans objet pour un indice (hors `INDEX_METRICS` et `market`) vont dans `unsupported`.

L'historique est assuré un indice à la fois (`ensure_long_history`, cache 24 h), comme les suggestions d'indices.

### 4. Frontend

- Le champ et le retour de l'agent vivent dans `ScreenerPage`, au-dessus du `CriteriaBuilder`.
- Une réponse « actions » remonte à `App` par `onAgentQuery(query)`, qui applique la requête comme un screen ouvert. Le screen courant est fermé, puisque les critères ne sont plus les siens.
- Une réponse « indices » garde ses lignes dans l'état de la page et les affiche dans le tableau « Indices », aux règles des tableaux.

Alternative écartée : une liste déroulante de suggestions de phrases, qui serait du contenu à maintenir pour un gain douteux.

## Risks / Trade-offs

- [L'IA choisit un mauvais indicateur ou une mauvaise borne] → tout passe par le constructeur, visible et corrigeable ; la phrase « Compris : » expose l'interprétation.
- [Unités mal comprises (0,03 pour 3 %)] → les unités sont écrites dans le catalogue du prompt, avec des exemples ; le constructeur montre la borne appliquée.
- [Premier screen d'indices lent : jusqu'à 17 appels Yahoo] → un à la fois, puis 24 h de cache ; « Traduction… » couvre l'attente.
- [Coût] → niveau `fast`, un appel par phrase.
