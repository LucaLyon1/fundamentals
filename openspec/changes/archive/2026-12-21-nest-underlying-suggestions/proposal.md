# Proposal

## Why

En observant le structureur (2026-12-18), on l'a vu confondre les suggestions avec ses sous-jacents. Dans le sous-onglet Produit, « Suggestions » est un panneau du même niveau que « Sous-jacents », juste dessous, avec le même titre de section et le même tableau dense. Rien ne dit que ces valeurs ne sont pas dans le produit. Les suggestions doivent se lire comme une aide rattachée aux sous-jacents, pas comme une seconde liste.

## What Changes

- Les suggestions quittent leur panneau et deviennent une **zone du panneau Sous-jacents**, sous le tableau des sous-jacents, séparée de lui par une marge de section et son cadre en tirets. Elles sont titrées en libellé de groupe, « Suggestions pour ce panier », et non en titre de section.
- La zone a un **fond en retrait** (Fond, et non Panneau) et un cadre en tirets, pour qu'on ne prenne pas ses lignes pour des sous-jacents.
- Elle est **repliée par défaut** : une ligne « Suggestions pour ce panier · Afficher ». Repliée, elle ne calcule rien. Le choix ouvert / replié est gardé dans le navigateur.
- Chaque ligne de suggestion **commence par son bouton « Ajouter »**, au lieu de le porter en dernière colonne.
- Après un ajout, la nouvelle ligne du tableau des sous-jacents est **mise en évidence** deux secondes, pour montrer où la valeur est allée.
- Le contenu des suggestions ne change pas : tri, filtres, mesures, « Coupon si ajoutée », trois par trois, endpoint.

## Hors périmètre

- Des suggestions ailleurs que dans le sous-onglet Produit (Diagnostic, page d'une valeur).
- Un changement du calcul, du tri ou des filtres des suggestions (`underlying-suggestions`, inchangé sur ces points).
- Les autres panneaux du sous-onglet Produit (Mécanisme, Résultat), sauf l'état vide des sous-jacents, traité par `improve-ui-friendliness`.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `underlying-suggestions` :
  - « Panneau des suggestions » : zone du panneau Sous-jacents, repliée par défaut ;
  - « Ajouter une suggestion » : la ligne ajoutée est mise en évidence ;
  - nouvelle exigence « Suggestions repliées ».

## Impact

- Frontend :
  - `ProductSuggestions.tsx` : rendu en zone repliable, sans appel tant qu'elle est repliée, « Ajouter » en première colonne ;
  - `StructuringPage.tsx` : la zone rendue dans le panneau Sous-jacents, et la mise en évidence de la ligne ajoutée ;
  - `app.css` ;
  - tests `ProductSuggestions.test.tsx` et `StructuringPage.test.tsx`.
- Docs : `DESIGN.md` (« Suggestions »).
- Aucun changement du backend ni de l'API.
