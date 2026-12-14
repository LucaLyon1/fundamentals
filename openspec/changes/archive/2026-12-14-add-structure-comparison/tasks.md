# Tasks

## 1. Variantes

- [x] 1.1 `product.ts` : `validProduct` factorisée depuis `loadProduct`, `loadVariants` / `saveVariants` (clé `fundamentals.variants.v1`, entrée invalide ignorée), première lettre libre. Vérifié par des tests unitaires (aller-retour, entrée invalide ignorée, lettre libérée)
- [x] 1.2 `useVariants` au niveau de la page et bouton « Garder comme variante » dans le sous-onglet Produit : inactif (infobulle) si incalculable ou à trois variantes, confirmation « Variante B gardée · Comparer ». Vérifié par un test de composant (création, limite de trois, conservation au rechargement, « Nouveau produit » ne les retire pas)

## 2. Comparaison

- [x] 2.1 Sous-onglet « Comparaison » (`/structuration/comparaison`) dans `STRUCTURING_TABS`, état vide. Vérifié par `router.test.tsx` et un test du message sans variante
- [x] 2.2 `ProductComparison` : colonnes A puis variantes, paramètres avec valeurs différentes marquées, résultats de la simulation de référence, échéanciers, colonne incalculable avec sa raison. Vérifié par un test de composant (valeurs, marque de différence, colonne en erreur) et une capture
- [x] 2.3 « Reprendre » et « Retirer ». Vérifié par un test de composant (le formulaire porte les paramètres de B, la lettre B redevient libre)
- [x] 2.4 `DESIGN.md` (bouton, sous-onglet, tableau) et `PLAN.md`. Vérifier à la relecture
- [x] 2.5 Profils comparés : `ProfileCards` exportée du Diagnostic, une rangée de cartes par produit sous le tableau. Vérifié par le test de colonnes (verdicts A et B, rien pour la colonne incalculable) et une capture

## 3. Vérification d'ensemble

- [x] 3.1 `vitest`, `tsc -b`, `oxlint` ; `openspec validate add-structure-comparison --strict`
- [x] 3.2 Essai réel par le structureur : trois variantes d'un Phoenix, comparaison, reprise d'une variante

## Workflow follow-up

- Archiver le change une fois l'essai réel concluant.
