# Design

Rappel : les specs font foi sur tout autre document (ce design, DESIGN.md, PLAN.md, README).

## Context

- Le produit en cours est un `ProductState` (sous-jacents et brouillon du formulaire), conservé dans `localStorage` par `saveProduct` / `loadProduct` (`product.ts`), avec une validation de forme à la lecture.
- `useProductDiagnosis(state, config)` appelle `/api/products/diagnosis` avec annulation et empreinte (`productRequest`) ; la réponse porte `stats` (coupon au pair, valeur au coupon, rappel, perte, perte moyenne, durée de vie, part des coupons, observations).
- `ScheduleChart` dessine l'échéancier à partir des `observations` ; les sous-onglets sont déclarés dans `STRUCTURING_TABS` (`router.ts`).

## Goals / Non-Goals

**Goals:** aucune logique de calcul nouvelle ; une variante est un `ProductState` figé, et chaque colonne est un appel au diagnostic existant.

**Non-Goals:** pas de cache côté client des diagnostics de variantes au-delà de celui du backend (la simulation de référence y est déjà mémorisée).

## Decisions

**1. Stockage.** Clé `fundamentals.variants.v1` : liste de `{ letter: 'B' | 'C' | 'D', state: ProductState }`. La lecture valide chaque entrée avec la même validation que `loadProduct` (factorisée en `validProduct(raw)`) et ignore les entrées invalides. Alternative écartée : ranger les variantes dans le produit en cours (`fundamentals.product.v1`), qui lierait leur vie à « Nouveau produit ».

**2. État partagé.** Un hook `useVariants()` au niveau de `StructuringPage` (comme le produit en cours) : `variants`, `keep(state)`, `remove(letter)`. « Reprendre » appelle le `onReplace` existant du produit en cours (ou l'équivalent qui remplace sous-jacents et brouillon), puis `navigate('/structuration')`.

**3. Colonnes.** `ProductComparison` rend une colonne par produit ; chaque colonne est un composant qui appelle `useProductDiagnosis(state, config)`, ce qui respecte les règles des hooks pour un nombre variable de colonnes. Le tableau est un `<table>` : une ligne par paramètre ou résultat, une colonne par produit ; les échéanciers suivent, en grille d'autant de colonnes (`ScheduleChart` en largeur de colonne).

**4. Différences.** La valeur affichée de chaque paramètre est comparée en texte à celle de A ; une valeur différente prend la classe `is-different` (graisse et filet gauche en Texte 1) et un `aria-label` « différent du produit en cours ».

**5. Confirmation.** Après « Garder comme variante », une ligne d'état (`role="status"`) « Variante B gardée · Comparer », sur le modèle de la confirmation d'ajout d'une valeur.

## Risks / Trade-offs

- [Quatre diagnostics en parallèle à l'ouverture de la Comparaison, ~1,5 s chacun] → le backend mémorise la simulation de référence par produit ; les colonnes s'affichent chacune à son rythme, avec la même atténuation que le Diagnostic.
- [Variante dont un sous-jacent hors univers n'est plus en cache] → `/diagnosis` le récupère comme pour le produit en cours ; sinon la colonne donne la raison (spec).
- [Échéanciers de longueurs différentes] → chaque graphique a son axe ; on ne les superpose pas.

## Migration Plan

Ajout pur côté navigateur ; une nouvelle clé de stockage. Retour arrière : retirer le sous-onglet et le bouton ; la clé orpheline est sans effet.
