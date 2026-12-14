# Design

Rappel : les specs font foi sur tout autre document (ce design, DESIGN.md, PLAN.md, README).

## Context

- Le cache porte, pour les 542 valeurs de l'univers, une fiche (`stock_details`) avec `history` : environ 127 clôtures quotidiennes (6 mois). La cotation légère (`universe_quotes`) n'a pas d'historique ; l'historique long (`history_long:*`) n'existe que pour les valeurs déjà ouvertes ou mises dans un produit.
- `basket.py` fournit `log_returns` et `pair_correlation` (Pearson sur les rendements communs, `None` sous 60) ; `BasketData.stock_rows` donne les lignes fusionnées (PEG, potentiel, secteur, devise, nom).
- La ligne d'un sous-jacent (`Underlyings`) affiche déjà le PEG avec `pegTone` et le potentiel avec `upsideTone` ; `onAdd` ajoute une valeur au panier.

## Goals / Non-Goals

**Goals:** suggestions en une seconde environ une fois les historiques longs en cache (lecture des fiches : 0,4 s) ; coupon si ajoutée exactement égal à celui qu'affichera le produit une fois la valeur ajoutée.

**Non-Goals:** pas de nouvel historique dans la couche légère ; pas de calcul de coupon pour toutes les valeurs.

## Decisions

**1. Historiques des 6 mois, pour la présélection.** Candidats et sous-jacents de l'univers : `stock_details.history` (lu en une fois par `read_all_details`). Sous-jacent hors univers : `long_series`, restreint aux 6 derniers mois. Rendements quotidiens (`log_returns(…, "daily")`), sans la méthode hebdomadaire du panier : sur 6 mois, une méthode hebdomadaire n'atteindrait pas 60 rendements. Limite connue : une paire Asie / Europe ou États-Unis est corrélée sur des clôtures non simultanées ; elle est signalée dans la note du panneau.

**1 bis. Corrélation affichée sur 1 an (décision du structureur, 2026-12-14).** Sur 6 mois, Netflix ressortait à 0,59 avec Walt Disney, et le Diagnostic à 0,37 une fois ajoutée (1 an). Les neuf valeurs rendues sont donc recalculées comme le Diagnostic (`correlation_method` du panier avec la valeur, 252 rendements quotidiens ou 104 hebdomadaires communs, sur les 600 dernières clôtures de l'historique complet, déjà récupéré pour la volatilité), puis reclassées. Limite : la présélection reste sur 6 mois ; une valeur peut entrer parmi les neuf sur sa corrélation récente et afficher une corrélation sur 1 an plus éloignée du tri.

**2. Volatilité sur la durée du produit (décisions du structureur, 2026-12-14).** `realized_vol` sur les `round(maturité / 12 × 252)` derniers rendements quotidiens de l'historique long, en %, libellé « Vol. n ans ». Les fiches de l'univers n'ont que 6 mois : l'historique long (`ensure_long_history`, 24 h de cache) n'est récupéré **que pour les neuf valeurs rendues**, après tri et filtre, par quatre appels simultanés au plus. Premier affichage de quelques secondes, puis immédiat. Historique plus court que la maturité ou Yahoo en échec : « — ». Conséquence : la volatilité n'est pas un critère de tri (elle n'est pas connue de tout l'univers). Alternative écartée : récupérer l'historique long de tout l'univers au compte-gouttes (542 appels Yahoo de plus, 30 à 60 min de couverture).

**3. Endpoint.** `SuggestionsIn { tickers (1 à 9), maturityMonths, sort: "correlation" | "correlation_high" | "peg" | "upside" = "correlation", solid: bool = true, large: bool = true }`. « Grandes capitalisations » : `market_cap_eur` de la ligne × taux USD de l'univers (`read_fx`) ≥ 100 milliards. Neuf résultats, affichés trois par trois par le panneau (« Voir plus » sans nouvel appel). Le service lit les lignes et les fiches de l'univers, écarte les tickers du panier, calcule les mesures, filtre, trie (inconnu en dernier) et rend les neuf premières. Coût : ~540 × n corrélations de 126 rendements, quelques dizaines de millisecondes.

**4. Coupon si ajoutée.** Le frontend appelle `/api/products/price` avec les tickers du panier puis la suggestion, et les mêmes paramètres : c'est le calcul que fera le produit une fois la valeur ajoutée (même graine, même historique long, récupéré à la demande pour la suggestion). L'écart se lit contre le coupon au pair en cours. Les résultats sont gardés par empreinte (`productRequest` + ticker) ; un changement du produit les rend caducs. Alternative écartée : calculer le coupon des dix suggestions côté serveur, qui coûterait dix historiques longs (appels Yahoo) et une dizaine de secondes à chaque changement du panier.

**5. Panneau.** Section `Suggestions` dans la colonne des sous-jacents, tableau dense au rendu du tableau des sous-jacents ; menu de tri et case « Fondamentaux solides » au-dessus ; boutons « Coupon si ajoutée » et « Ajouter » en fin de ligne. Requête relancée à chaque changement du panier, du tri ou du filtre, la précédente annulée ; ancien résultat atténué pendant le calcul.

## Risks / Trade-offs

- [Fiches de l'univers anciennes ou absentes pour une valeur] → la valeur sans historique est écartée (pas de corrélation) ; la date des données suit la provenance du cache.
- [Corrélation 6 mois instable] → c'est une aide au choix ; le produit, lui, est pricé sur 1 an une fois la valeur ajoutée.
- [« Coupon si ajoutée » d'une valeur dont l'historique long manque : un appel Yahoo] → un clic, une valeur à la fois, comme l'ajout par la recherche ; la ligne est en chargement pendant l'appel.

## Migration Plan

Ajout pur : un endpoint et un panneau. Retour arrière : les retirer.
