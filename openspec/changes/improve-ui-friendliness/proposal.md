# Proposal

## Why

Après sa séance du 2026-12-18, le structureur a trouvé l'interface « pas très conviviale ». Il n'a pas désigné d'écran précis. En relisant l'interface à la lumière de ce qu'on l'a vu faire, trois causes ressortent, vérifiables dans le code :

1. **Les actions principales ressemblent à des filtres.** « Lancer la simulation », « Rapport » et « Structurer » ont le rendu d'un bouton de filtre *sélectionné* (`filter-trigger is-on`). Le bouton qui fait avancer le travail ressemble à une case déjà cochée.
2. **Le produit vide ne dit pas quoi faire.** Sans sous-jacent, le sous-onglet Produit affiche une phrase grise, « Ajoutez de 1 à 10 valeurs ». Le champ de recherche n'a pas le focus, et rien ne mène au Screener ou au Dashboard, où l'on choisit pourtant ses sous-jacents par PEG et volatilité.
3. **Les textes qui guident sont les plus petits et les plus pâles.** Aides de saisie, erreurs et notes sont en micro (11–12 px), souvent en Texte 3. C'est le texte qu'on lit quand on hésite.

Ces trois points sont des **hypothèses** : ils restent à confirmer avec le structureur (tâche 4.3). La navigation, autre cause de ses erreurs, est traitée par `add-sidebar-navigation`.

## What Changes

- **Action principale** : chaque écran a au plus une action principale, dans un rendu plein (fond Texte 1, texte Fond) que n'a aucun autre bouton :
  - « Rapport » dans le sous-onglet Produit ;
  - « Lancer la simulation » (ou « Relancer la simulation ») dans le Monte Carlo ;
  - « Structurer » dans la barre de sélection du Dashboard et du Screener ;
  - « Ajouter au produit » sur la page d'une valeur.
  Les boutons de filtre gardent leur rendu, et l'état sélectionné ne sert plus qu'aux choix.
- **Produit vide guidé** : sans sous-jacent, le panneau Sous-jacents propose trois chemins :
  - le champ de recherche, qui prend le focus ;
  - « Choisir dans le Screener », qui ouvre le Screener sur la carte PEG × Vol ;
  - « Choisir dans le Dashboard ».
  Chaque chemin est accompagné d'une phrase qui dit ce qu'on y trouve.
- **Textes de guidage lisibles** (DESIGN.md seulement) :
  - les aides de saisie, les erreurs et les notes d'explication passent du micro au texte de tableau (13 px), en Texte 2 ;
  - le micro reste pour les tickers, les dates et les sources.

## Hors périmètre

- La barre latérale et les en-têtes d'écran : `add-sidebar-navigation`, dont ce change dépend (capacité `app-shell`).
- Les suggestions : `nest-underlying-suggestions`.
- Un mode clair, une refonte des couleurs ou de la typographie : le thème Graphite et Archivo restent.
- Une visite guidée, des bulles d'aide au premier lancement, un glossaire : à envisager seulement si le structureur bute encore après ce change.
- Les écrans hors Structuration et passerelles (Macro, News, Calendrier), sauf la règle des textes de guidage, qui vaut partout.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `app-shell` (créée par `add-sidebar-navigation`) : nouvelle exigence « Action principale ».
- `product-builder` : nouvelle exigence « Produit vide guidé ».

## Impact

- Frontend :
  - nouvelle classe `.button-primary` dans `app.css` ;
  - `MonteCarloPanel.tsx`, `ProductReport.tsx`, `Selection.tsx` et `StockPage.tsx` passent leur action à cette classe ;
  - `StructuringPage.tsx` : l'état vide ;
  - `App.tsx` : ouvrir le Screener sur la carte ;
  - styles des aides et des erreurs ;
  - tests `StructuringPage.test.tsx`, `selection.test.tsx`, `StockPage.test.tsx`.
- Docs : `DESIGN.md` (nouvelle section « Boutons », rôles typographiques, « Structuration »).
- Aucun changement du backend ni de l'API.
