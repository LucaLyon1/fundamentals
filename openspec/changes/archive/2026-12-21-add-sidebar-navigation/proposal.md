# Proposal

## Why

En observant le structureur utiliser l'application (2026-12-18), on l'a vu se tromper de navigation : dans l'onglet Structuration, la rangée des onglets et celle des sous-onglets (Produit, Diagnostic, Monte Carlo, Comparaison) sont empilées, horizontales et presque identiques. Il cliquait sur l'une en voulant l'autre. La navigation principale doit avoir une forme et une place que rien d'autre n'a : une barre latérale à gauche.

## What Changes

- Les sept onglets quittent la rangée horizontale et deviennent les entrées d'une **barre latérale** fixe à gauche, sur toute la hauteur de l'écran. Le nom de l'application passe en tête de la barre.
- Les entrées sont **groupées** selon ce dont elles dépendent :
  - « Indice » : Dashboard, Secteurs, Calendrier corporate, avec le nom de l'indice choisi dans le titre du groupe ;
  - « Tous marchés » : Screener, Macro, News ;
  - « Produits » : Structuration.
  L'ordre des onglets devient donc : Dashboard, Secteurs, Calendrier corporate, Screener, Macro, News, Structuration.
- La barre se **replie** en un rail d'icônes (bouton en pied de barre). Le choix est gardé dans le navigateur. Sous 1 100 px de large, elle est repliée par défaut.
- Chaque écran s'ouvre sur un **en-tête d'écran** : son nom en titre d'écran et une phrase qui dit à quoi il sert. Il remplace la rangée d'onglets, qui disait jusqu'ici où l'on se trouve.
- Dans Structuration, les sous-onglets restent horizontaux, sous l'en-tête d'écran. C'est désormais la seule navigation horizontale de l'application.
- Les URL, l'état conservé entre onglets, la barre supérieure (sélecteurs de marché et d'indice, fraîcheur des données) et la page d'une valeur ne changent pas.

## Hors périmètre

- Déplacer les sélecteurs de marché et d'indice dans la barre latérale : ils restent dans la barre supérieure, masqués sur les onglets globaux comme aujourd'hui.
- Les sous-onglets de Structuration dans la barre latérale (entrées imbriquées) : ils restent en haut du contenu, près de ce qu'ils changent.
- Un mode mobile (tiroir, menu « burger ») : l'application vise un poste de travail. Le rail replié sert d'écran étroit.
- Le retour du Terminal (en pause) : il n'a pas d'entrée.
- Les boutons d'action et les états vides : change `improve-ui-friendliness`.

## Capabilities

### New Capabilities

- `app-shell` : charpente commune à tous les écrans : barre latérale de navigation (groupes, entrée courante, repli) et en-tête d'écran.

### Modified Capabilities

- `index-tabs` :
  - « Onglets de l'écran d'un indice » : les onglets sont les entrées de la barre latérale, dans un nouvel ordre ;
  - « Ordre des zones » : la navigation n'est plus entre la synthèse et les filtres, et l'en-tête d'écran ouvre le contenu.
- `product-builder` : « Onglet Structuration », dont les sous-onglets sont posés sous l'en-tête d'écran.

## Impact

- Frontend :
  - nouveau composant de barre latérale à la place de `TabNav` ;
  - `App.tsx` : mise en page en deux colonnes, et l'en-tête d'écran de chaque onglet ;
  - `TopBar.tsx` : le nom de l'application passe dans la barre latérale ;
  - `router.ts` : ordre et groupes de `TABS` ;
  - `app.css` : la charpente ;
  - tests de navigation (`tabs.test.tsx`, `router.test.tsx`, `TopBar.test.tsx`).
- Nouvelle dépendance frontend : `lucide-react`, pour les icônes du rail (voir design).
- Docs : `DESIGN.md` (« Écran de référence » et « Onglets »).
- Aucun changement du backend ni de l'API.
