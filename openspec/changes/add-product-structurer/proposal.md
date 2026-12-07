# Proposal

## Why

Le Terminal sait composer et juger un panier de sous-jacents (`basket-analytics`) : historiques complets, volatilités, corrélations, drawdowns, verdict de fondamentaux, modification sur place. Il ne sait pas encore faire le métier de l'utilisateur, structureur en banque privée : transformer ce panier en **produit structuré** (mécanisme, barrières, coupon) et dire ce que vaut ce produit. Ce change ajoute cette dernière étape, en réutilisant le panier construit plutôt qu'en le refaisant.

## What Changes

- **Nouvelle intention `structuring`** dans le routage System One, distincte de `basket` : la demande porte sur le produit lui-même (mécanisme, barrières, coupon, maturité, probabilités). Le tour compose les sous-jacents exactement comme un panier construit (valeurs citées ou critères), ou retient une seule valeur pour un produit mono-sous-jacent.
- **Paramètres lus dans la demande** par le modèle léger. Ce que l'utilisateur ne précise pas prend une valeur de marché par défaut, propre au mécanisme, et la term sheet nomme ces valeurs par défaut.
- **Quatre mécanismes**, sur une valeur ou un panier (`worst_of`, `equally_weighted`, `best_of`) : Autocall Phoenix (coupon conditionnel, effet mémoire, barrière de rappel dégressive), Athena (coupon cumulé au rappel), Reverse convertible à barrière (BRC, barrière européenne ou américaine) et Note à capital protégé (plancher et participation).
- **Moteur quantitatif déterministe** (`backend/app/structurer.py`, numpy) : Monte Carlo neutre au risque corrélé (Cholesky, graine 42, 5 000 trajectoires) sur les volatilités 1 an, les corrélations et les dividendes du panier, et un taux sans risque lu dans le cache macro. Python calcule le **coupon au pair** (ou la participation de la note protégée), les probabilités de rappel par date, de coupon, de perte en capital et de franchissement de barrière, les quantiles du remboursement et cinq scénarios de stress.
- **Trois cartes** de faits : `TermSheetCard` (paramètres, coupon au pair, probabilités clés, échéancier des observations), `PayoffDiagramCard` (remboursement à maturité) et `ScenarioStressCard`. La carte « Panier » et le visuel « Corrélations du panier » existants complètent l'affichage : pas de nouvelle matrice de corrélation.
- **Nouveau spécialiste « Structureur »**, activé par l'intention `structuring` : il commente le produit (attrait, risques, cohérence avec le panier et le contexte) sans jamais produire de chiffre.
- **Ajustement sur place** : « baisse la barrière à 50 % » modifie la term sheet affichée, relance le moteur et remplace les trois cartes ; modifier le panier recalcule aussi le produit.
- **Avertissement** sur chaque carte : simulation indicative sur paramètres historiques, ni cotation d'émetteur ni conseil, hors marge, volatilité implicite, financement et ajustement quanto.

## Capabilities

### New Capabilities
- `product-structurer` : intention de structuration, paramètres et valeurs par défaut, mécanismes de paiement, données de marché, simulation, coupon au pair, cartes du produit, spécialiste Structureur, ajustement sur place.

### Modified Capabilities
- `terminal-specialists` : le registre compte quatre spécialistes ; le Structureur est activé par l'intention `structuring`, pas par son profil.

## Impact

- **Backend** :
  - nouveau module pur `backend/app/structurer.py` ;
  - `terminal_service.py` : intention `structuring`, paramètres du produit dans la lecture de la demande, simulation après la composition du panier, ajustement sur place ;
  - `terminal_tools.py` : données de marché du produit (niveau initial, volatilité, dividende, taux sans risque) ;
  - `terminal_agents.py` : spécialiste `structurer` ;
  - `terminal_ui.py` et `terminal_edit.py` : trois cartes, sélection, description du canvas ;
  - `evals/routing_structurer.jsonl` : demandes de structuration.
- **Frontend** : `terminalTypes.ts`, `components/terminal/ProductCards.tsx`, `GenUIRenderer.tsx`, `styles/app.css`.
- **Dépendances** : `numpy` déclaré dans `backend/pyproject.toml` (déjà installé avec pandas).

## Hors périmètre

- Sauvegarde dédiée, export PDF ou carnet de produits (les cartes restent dans les vues sauvegardées comme les autres).
- Pricing de salle de marché : surface de volatilité implicite, courbe zéro-coupon, repo, marge distributeur, ajustement quanto, période de non-rappel.
- Exécution, cotation auprès d'émetteurs, documents réglementaires (PRIIPs, KID).
- Sous-jacents hors de l'univers suivi.
