# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- La couche légère récupère déjà 2 ans de clôtures groupées pour tout l'univers (`fetch_sparks(range="2y")` dans `refresh.py`) et en tire `vol10`, `vol30`, `vol50`. Le pricing (`product-structurer`) utilise la volatilité 252 séances de l'historique complet.
- Les fiches d'un indice (`stock-snapshot`) ont un historique de 6 mois : elles ne peuvent pas calculer une volatilité 1 an elles-mêmes.
- L'état du produit vit dans `useProduct`, au niveau d'`App` (`add-product-builder`).
- Les passerelles vers le Terminal ont été retirées (`pause-terminal`) ; celles-ci les remplacent, vers l'onglet Structuration.

## Goals / Non-Goals

**Goals :**
- La même volatilité 1 an partout : tableaux, Screener, carte, produit.
- Passer de « je repère des valeurs » à « je price un produit dessus » en un clic, sans ressaisie.

**Non-Goals :**
- Persister la sélection dans le navigateur.
- Une bibliothèque de graphiques.

## Decisions

### 1. `vol252` calculée dans la couche légère, reprise par les fiches
- `universe.py` calcule `vol252` avec `realized_vol(values, 252)`, comme les autres fenêtres.
- Les lignes d'un indice la reprennent de la ligne de l'univers du même ticker, au moment de servir l'endpoint, comme d'autres champs déjà joints entre les deux couches.
- Pas de nouvel appel Yahoo.
- Alternative écartée : allonger l'historique des fiches à 1 an. Plus de données par appel unitaire, pour un chiffre que la couche légère a déjà.

### 2. Volatilité du tableau et volatilité du produit : même formule, sources voisines
- La couche légère calcule sur les clôtures groupées, le pricing sur l'historique complet récupéré à la demande. Les deux sont des clôtures Yahoo non ajustées ; un écart ne peut venir que d'un jour de décalage dans les données.
- Le sous-onglet Produit affiche la volatilité du pricing (décision 7 de `add-product-builder`). On n'essaie pas de forcer l'égalité.

### 3. Sélection : état local de chaque tableau, transmis par `useProduct`
- La sélection du Dashboard et celle du Screener sont deux états séparés, gardés en mémoire au niveau d'`App` comme les autres états conservés entre onglets.
- La sélection du Dashboard est vidée au changement d'indice.
- « Structurer » appelle `useProduct.replaceUnderlyings(tickers)` puis navigue vers `/structuration`. Le bouton retour revient à l'onglet d'origine sans annuler le remplacement.
- La page d'une valeur appelle `useProduct.addUnderlying(ticker)`.

### 4. Carte PEG × volatilité : points servis par le Screener
- `POST /api/screener` avec `view = "points"` renvoie toutes les valeurs retenues, réduites à quatre champs (542 au plus, quelques dizaines de Ko).
- La carte est tracée en SVG avec `chart.ts` : échelle linéaire de PEG de 0 à 4, volatilité de 0 au maximum arrondi à 10 points.
- Les points sont accessibles au clavier : tabulation sur les points dans l'ordre du PEG, ou liste équivalente pour les lecteurs d'écran.
- Repère horizontal : médiane des volatilités des points affichés, recalculée avec les critères.

### 5. Pourquoi le PEG et la volatilité 1 an
- Le structureur choisit ses sous-jacents « en fonction du risque et de la croissance ».
- La volatilité 1 an est la volatilité historique qui alimente le coupon dans notre pricing. Les desks pricent sur la volatilité implicite, que Yahoo ne fournit pas de manière exploitable (voir `add-product-builder`, décision 7).
- Le PEG rapporte la valorisation à la croissance.

La carte ne nomme pas de zone « idéale » : on la laisse lire au structureur. On ajoutera des repères nommés s'il le demande.

## Risks / Trade-offs

- [Le structureur pense à une autre volatilité (implicite, 3 mois)] → les colonnes 10, 30 et 50 jours restent, le critère `vol252` s'ajoute sans en retirer. Question à lui poser à l'essai réel.
- [PEG de Yahoo peu fiable ou absent sur certaines valeurs (Japon)] → les points sont écartés et comptés, le tableau affiche « — ».
- [Sélection perdue au rechargement] → assumé : la sélection est éphémère, le produit est conservé.
