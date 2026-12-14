# Proposal

## Why

Le coupon d'un worst-of dépend d'abord du choix des sous-jacents : volatilité de chacun et corrélation entre eux. Aujourd'hui le structureur cherche ses valeurs une à une par le champ de recherche, sans voir comment une valeur se comporte avec le panier déjà composé. Il lui faut des suggestions classées, avec leurs fondamentaux et l'effet de chacune sur le coupon.

## What Changes

- Dans le sous-onglet Produit, sous la liste des sous-jacents, un panneau **« Suggestions »** propose neuf valeurs de l'univers de l'application, affichées trois par trois (« Voir plus »), à ajouter au panier en cours.
- Chaque suggestion donne : nom, ticker, secteur, devise, **corrélation moyenne avec le panier**, **volatilité historique sur la durée du produit** (5 ans pour un produit de 5 ans), PEG (avec le cran de couleur du tableau des valeurs) et potentiel d'après les analystes.
- Tri au choix : corrélation la plus faible (par défaut), corrélation la plus élevée (un worst-of moins risqué), PEG le plus bas, potentiel le plus haut. La volatilité n'est récupérée que pour les neuf valeurs rendées (décision du 2026-12-14) : elle n'est pas un critère de tri. Un filtre **« Fondamentaux solides »** (actif par défaut) ne garde que les valeurs au PEG connu entre 0 et 2 et au potentiel positif ; un filtre **« Grandes capitalisations »** (actif par défaut, demandé par le structureur le 2026-12-14), que celles de plus de 100 milliards de dollars.
- Par suggestion, **« Coupon si ajoutée »** calcule le coupon au pair du produit avec cette valeur en plus, et son écart au coupon en cours ; **« Ajouter »** l'ajoute au panier comme le champ de recherche.
- Nouvel endpoint `POST /api/products/suggestions` : corrélations, tri et filtre sur le cache (historiques 6 mois de l'univers), puis historique long des neuf valeurs rendues, récupéré s'il manque ; le coupon si ajoutée reprend `/api/products/price`.

Hors périmètre :
- la volatilité implicite (aucune source fiable hors États-Unis) ; seule la volatilité historique est utilisée ;
- remplacer une valeur du panier par une suggestion (« swap ») ; seul l'ajout est proposé ;
- construire un panier complet à partir de critères ;
- des valeurs hors de l'univers de l'application ;
- d'autres filtres (secteur, devise, place) que « Fondamentaux solides » et « Grandes capitalisations ».

## Capabilities

### New Capabilities
- `underlying-suggestions`: suggestions de sous-jacents à ajouter au panier d'un produit, classées par corrélation, volatilité et fondamentaux, avec l'effet de chacune sur le coupon au pair.

### Modified Capabilities

## Impact

- Backend : un module de suggestions (corrélations et volatilités sur les historiques 6 mois du cache, `pair_correlation` de `basket.py`), `ProductService`, `main.py`, tests.
- Frontend : `api.ts`, un composant `ProductSuggestions.tsx` dans `StructuringPage.tsx`, `app.css`, tests.
- Docs : `DESIGN.md`, README backend, `PLAN.md`.
