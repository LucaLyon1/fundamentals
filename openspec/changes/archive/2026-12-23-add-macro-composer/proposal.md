# Proposal

## Why

Demande du structureur relayée le 2026-12-23 : construire sa propre vue macro, en langage naturel si possible. Le tableau de bord fixe (quatre cartes) ne montre pas l'inflation, les taux directeurs ou les matières premières, pourtant servis par l'API. Décision de l'utilisateur : garder le tableau de bord prédéfini et ajouter la composition.

## What Changes

- L'onglet Macro offre « Tableau de bord » (inchangé) et « Ma vue ».
- Ma vue part des cartes du tableau de bord ; l'utilisateur ajoute une carte du catalogue (toute série servie par l'API, et la courbe des taux) et retire chaque carte. Le mode et les cartes sont gardés dans le navigateur.
- Une phrase (« inflation et politique monétaire des deux côtés de l'Atlantique ») est traduite par l'IA (tier fast) en cartes du catalogue, douze au plus, qui remplacent la vue ; ce qui n'a pas de carte est dit « non couvert ».
- Nouvelle carte d'économie (dernière publication, période, historique, écart à la précédente), pour les séries d'économie.
- Nouvel endpoint `POST /api/macro/view`.

## Hors périmètre

- Plusieurs vues nommées, l'ordre des cartes par glisser-déposer, la largeur des cartes.
- De nouvelles séries : la vue compose celles déjà servies.

## Capabilities

### New Capabilities

- `macro-composer` : vue macro composée à la main ou d'une phrase.

### Modified Capabilities

Aucune : le tableau de bord de `macro-dashboard` reste tel quel, affiché par défaut.

## Impact

- Backend : `macro_view.py`, route dans `main.py`, `tests/test_macro_view.py`.
- Frontend : `api.ts`, `MacroPage.tsx` (vue composée), `MacroTiles.tsx` (carte d'économie), `app.css`, `MacroComposer.test.tsx`.
- Docs : `DESIGN.md` (onglet Macro).
