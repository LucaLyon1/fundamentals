# Tasks

## 1. Backend : Moteur quantitatif de structuration

- [ ] 1.1 Ajouter `numpy` dans `backend/pyproject.toml` (vérifier compatibilité Python 3.12 dans `.venv`).
- [ ] 1.2 Créer `backend/app/structurer.py` définissant `StructuredProductSpec` (Phoenix, Athena, BRC, Note protégée ; `worst_of` / `equally_weighted` / `best_of`), l'alignement de dates multi-marchés, le calcul de la matrice de corrélation et volatilités, la courbe de payoff déterministe à maturité, les 4 scénarios de stress et le simulateur Monte Carlo corrélé (Cholesky, graine fixe `42`).
- [ ] 1.3 Écrire des tests unitaires exhaustifs sur `structurer.py` : reproductibilité avec graine fixe, vérification des payoffs aux bornes (au-dessus d'autocall, entre protection et coupon, sous barrière de protection), effet mémoire, step-down, corrélation faible en *worst-of*, et erreur propre si < 60 séances communes.

## 2. Backend : Outil déterministe, Agent Structureur & GenUI

- [ ] 2.1 Ajouter `simulate_structured_product` dans `backend/app/terminal_tools.py` (récupération `2y` à la demande via `on_demand_cache`, taux sans risque depuis `macro_series`, validation des tickers dans l'univers).
- [ ] 2.2 Étendre `backend/app/terminal_ui.py` avec les 5 modèles Pydantic (`TermSheetCard`, `ObservationScheduleCard`, `PayoffDiagramCard`, `CorrelationMatrixCard`, `ScenarioStressCard`), mention indicative obligatoire et sélecteur Jev associé.
- [ ] 2.3 Ajouter `ProductStructurerAgent` dans `backend/app/terminal_agents.py` et étendre le routeur Jev dans `terminal_service.py` (`needs_product_structurer`, intention `product_structuring`).
- [ ] 2.4 Ajouter des tests `TestClient` (avec adaptateurs mock/replay) couvrant une demande de Phoenix Autocall Worst-Of et un tour de suivi modifiant une barrière.

## 3. Frontend : Cartes GenUI de structuration

- [ ] 3.1 Étendre `frontend/src/terminalTypes.ts` avec les 5 nouveaux types de cartes du Structureur.
- [ ] 3.2 Implémenter `TermSheetCard.tsx`, `ObservationScheduleCard.tsx`, `PayoffDiagramCard.tsx` (SVG Graphite), `CorrelationMatrixCard.tsx` et `ScenarioStressCard.tsx` dans `frontend/src/components/terminal/`, et les enregistrer dans `GenUIRenderer.tsx`.
- [ ] 3.3 Ajouter les styles associés dans `frontend/src/styles/app.css` (conformes à `DESIGN.md`, `tnum`, bandeau indicatif en Texte 3).
- [ ] 3.4 Écrire les tests Vitest de rendu et d'accessibilité sur les 5 nouvelles cartes.

## 4. Documentation & Validation

- [ ] 4.1 Mettre à jour `PLAN.md` et `DESIGN.md` (composants de structuration et graphique payoff).
- [ ] 4.2 Exécuter `openspec validate add-product-structurer --strict`, `pytest` et la suite front complète (`npm run lint`, `npm test`, `npm run build`).
