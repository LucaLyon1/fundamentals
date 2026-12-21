# Tasks

## 1. Zone des suggestions

- [x] 1.1 Dans `ProductSuggestions.tsx`, rendre une zone (et non une `section.panel`) titrée en libellé de groupe « Suggestions pour ce panier », repliée par défaut avec « Afficher » / « Masquer », état gardé dans `localStorage` ; ne lancer `fetchSuggestions` que zone ouverte ; tests « Première ouverture du sous-onglet », « Ouverture », « Choix gardé » (aucun appel à `fetchSuggestions` tant qu'elle est repliée)
- [x] 1.2 Dans `StructuringPage.tsx`, rendre la zone à l'intérieur du panneau Sous-jacents, sous le tableau, après une marge de section (le cadre en tirets tient lieu de filet) ; test « Pas un second panneau » (un seul `section-title` « Sous-jacents » avant Mécanisme)
- [x] 1.3 Déplacer le bouton « Ajouter » en première colonne ; test « Bouton en tête de ligne » ; les tests existants de tri, « Voir plus » et « Coupon si ajoutée » restent verts

## 2. Mise en évidence de l'ajout

- [x] 2.1 Après un ajout depuis les suggestions, marquer la ligne ajoutée du tableau des sous-jacents pendant 2 s (classe retirée par minuterie, sans transition sous `prefers-reduced-motion`) ; test « Ajout » avec minuteries simulées

## 3. Documentation et vérification

- [x] 3.1 Mettre à jour DESIGN.md (« Suggestions ») : zone sur fond Fond avec un cadre en tirets Filet fort, coins à 4 px, 16 px de marge intérieure ; libellé de groupe ; ligne repliée en micro Texte 2 avec « Afficher » au rendu d'un lien ; mise en évidence de la ligne ajoutée sur fond Survol, avec un filet gauche de 2 px Texte 1. Mettre à jour aussi la ligne du change dans PLAN.md
- [x] 3.2 Captures Chrome sans tête du sous-onglet Produit, zone repliée puis ouverte, à 1 440 px ; lancer vitest, oxlint et `openspec validate nest-underlying-suggestions --strict`
