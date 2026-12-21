# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- Un sous-jacent hors univers suit déjà un chemin complet dans `product_service` :
  - `_profile` lit la fiche Yahoo (`download` → `normalize` → `build_snapshot`) et la garde 24 h sous `profile:<ticker>` ;
  - `ensure_long_history` lit l'historique complet ;
  - `market_of` déduit le marché du fuseau de la place, pour choisir la corrélation quotidienne ou hebdomadaire.
- Vérifié sur Yahoo le 2026-12-18, pour ^STOXX50E, ^GSPC et ^FCHI :
  - la fiche donne le nom, la devise et `exchangeTimezoneName` ; `normalize` réussit ;
  - les recommandations répondent 404 (bruit dans les logs, sans échec) ;
  - `dividendYield` est absent, donc le dividende vaut 0 ;
  - la recherche rend ces indices avec `quoteType = "INDEX"`, mais `normalize_search` ne garde que `EQUITY`.
- Le dividende entre dans le pricing par `BasketData.product_market`, qui lit `dividend_yield` sur les lignes de l'analyse du panier. Ces lignes viennent des lignes `ScreenerStock` passées à `build_basket` (`rows` pour l'univers, `extra_rows` hors univers).
- Toutes les requêtes du sous-onglet portent `{tickers, params}` : calcul, Diagnostic, sensibilité, Monte Carlo, rapport, Comparaison. Côté frontend, l'empreinte de la requête est `productRequest(state)` dans `product.ts`. La mémoire des simulations (`_memo`) est indexée sur les `MarketInputs`, qui contiennent les dividendes.

## Goals / Non-Goals

**Goals :**
- Réutiliser le chemin hors univers tel quel pour les indices : pas de nouvel appel Yahoo, pas de nouvelle source.
- Résoudre le dividende **une seule fois**, dans `_context`, pour que calcul, Diagnostic, sensibilité, Monte Carlo et rapport lisent le même chiffre.

**Non-Goals :**
- Distinguer un indice dans le Screener, les tableaux ou la page d'une valeur.
- Un modèle de dividendes discrets ou une courbe de dividendes : un rendement continu par sous-jacent, comme aujourd'hui.

## Decisions

### 1. Le type vient de `quoteType`, gardé avec la fiche
- `INFO_KEYS` lit `quoteType` en plus.
- `_profile` rend la ligne et le type (`index` si `quoteType == "INDEX"`, sinon `stock`). Il les garde sous une nouvelle clé de cache, `underlying:<ticker>` = `{row, kind}`. Les fiches déjà en cache sous `profile:` n'ont pas le type ; elles sont relues au premier appel.
- Une valeur de l'univers est toujours `stock`.
- Alternative écartée : reconnaître un indice à son « ^ ». Yahoo a des indices sans « ^ » (CAGOG.PA, vu dans la recherche « cac 40 »).
- Alternative écartée : un champ `kind` sur `ScreenerStock`. Il apparaîtrait, nul, dans toutes les réponses du Screener.

### 2. Recherche : `INDEX` accepté, type rendu, nouvelle clé de cache
- `normalize_search` garde `EQUITY` et `INDEX`, et ajoute `kind`.
- La clé passe de `search:` à `search:v2:`. Sinon, une recherche déjà en cache (24 h) rendrait encore la liste sans indices ni type.

### 3. Dividendes saisis dans `params`, et non à côté
- `ProductParams` gagne `dividends: dict[str, float] | None` (ticker → %, de 0 à 15).
- Placé dans `params`, le dividende saisi suit sans autre changement toutes les requêtes, l'empreinte `productRequest`, les variantes de la Comparaison et la mémoire des simulations.
- `resolve_terms` ignore déjà les champs absents des défauts du mécanisme : `dividends` n'entre pas dans `ProductTerms`. Un test le vérifie.
- `field_errors` borne chaque dividende saisi. L'erreur 422 a le champ `dividends.<ticker>`.
- Les tickers de `dividends` sont normalisés comme ceux de la requête (espaces retirés, majuscules). Un ticker absent des sous-jacents est ignoré.
- Alternative écartée : un champ `dividends` dans `ProductPriceIn`, à côté de `tickers`. Il faudrait le passer à la main dans les six appels d'`api.ts`, dans `useProduct` et dans les variantes.

### 4. Résolution du dividende dans `_context`, par copie des lignes
- Pour chaque ticker, `_context` calcule le dividende retenu et sa source : saisi, sinon constituants (indice de l'application), sinon Yahoo (action), sinon inconnu (0).
- Il remplace `dividend_yield` sur une copie (`model_copy`) des lignes `universe_rows` et `outside`, **avant** `build_basket`.
- L'analyse du panier, `product_market`, `basket_summary` et le rapport (`ctx.rows`) lisent alors tous le dividende retenu, sans changer leur code.
- `ProductUnderlyingOut` gagne `kind` et `dividend_source` (`yahoo`, `constituents`, `override`, `unknown`).
- Le frontend tire l'alerte « dividende inconnu » du résultat de `dividend_source == "unknown"` : pas de champ supplémentaire.

### 5. Estimation par les constituants
- `markets.Index` gagne `yahoo` : `^OEX`, `^NDX`, `^STOXX50E`, `^FTSE`, `^N225`.
- Le dividende estimé est la moyenne de `dividend_yield` (0 si absent), pondérée par `market_cap_eur` (constituant écarté s'il est nul), sur les lignes de l'univers des membres de l'indice (`universe.index_members`).
- Les membres sont lus en même temps que les sous-jacents (`stock_rows(tickers + membres)`), pour une seule lecture du cache.
- Pondérer en euros ne change rien à l'intérieur d'un indice : les poids sont relatifs.
- Une fonction pure `index_dividend(rows) -> float | None` porte le calcul et ses tests.
- Alternative écartée : une moyenne équipondérée. Pour le S&P 100 ou le Nasdaq 100, très concentrés, elle s'éloigne du rendement réel de l'indice. Le Nikkei 225, pondéré par les prix, reste approché par la capitalisation.

### 6. Diagnostic et rapport
- `BasketSummary` gagne `index_count`. Les secteurs excluent déjà les valeurs sans secteur, et un indice n'en a pas.
- La carte « Secteurs » du rapport et la section Panier ajoutent « · N indice(s) ».
- La fiche par actif du rapport et les lignes du Diagnostic passent PEG, note et potentiel quand `kind == "index"`.

### 7. Frontend
- `UnderlyingPick` gagne `kind?: 'stock' | 'index'` (repris de la recherche) et `dividendPct?: string`. Le texte est saisi comme les autres champs numériques, pour ne pas perdre une frappe partielle.
- `productRequest` ajoute `params.dividends` à partir des saisies valides. Une saisie invalide rend la requête nulle et s'affiche sous la cellule, comme un paramètre hors bornes.
- `validProduct` accepte ces champs facultatifs : un produit déjà stocké se relit sans changement de `STORAGE_KEY`.
- La cellule du dividende devient un champ compact, prérempli en grisé de l'estimation, avec la source en micro-texte dessous. Le reste du style suit `DESIGN.md`.

## Risks / Trade-offs

- [S&P 100 ≠ S&P 500 : ^GSPC n'est pas estimé] → il est « Inconnu », avec l'alerte, et le structureur saisit son chiffre. On n'emprunte pas le dividende du S&P 100 : ce serait une approximation cachée.
- [Rendement trailing des constituants ≠ dividende implicite du marché] → le champ de saisie existe pour cela, et la source « Constituants » est affichée partout, rapport compris.
- [Indice coté dans une autre devise que le produit] → déjà vrai pour les actions : le taux suit la devise du premier sous-jacent, sans quanto. L'avertissement du produit le dit déjà.
- [Recommandations Yahoo en 404 pour chaque indice] → `download` les traite déjà comme absentes ; seul du bruit de log, et une fois par 24 h et par indice.
- [Cache : nouvelles clés `underlying:` et `search:v2:`] → les anciennes entrées expirent seules ; pas de migration.

## Migration Plan

Aucune migration de données. Le stockage du produit dans le navigateur reste compatible : les champs nouveaux sont facultatifs. Retour arrière : revenir au commit précédent ; les nouvelles clés de cache sont alors ignorées.
