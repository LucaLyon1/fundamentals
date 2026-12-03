# Design

Rappel : les specs ont la priorité sur ce document, sur `DESIGN.md`, `PLAN.md` et les README.

## Context

- Le tour du Terminal (`terminal_service.py`) se déroule ainsi : routage System One, données, spécialistes (en vagues : le Financial Analyst d'abord en screening), sélection des cartes candidates par System One (`JevUISelector`), envoi des cartes, puis réponse de l'Orchestrator. Les cartes forment un catalogue fermé (`terminal_ui.py`, union discriminée) ; le frontend en rend chaque type par un composant dédié (`GenUIRenderer.tsx`, `cards.tsx`).
- Les états financiers (`get_financials`) gardent 4 exercices et les postes `Total Revenue`, `Free Cash Flow`, `Total Debt`, `Cash And Cash Equivalents`, etc. (`STATEMENT_LINES` dans `source_yahoo.py`), dans la devise des comptes. Le nombre d'actions n'y figure pas.
- Le frontend dispose déjà d'utilitaires de graphique (`chart.ts` : `paddedDomain`, `niceTicks`, `monthTicks`) et des couleurs d'identité `--series-1` à `--series-5`.

## Goals / Non-Goals

**Goals :**
- Une grammaire assez petite pour être validée strictement et rendue proprement, assez riche pour les 9 modèles intégrés et pour des modèles nouveaux raisonnables.
- Aucun nombre venu d'un LLM. Les modèles ne portent que des liaisons ; la résolution se fait en Python sur les faits du tour.
- Garder la latence d'un tour sans création : un appel System One de plus par spécialiste, en parallèle de la sélection des cartes.

**Non-Goals :**
- Un moteur de visualisation général : pas de facettes, de transformations libres, d'agrégations arbitraires ni d'axes multiples.
- Une interface pour éditer un modèle à la main.

## Decisions

### 1. Grammaire : un schéma Pydantic, des combinaisons permises par jeu de données
`backend/app/visual_grammar.py` définit `VisualSpec` (`extra="forbid"` partout) :

```
VisualSpec { kind, title, dataset, scope?, view?, x?, y?, series[], sense?, references[], quadrants? }
Encoding  { field, label? }
Reference { axis: x|y, value?: float, to?: float, level?: supports|resistances, label }
Quadrants { x: "median"|float, y: "median"|float, labels: [4 libellés : haut-gauche, haut-droite, bas-gauche, bas-droite] }
```

Chaque jeu de données déclare ses champs et les `kind` qu'il accepte. Le validateur vérifie la combinaison et les encodages obligatoires :

| Jeu | Lignes | Champs | `kind` permis |
|---|---|---|---|
| `stocks`, `peers`, `basket` (`scope` implicite) | une par valeur | `ticker`, `name`, `sector` + indicateurs du catalogue du Screener (`MetricId`) | `scatter` (x, y numériques), `bar` (x = `ticker`, 1 à 5 séries), `table` |
| `history` | une par séance et par valeur | `date`, `close`, `rebased`, `sma20`, `sma50`, `sma200` | `line` (x = `date`, séries ; références `level` permises) |
| `technicals` | une par valeur | `ticker`, `vsSma20`, `vsSma50`, `vsSma200`, `rsi14`, `macdHist`, `range52w`, `fromWindowHigh` | `bar`, `table` |
| `rsi` | une par séance et par valeur | `date`, `rsi14` | `line` |
| `breadth` (`view` : `markets` ou `sectors`) | une par marché ou secteur | `label`, `perf1m`, `perf3m`, `aboveMa200`, `forwardPe`, `vol30`, `count` | `scatter`, `bar`, `table` |
| `macro` | une par série de marché | `label`, `last`, `change1d`, `change1w`, `change1m`, `changeYtd`, `change1y` | `bar`, `table` |
| `financials` | une par exercice, première valeur du tour | `period` + postes de `STATEMENT_LINES` | `bar`, `table` |
| `dcf` (`view` : `bridge`, `projections` ou `sensitivity`) | voir `valuation-models` | — | `waterfall` (bridge), `bar` (projections), `heatmap` (sensitivity) |

- Les libellés sont du texte simple : `<`, `>` et `{` y sont refusés. Les nombres ne sont permis que dans `references` et `quadrants` (spec « Aucune donnée dans un modèle »).
- *Alternative écartée : Vega-Lite.* Il est trop riche à valider, permet des données en ligne (`values`), et son rendu sortirait de `DESIGN.md`.

### 2. Résolution : `resolve(spec, facts) -> ResolvedVisual`
Une fonction pure de `visual_grammar.py` produit `{ spec, points | rows | matrix | steps, omitted[], truncatedFrom? }` à partir du lot de faits du tour (`_facts`), enrichi de `dcf`. La troncature se fait à 40 points, 10 lignes ou 7 × 7. La carte `AgentVisualCard` porte la spécification et les données résolues. Le frontend ne lit jamais les faits : il ne rend que la carte.
- La nature épistémique se déduit du jeu de données : `opinion` si `dataset` vaut `dcf`, `facts` sinon.
- La provenance est celle des faits lus (`yahoo:cotation`, `yahoo:financials`…) ; pour le DCF, s'y ajoute `ia:financial_analyst`.

### 3. Bibliothèque : table `visual_templates`, modèles intégrés en code
- La table `visual_templates (id TEXT PRIMARY KEY, agent, status, title, purpose, spec JSON, created_at)` est créée par `CREATE TABLE IF NOT EXISTS`.
- Les modèles intégrés vivent dans `visual_library.py` (`BUILTIN_TEMPLATES`), avec des identifiants stables (`fa-dcf-bridge`, `ms-growth-value`, `ta-price-levels`…). Ils sont validés au chargement du module et n'entrent jamais en base. `VisualLibrary.templates(agent)` = intégrés + `kept` ; `draft` seulement par identifiant.
- La purge des brouillons de plus de 30 jours se fait à la construction de `VisualLibrary`, au démarrage.
- *Alternative écartée : écrire les intégrés en base au démarrage.* Il faudrait les migrer à chaque modification du code.

### 4. Pipeline du tour
Après les spécialistes :
1. Pour chaque hypothèse DCF du Financial Analyst, `valuation.dcf(...)` (Python) ; les refus deviennent des notes.
2. En parallèle (`asyncio.gather`) : la sélection des cartes existante, et un `jev.decide` par spécialiste réussi. La décision pose les questions `show_<templateId>` (Noul, avec titre et phrase d'usage) et `new_visual` (Noul). Son état contient la demande, la sortie du spécialiste résumée (titre et position) et les jeux de données disponibles dans le tour.
3. Les modèles retenus (au plus 2 par spécialiste, ≥ 0,5) sont résolus en `AgentVisualCard`. Un modèle dont les données sont vides est sauté.
4. Création (au plus une par tour : le spécialiste dont `new_visual` est le plus haut, ≥ 0,6, avec moins de 2 visuels) : on émet `visual_building { buildId, agent, label }`, puis on envoie toutes les autres cartes. Ensuite, `llm.structured("reasoning", …, VisualTemplateDraft)` reçoit la grammaire (champs et combinaisons permises, générés depuis le schéma), la demande et la liste des jeux disponibles. Validation, puis un second essai avec le motif ; en cas de succès, enregistrement en `draft` et `card_ready` avec `id = buildId` ; sinon `visual_failed { buildId, agent, message }` et une note pour la réponse.
5. Réponse de l'Orchestrator, qui reçoit aussi les titres des visuels et les notes.

Ordre des cartes envoyées : tableaux de valeurs, cartes choisies par l'orchestrateur, puis visuels des spécialistes. Le frontend les range dans leurs groupes.
- *Alternative écartée : passer les visuels par la question d'inclusion de l'orchestrateur.* Le spécialiste a déjà décidé, et une double décision rendrait le choix illisible.

### 5. DCF : `backend/app/valuation.py`, pur
- `dcf_inputs(financials, snapshot, sector) -> DcfInputs | Exclusion` : chiffre d'affaires, free cash flow et marge sur les exercices disponibles. La dette et la trésorerie viennent du dernier bilan. Le nombre d'actions vient du poste `Ordinary Shares Number`, ajouté à `STATEMENT_LINES` ; à défaut, il vaut capitalisation / dernière clôture (cours divisé par 100 pour une cotation en pence).
- `dcf(inputs, assumptions) -> DcfResult | list[str]` (motifs de refus) : projections, pont, valeur par action, potentiel, devise et sensibilité 5 × 5.
- `AnalystOutput` gagne `dcf: list[DcfAssumptions] = []`. Chaque élément porte `ticker`, `revenueGrowth[5]`, `fcfMargin`, `wacc`, `terminalGrowth`, et une justification par hypothèse. La routine du Financial Analyst gagne une consigne dans ses règles de sortie : « si FAITS contient `dcfInputs`… ». Son registre n'est pas modifié.
- Les états financiers sont récupérés pour 1 à 3 valeurs quand le Financial Analyst est activé sur `stock_analysis` ou `comparison`, par le `fetch_plan` existant (`financials=True`).

### 6. Frontend
- `terminalTypes.ts` : `AgentVisualCard`, `VisualSpec`, `ResolvedVisual`, et les événements `visual_building` et `visual_failed`.
- `useTerminal.ts` : `turn.building: {id, agent, label}[]`. `visual_building` l'alimente ; `card_ready` du même identifiant ou `visual_failed` l'en retirent.
- `TerminalCanvas.tsx` : les cartes de chargement s'affichent en tête de « Données vérifiées » : squelette Graphite, « Construction du visuel… » et nom du spécialiste.
- `components/terminal/visuals.tsx` : `LineVisual`, `BarVisual`, `ScatterVisual` (quadrants, étiquettes de points), `WaterfallVisual`, `HeatmapVisual` et `TableVisual`, en SVG sur `chart.ts`, avec « Voir les données ». La carte de chaleur suit l'échelle de connotation (valeur par action face à la dernière clôture, `sense`).
- La pastille « Nouveau modèle » et le bouton « Garder dans la bibliothèque » appellent `keepVisualTemplate(id)` dans `api.ts`. Le menu « Bibliothèque » de l'en-tête du Terminal suit le modèle de `SavedViewsMenu`.

## Risks / Trade-offs

- [Le modèle écrit des spécifications invalides] → La grammaire est décrite dans le prompt depuis le schéma lui-même, et on fait un essai de plus avec le motif. Un échec n'arrête pas le tour. Des tests couvrent un brouillon invalide puis valide.
- [Un DCF faux par hypothèses absurdes] → bornes strictes, justification obligatoire, carte marquée opinion, sensibilité affichée.
- [Bibliothèque encombrée] → seuls les modèles gardés sont proposés. Les brouillons sont purgés à 30 jours, et l'utilisateur peut retirer un modèle.
- [Latence] → un appel System One de plus par spécialiste, en parallèle de la sélection existante. La création n'est jamais attendue par les autres cartes.
- [Coût Yahoo du DCF] → 3 appels par valeur au plus, 3 valeurs au plus, cache de 24 h.

## Migration Plan

- Table créée au démarrage, et poste `Ordinary Shares Number` lu aux prochaines récupérations d'états financiers. Les états déjà en cache se rabattent sur capitalisation / clôture.
- Retour arrière : retirer `AgentVisualCard` du catalogue. Les vues sauvegardées qui en contiennent ne seraient alors plus relues : c'est à éviter une fois en usage.
