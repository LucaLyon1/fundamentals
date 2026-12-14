# Design

Rappel : les specs font foi sur tout autre document (ce design, DESIGN.md, PLAN.md, README).

## Context

- Le cache porte, pour les 542 valeurs de l'univers, une fiche (`stock_details`) avec `history` : environ 127 clôtures quotidiennes (6 mois). La cotation légère (`universe_quotes`) n'a pas d'historique ; l'historique long (`history_long:*`) n'existe que pour les valeurs déjà ouvertes ou mises dans un produit.
- `basket.py` fournit `log_returns` et `pair_correlation` (Pearson sur les rendements communs, `None` sous 60) ; `BasketData.stock_rows` donne les lignes fusionnées (PEG, potentiel, secteur, devise, nom).
- La ligne d'un sous-jacent (`Underlyings`) affiche déjà le PEG avec `pegTone` et le potentiel avec `upsideTone` ; `onAdd` ajoute une valeur au panier.

## Goals / Non-Goals

**Goals:** suggestions en moins d'une seconde, sans réseau ; coupon si ajoutée exactement égal à celui qu'affichera le produit une fois la valeur ajoutée.

**Non-Goals:** pas de nouvel historique dans la couche légère ; pas de calcul de coupon pour toutes les valeurs.

## Decisions

**1. Historiques des 6 mois.** Candidats et sous-jacents de l'univers : `stock_details.history` (lu en une fois par `read_all_details`). Sous-jacent hors univers : `long_series`, restreint aux 6 derniers mois. Rendements quotidiens (`log_returns(…, "daily")`), sans la méthode hebdomadaire du panier : sur 6 mois, une méthode hebdomadaire n'atteindrait pas 60 rendements. Limite connue : une paire Asie / Europe ou États-Unis est corrélée sur des clôtures non simultanées ; elle est signalée dans la note du panneau.

**2. Volatilité sur la durée du produit (décision du structureur, 2026-12-14).** Écart-type des rendements quotidiens sur une fenêtre égale à la maturité × √252, en %, libellé « Vol. n ans ». Les fiches de l'univers n'ont que 6 mois : il faut l'historique long de chaque candidat. **À trancher au moment de l'implémentation** : récupérer l'historique long de l'univers au compte-gouttes (couche approfondie, `deep-data-trickle`), une valeur à la fois, et marquer « — » tant qu'il manque. Sans cet historique, une valeur n'a pas de volatilité et passe en dernier au tri par volatilité.

**3. Endpoint.** `SuggestionsIn { tickers (1 à 9), sort: "correlation" | "vol" | "peg" | "upside" = "correlation", solid: bool = true }`. Le service lit les lignes et les fiches de l'univers, écarte les tickers du panier, calcule les mesures, filtre, trie (inconnu en dernier) et rend les dix premières. Coût : ~540 × n corrélations de 126 rendements, quelques dizaines de millisecondes.

**4. Coupon si ajoutée.** Le frontend appelle `/api/products/price` avec les tickers du panier puis la suggestion, et les mêmes paramètres : c'est le calcul que fera le produit une fois la valeur ajoutée (même graine, même historique long, récupéré à la demande pour la suggestion). L'écart se lit contre le coupon au pair en cours. Les résultats sont gardés par empreinte (`productRequest` + ticker) ; un changement du produit les rend caducs. Alternative écartée : calculer le coupon des dix suggestions côté serveur, qui coûterait dix historiques longs (appels Yahoo) et une dizaine de secondes à chaque changement du panier.

**5. Panneau.** Section `Suggestions` dans la colonne des sous-jacents, tableau dense au rendu du tableau des sous-jacents ; menu de tri et case « Fondamentaux solides » au-dessus ; boutons « Coupon si ajoutée » et « Ajouter » en fin de ligne. Requête relancée à chaque changement du panier, du tri ou du filtre, la précédente annulée ; ancien résultat atténué pendant le calcul.

## Risks / Trade-offs

- [Fiches de l'univers anciennes ou absentes pour une valeur] → la valeur sans historique est écartée (pas de corrélation) ; la date des données suit la provenance du cache.
- [Corrélation 6 mois instable] → c'est une aide au choix ; le produit, lui, est pricé sur 1 an une fois la valeur ajoutée.
- [« Coupon si ajoutée » d'une valeur dont l'historique long manque : un appel Yahoo] → un clic, une valeur à la fois, comme l'ajout par la recherche ; la ligne est en chargement pendant l'appel.

## Migration Plan

Ajout pur : un endpoint et un panneau. Retour arrière : les retirer.
