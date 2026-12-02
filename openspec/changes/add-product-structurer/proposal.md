# Proposal

## Why

L'onglet « Terminal » (`add-ai-terminal`) permet déjà d'analyser des valeurs, de lire le contexte macro et de critiquer une thèse de trading. La dernière étape du projet consiste à transformer ces convictions fondamentales en **produits structurés sur mesure** grâce à un agent **Product Structurer (Structureur)** capable de composer des paniers et des mécanismes de rendement/protection complets (Autocall Phoenix, Athena, Barrier Reverse Convertible, Note à capital protégé), avec critères d'exécution, barrières, coupons et simulation quantitative déterministe.

## What Changes

- **Nouvel agent spécialisé `Product Structurer` (« Structureur »)** branché dans le registre de l'Orchestrator du Terminal (`add-ai-terminal`) et routé par TypeSafe **Jev** (`needs_product_structurer`, intention `product_structuring`).
- **Composition de produits structurés multi-mécanismes** sur actions de l'univers (542 valeurs) ou paniers (`worst-of`, `équipondéré`, `best-of`) :
  - **Autocall Phoenix** (coupon conditionnel, option effet mémoire, barrière autocall fixe ou *step-down*, barrière de protection à maturité) ;
  - **Athena** (coupon capitalisé au rappel ou à maturité) ;
  - **Barrier Reverse Convertible (BRC)** (coupon inconditionnel, barrière de protection européenne ou américaine) ;
  - **Note à capital protégé / Participation** (plancher garanti + participation haussière).
- **Moteur quantitatif déterministe (`structurer.py`)** :
  - récupère à la demande les historiques étendus (`2y`/`5y`) des sous-jacents ;
  - calcule les volatilités réalisées, le rendement de dividende moyen, la **matrice de corrélation historique** et la dispersion ;
  - exécute une simulation Monte Carlo corrélée (graine fixe reproductible, factorisation de Cholesky) et des scénarios de stress pour estimer les probabilités de rappel anticipé, de versement de coupon et de franchissement de barrière de protection.
- **Extension du catalogue GenUI Option A** avec 5 cartes typées conformes à `DESIGN.md` : `TermSheetCard`, `ObservationScheduleCard`, `PayoffDiagramCard`, `CorrelationMatrixCard` et `ScenarioStressCard`.
- **Distinction stricte Modélisation vs Prix de marché** : chaque carte porte l'avertissement explicite que la simulation repose sur des paramètres historiques (hors marge banque, surface de volatilité implicite et coût exact de financement/repo).
- **Itération conversationnelle sans sauvegarde** : l'utilisateur peut ajuster les paramètres par prompt (*« passe la barrière à 55 % avec step-down »*), sans persistance dédiée des produits structurés dans ce change.

## Capabilities

### New Capabilities
- `product-structurer`: Agent Structureur, routage Jev dédié, schéma typé de term-sheet et mécanismes (Autocall Phoenix, Athena, BRC, Note protégée), moteur de corrélation et simulation déterministe Monte Carlo/stress, et 5 cartes GenUI typées conformes à `DESIGN.md`.

### Modified Capabilities
<!-- Note : l'extension s'intègre dans le registre d'agents et le catalogue GenUI définis par `add-ai-terminal`. Une fois `add-ai-terminal` archivé, le delta correspondant pourra être consolidé dans `ai-terminal` si souhaité. -->

## Impact

- **Backend** :
  - nouveau module pur `backend/app/structurer.py` (calculs matriciels/corrélations, simulateur Monte Carlo à graine fixe, profils de payoff à maturité, échéancier d'observation) ;
  - `backend/app/terminal_tools.py` : outil déterministe `simulate_structured_product` s'appuyant sur `on_demand_cache` (`2y`/`5y`) ;
  - `backend/app/terminal_agents.py` : ajout de `ProductStructurerAgent` (propose la structure, justifie les sous-jacents et les barrières selon la thèse fondamentale/macro/volatilité, jamais d'invention de chiffres) ;
  - `backend/app/terminal_ui.py` et `backend/app/terminal_service.py` : ajout des 5 schémas Pydantic de cartes au catalogue GenUI et au routeur/sélecteur Jev.
- **Frontend** :
  - `frontend/src/terminalTypes.ts` et `frontend/src/components/terminal/GenUIRenderer.tsx` : ajout des composants `TermSheetCard`, `ObservationScheduleCard`, `PayoffDiagramCard` (SVG Graphite), `CorrelationMatrixCard` et `ScenarioStressCard` ;
  - `frontend/src/styles/app.css` : styles Graphite associés.
- **Dépendances** : `numpy` dans `backend/pyproject.toml`.

## Hors périmètre

- **Sauvegarde, export PDF/Term-Sheet ou carnet de produits structurés** (non sauvegardable à ce stade ; les produits restent éphémères sur le canvas Terminal).
- **Pricing réel de salle de marché** (surfaces de volatilité implicite d'options cotées, courbes de taux zéro-coupon complètes, repo/emprunt de titres, marge distributeur).
- **Exécution, cotation RFQ auprès d'émetteurs ou conformité réglementaire PRIIPs / KID**.
- **Sous-jacents hors univers** (taux exotiques, crédit CDS, crypto ou actions absentes des 5 indices couverts).
