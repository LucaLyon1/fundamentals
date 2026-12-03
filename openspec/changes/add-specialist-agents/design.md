# Design

> Les specs (`specs/terminal-specialists`, `specs/ai-terminal`) ont la priorité sur ce document.

## Context

- **Agents actuels** (`terminal_agents.py`) : un registre `AGENTS` de `AgentSpec` (`name`, `label`, `routing`, `system`, `output`, `facts`).
  - `routing` est la question `Noul` posée à Laya ; un agent est activé à partir de 0,55.
  - `facts` filtre le lot de faits construit par `TerminalService._facts`.
  - Deux sorties existent : `ThesisOutput`, rendue en `ThesisSynthesisCard`, et `MentorOutput`, rendue en `MentorCritiqueCard`.
- **Encombrement observé** :
  - `_screen_card` garde jusqu'à `MAX_SCREEN_CARD_ROWS = 12` lignes, panier de l'Analyst en tête ;
  - le prompt de l'Analyst demande 4 à 6 valeurs, et le nombre voulu par l'utilisateur n'est lu nulle part ;
  - pour une seule valeur, `FundamentalsTableCard` ajoute 3 pairs.
- **Historiques** : seules les clôtures sont stockées (`[date, close]`). Les historiques `2y` et `5y` sont récupérés à la demande dans `on_demand_cache`.
- **Univers** : `universe_quotes` porte, pour 542 valeurs, `perf1m`, `perf3m`, `fromMa200`, `forwardPe`, `vol30`, le marché et le secteur. La largeur de marché se calcule donc sans réseau.

## Goals / Non-Goals

**Goals :**
- Chaque spécialiste est décrit en un seul endroit (identité, profil, routine, faits, sortie), lisible et modifiable sans toucher à l'orchestrateur.
- Tous les indicateurs techniques et les agrégats de marché sont calculés dans du code pur, testé sans réseau.

**Non-Goals :**
- Des agents qui appellent eux-mêmes des outils (boucle d'outils). La routine est déterministe côté Python : les faits sont préparés avant l'appel, et l'agent rédige.

## Decisions

### 1. `AgentSpec` enrichi : identité, profil et routine
`AgentSpec` gagne trois champs :
- `identity` : qui est l'agent, en une phrase ;
- `profile` : la question de routage posée à Laya, en anglais comme les autres questions ;
- `routine` : la liste ordonnée de ses étapes.

Le prompt système se construit ainsi : identité, routine numérotée (« Suis ces étapes dans l'ordre »), consignes de sortie, puis les règles communes existantes (`COMMON_RULES`). Les trois profils :
- **Market Strategist** : « Does the request need a top-down market view: macro regime, rates, central banks, inflation, risk appetite, regional or sector rotation, allocation, or how the market backdrop affects the stocks or basket discussed? »
- **Financial Analyst** : « Does the request need a company-level financial view: valuation versus peers, growth, margins, balance sheet, free cash flow, analyst consensus, financial statements, comparing companies or selecting stocks on fundamentals? »
- **Technical Analyst** : « Does the request need a chart reading: trend, moving averages, momentum, overbought or oversold, supports and resistances, entry or invalidation levels, or timing? »

*Alternative écartée* : un fichier YAML de définitions d'agents. Ce serait un format de plus pour trois agents, sans validation de type des sorties.

### 2. Sorties structurées par spécialiste, une seule carte d'opinion
- `StrategistOutput` : `headline`, `stance`, `regime`, `tilts[{target, position, reason}]` (1 à 4), `points`, `risks`.
- `AnalystOutput` : `headline`, `stance`, `valuations[{ticker, verdict, reason}]`, `catalysts`, `points`, `risks`, et `basket` pour le screening.
- `TechnicalOutput` : `headline`, `stance`, `views[{ticker, trend, levels, invalidation}]`, `points`, `risks`.

Les trois sont rendues dans `ThesisSynthesisCard`, qui gagne `sections: list[{label, items: list[str]}]` (au plus 4 rubriques) et un `agent` élargi.
L'ancien `agent` (`analyst`, `economist`) reste accepté pour relire les vues sauvegardées. `MentorCritiqueCard` reste dans l'union pour la même raison, mais aucun code ne la produit.
*Alternative écartée* : trois cartes d'opinion distinctes. Le rendu serait presque identique, pour trois composants et trois types de plus. Les rubriques suffisent.

### 3. Module pur `technicals.py`
Il reçoit `list[PricePoint]` et renvoie un `TechnicalSnapshot` par valeur :
- les moyennes mobiles simples ;
- l'EMA du MACD, initialisée par la moyenne simple de la première fenêtre ;
- le RSI de Wilder (lissage `(prev × 13 + x) / 14`) ;
- les croisements, en remontant la série jusqu'au dernier changement de signe ;
- les pivots, selon les règles de la spec.

La pente de la moyenne 200 se mesure par la différence entre la moyenne 200 du jour et celle de 20 séances plus tôt.
La source est l'historique `2y` existant (`fetch_plan(..., long_history="2y")`) : quand le Technical Analyst est activé, le service force `long_history` à `2y`, même si Laya n'a pas demandé d'historique long.

### 4. Largeur de marché dans `terminal_tools.py`
`market_breadth(scope_sectors)` lit les lignes de l'univers et calcule des médianes et des parts par marché, puis par secteur, sur l'ensemble de l'univers. Elle n'ajoute aucun appel réseau. La provenance est celle de l'univers : `asOf` du dernier rafraîchissement, `stale` au-delà de 24 h.
Les faits ne sont construits que si le Market Strategist est activé.

### 5. Faits par spécialiste

| Spécialiste | Faits reçus |
|---|---|
| Market Strategist | `macro`, `breadth`, `stocks`, `news` |
| Financial Analyst | `stocks`, `peers`, `financials`, `news`, `screen` |
| Technical Analyst | `technicals`, `stocks` (identité et devise) |

`risk` reste calculé pour la `RiskProfileCard`, qui reste une carte de faits, mais aucun spécialiste ne le reçoit.

### 6. Nombre de valeurs du screening et lignes affichées
- `DropScreenParams` gagne `count` (de 1 à 10, 5 par défaut), lu par le modèle léger dans la même consigne que les autres paramètres.
- La consigne du Financial Analyst devient « retiens exactement `count` valeurs » au lieu de « 4 à 6 ».
- `_screen_card` ne garde que les valeurs du panier, tronqué à `count`. Si le panier est vide ou si l'agent a échoué, elle garde les `count` premières candidates sans `in_basket`.
- `DropScreenCard` gagne `selected_count`. L'en-tête affiche « N retenues sur M candidates ».
- `MAX_SCREEN_CARD_ROWS` disparaît.

### 7. Pairs seulement sur demande
Une question `Noul` de plus dans le routage : `wants_peers` (« Does the request ask to compare with peers or the sector? »). Si elle passe 0,5, le tableau ajoute au plus 3 pairs. Sinon, les pairs restent dans les faits du Financial Analyst, pour sa comparaison de valorisation, mais n'apparaissent pas dans le tableau.

### 8. Intentions
- `thesis_critique` est retirée.
- `technical_analysis` est ajoutée (« Chart reading of one or more stocks: trend, levels, momentum, timing »).
- `STOCK_INTENTS` contient désormais `stock_analysis`, `comparison` et `technical_analysis` : l'extraction des tickers s'applique aussi aux demandes techniques.
- Le repli par intention suit la spec « Registre des spécialistes ».

### 9. Frontend
- `terminalLabels.ts` : les nouveaux libellés, et le badge « Expérimental » du Technical Analyst. Les anciens libellés restent pour les vues sauvegardées.
- `cards.tsx` : les rubriques de `ThesisSynthesisCard`, `MarketBreadthCard` (deux blocs de tableau, marchés puis secteurs, connotation des performances) et `TechnicalSnapshotCard` (tableau, tendance en pastille au rendu du sentiment, RSI connoté au-dessus de 70 et sous 30).
- Les styles utilisent uniquement les jetons de `tokens.css`.

## Risks / Trade-offs

- [Trois agents lancés à chaque question large : coût et latence plus élevés] → ils tournent en parallèle, et le profil de chacun est étroit. Le jeu d'évaluation de `add-basket-analytics` mesurera la sur-activation.
- [Analyse technique sans volume ni plus haut ni plus bas intraday : signaux plus pauvres] → la carte affiche « Expérimental ». Le volume est un hors périmètre assumé, à rouvrir si le rôle convainc.
- [Retirer `thesis_critique` change la sortie de Laya : un ancien libellé ne peut plus être choisi] → l'intention n'est jamais persistée. Les vues sauvegardées ne contiennent que des cartes, toujours valides.
- [`wants_peers` mal noté par Laya : pairs absents alors que l'utilisateur les voulait] → il peut les ajouter par une modification du canvas (« ajoute les pairs »), qui passe par le chemin `add_rows` existant.

## Migration Plan

Aucune donnée à migrer. Les vues sauvegardées restent lisibles grâce aux anciens types et agents conservés dans le schéma. Le retour arrière consiste à revenir au commit précédent.

## Open Questions

Aucune.
