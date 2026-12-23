# Proposal

## Why

Demande du structureur relayée le 2026-12-23 : construire un panier sur un thème (tech, pétrole…). Aujourd'hui il doit connaître et chercher chaque ticker ; les suggestions partent d'un panier existant et visent la corrélation, pas le thème. Décision de l'utilisateur : texte libre et IA, le structureur ajoute les valeurs qu'il veut.

## What Changes

- Dans le panneau Sous-jacents, avant les suggestions, une zone « Panier thématique » toujours ouverte, disponible panier vide : un champ de texte libre et « Proposer ».
- L'IA (tier fast) reçoit le thème et l'univers de l'application (ticker, nom, secteur, marché) et rend au plus dix tickers, les plus emblématiques d'abord, chacun avec son lien au thème. Le backend écarte tout ticker hors univers et tout doublon.
- Une table liste les valeurs (Société, Secteur, Capitalisation, Lien avec le thème) avec « Ajouter » ; une valeur déjà au panier l'indique.
- Sans clé ou en échec, la zone le dit ; le reste du panneau ne change pas.
- Nouvel endpoint `POST /api/products/theme`.

## Hors périmètre

- Le secteur détaillé (industrie Yahoo) : absent du cache ; le nom et le secteur suffisent à l'IA pour les thèmes essayés.
- Les indices et les valeurs hors univers ; « Tout ajouter ».

## Capabilities

### New Capabilities

- `theme-basket` : valeurs de l'univers proposées pour un thème en texte libre.

### Modified Capabilities

Aucune.

## Impact

- Backend : `theme_basket.py`, route dans `main.py`, `tests/test_theme_basket.py`.
- Frontend : `api.ts`, `ThemeBasket.tsx` (dans `StructuringPage.tsx`), `app.css`, `ThemeBasket.test.tsx`.
- Docs : `DESIGN.md`.
