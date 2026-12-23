# Design

## Decisions

### 1. L'univers entier dans le prompt

Les 542 actions tiennent en une ligne chacune (ticker, nom, secteur, marché), soit environ 15 000 jetons : l'IA choisit dans la liste plutôt que d'après sa mémoire, et le backend n'a qu'à vérifier les tickers. Alternative écartée : laisser l'IA nommer des sociétés puis les rechercher ; tickers ambigus et valeurs hors univers sans données en cache.

### 2. Vérification, pas de filtre de taille

Un ticker hors univers ou en double est écarté en silence ; la liste garde l'ordre de l'IA, dix au plus. Aucun filtre de capitalisation ou de fondamentaux : le thème prime, et la capitalisation affichée laisse le structureur juger.

### 3. Prompt contre le remplissage

Essai du 2026-12-23 : sur « luxe européen », l'IA complétait la liste jusqu'à dix avec une valeur qu'elle disait elle-même hors thème. Le prompt demande peu de valeurs justes plutôt que dix approximatives ; le lien avec le thème, affiché, rend visible une valeur périphérique.
