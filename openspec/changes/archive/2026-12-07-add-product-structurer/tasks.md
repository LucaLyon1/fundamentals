# Tasks

## 1. Moteur quantitatif

- [x] 1.1 Déclarer `numpy` dans `backend/pyproject.toml`.
- [x] 1.2 Créer `backend/app/structurer.py` : paramètres et valeurs par défaut par mécanisme, échéancier, paiements des quatre mécanismes et des quatre modes de panier, réparation de la matrice de corrélation, simulation pas à pas (graine 42, 5 000 trajectoires, sous-pas hebdomadaires pour une barrière américaine), coupon au pair linéaire, indicateurs, payoff à maturité et cinq scénarios de stress.
- [x] 1.3 Tests de `structurer.py` : reproductibilité, paiements aux bornes (rappel, coupon, protection), effet mémoire, dégressivité, barrière américaine, coupon au pair (valeur à 100 % au coupon trouvé), participation de la note, choc initial plus risqué que le central, somme des probabilités de rappel et de maturité à 100 %.

## 2. Terminal : outil, routage, cartes, spécialiste

- [x] 2.1 `terminal_tools.py` : données de marché d'un produit (niveau initial, volatilité 252 jours, dividende, corrélation du panier, taux sans risque selon la devise) et refus motivé quand une volatilité ou une corrélation manque.
- [x] 2.2 `terminal_ui.py` : `TermSheetCard`, `PayoffDiagramCard`, `ScenarioStressCard` (avertissement inclus), leur rôle pour Jev, sélection forcée pour `structuring` et term sheet en tête ; agent `structurer` accepté par `ThesisSynthesisCard`.
- [x] 2.3 `terminal_agents.py` : spécialiste `structurer` (identité, routine, faits, sortie), hors des questions `needs_*` de System One.
- [x] 2.4 `terminal_service.py` : intention `structuring`, `product_params` dans la lecture de la demande, composition du panier ou de la valeur seule, simulation, cartes du produit, Structureur et Financial Analyst toujours activés, pas de visuel pour le Structureur.
- [x] 2.5 `terminal_edit.py` et `terminal_service.py` : paramètres de la term sheet dans la description du canvas, modification `product`, recalcul et remplacement des trois cartes ; recalcul du produit quand son panier change.
- [x] 2.6 Tests `TestClient` (adaptateurs de test) : Phoenix worst-of sur trois valeurs citées, BRC sur une valeur, corrélation manquante, ajustement de la barrière, valeur remplacée dans le panier.
- [x] 2.7 Ajouter des demandes de structuration à `evals/routing_structurer.jsonl` (intention `structuring`), les demandes de panier restant `basket`.

## 3. Frontend

- [x] 3.1 `terminalTypes.ts` : les trois cartes du produit et l'agent `structurer`.
- [x] 3.2 `ProductCards.tsx` : term sheet (paramètres, valeurs par défaut, coupon au pair, indicateurs, échéancier), payoff à maturité en SVG (repères du nominal et des barrières, courbe « barrière touchée »), stress ; avertissement en Texte 3 ; enregistrement dans `GenUIRenderer.tsx`.
- [x] 3.3 Styles dans `app.css`, conformes à `DESIGN.md`.
- [x] 3.4 Tests Vitest des trois cartes et du badge du Structureur.

## 4. Documentation et validation

- [x] 4.1 Mettre à jour `PLAN.md` et `DESIGN.md`.
- [x] 4.2 Exécuter `openspec validate add-product-structurer --strict`, `pytest`, `npm run lint`, `npm test` et `npm run build`.
- [x] 4.3 Essai réel : un Phoenix worst-of sur trois valeurs, une BRC sur une valeur, puis un ajustement de barrière ; coupon au pair plausible face aux volatilités, cartes remplacées sur place.
