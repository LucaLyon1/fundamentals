# Spec Delta

## Purpose

Ajoute un agent **Product Structurer (Structureur)** à l'onglet Terminal (`add-ai-terminal`) pour concevoir des produits structurés complexes sur des valeurs ou paniers de l'univers (mécanismes d'autocall, barrières, coupons, échéanciers, critères d'exécution) avec simulation quantitative déterministe et visualisation GenUI typée.

## ADDED Requirements

### Requirement: Routage Jev et activation du Structureur
L'Orchestrator du Terminal (`add-ai-terminal`) SHALL intégrer le Structureur dans le passage parallèle Jev (`Noul` `needs_product_structurer` et option `product_structuring` dans le `Choice` d'intention), activable en parallèle avec `economist` et `analyst`.

#### Scenario: Activation du Structureur avec l'Economist
- **WHEN** l'utilisateur demande « Structure-moi un Phoenix Autocall défensif sur des valeurs tech US adapté à l'environnement de taux actuel »
- **THEN** Jev active `economist`, `analyst` et `product_structurer` en parallèle et classe l'intention en `product_structuring`

### Requirement: Modèle typé des sous-jacents et du panier
Le modèle `StructuredProductSpec` SHALL fixer `archetype` (`autocall_phoenix`, `athena`, `barrier_reverse_convertible`, `capital_protected_note`), `1` à `6` tickers de l'univers avec leur niveau initial $S_0$ vérifié, `basketMode` (`single`, `worst_of`, `equally_weighted`, `best_of`), `notionalCurrency`, et le drapeau `quanto`.

#### Scenario: Sous-jacent hors univers
- **WHEN** l'utilisateur demande un structuré incluant un ticker absent des 542 valeurs de l'univers
- **THEN** l'outil signale explicitement le ticker non couvert et propose des valeurs comparables de l'univers sans inventer de cotation

### Requirement: Mécanismes de barrières, coupons et critères d'exécution
`StructuredProductSpec` SHALL porter `maturityMonths` (`12` à `96`), `observationFrequency` (`monthly`, `quarterly`, `semi_annual`, `annual`), `autocallBarrierPct`, `autocallStepDownPct`, `couponRateAnnualPct`, `couponBarrierPct`, `memoryCoupon`, `unconditionalCoupon`, `protectionBarrierPct`, `barrierObservation` (`european_maturity`, `american_daily`), `capitalProtectionFloorPct`, `participationRatePct` et `executionCriteria`.

#### Scenario: Composition d'un Phoenix Autocall Worst-Of
- **WHEN** l'utilisateur demande un Phoenix Autocall trimestriel sur 3 ans sur un panier `worst-of` `ASML`, `SAP.DE`, `MC.PA` avec barrière de protection à 60 % et coupon mémoire
- **THEN** le Structureur produit un `StructuredProductSpec` complet avec `archetype = "autocall_phoenix"`, `basketMode = "worst_of"`, `observationFrequency = "quarterly"`, `memoryCoupon = true`, `protectionBarrierPct = 60.0` et les critères d'exécution associés

### Requirement: Matrice de corrélation et données historiques
À partir des historiques `2y` vérifiés (fetch à la demande si absent), `structurer.py` SHALL calculer les volatilités réalisées annualisées, le rendement de dividende et la matrice de corrélation historique des rendements log sur les séances communes. Si l'historique commun compte moins de 60 séances, le calcul SHALL être refusé avec un message explicite.

#### Scenario: Risque de corrélation sur Worst-Of
- **WHEN** deux valeurs d'un panier `worst-of` ont une corrélation historique faible (< `0,35`)
- **THEN** la `CorrelationMatrixCard` calcule la corrélation exacte et affiche un avertissement explicite sur l'augmentation du risque de perte en capital liée à la dispersion du panier

### Requirement: Simulation déterministe Monte Carlo et payoff
Avec une graine fixe (`seed=42`, `N = 5 000` trajectoires corrélées via Cholesky), `structurer.py` SHALL calculer les probabilités de rappel par date d'observation, le taux de coupons perçus, `knockInProbabilityPct`, les quantiles `P10`/`P50`/`P90` et la courbe déterministe du payoff à maturité de `−80 %` à `+60 %`.

#### Scenario: Reproductibilité des simulations
- **WHEN** `simulate_structured_product` est appelé deux fois avec les mêmes paramètres et le même cache historique
- **THEN** les probabilités simulées et les quantiles retournés sont strictement identiques

### Requirement: Avertissement de modélisation indicative
Chaque carte produite par le Structureur SHALL afficher un avertissement clair précisant que les probabilités et le profil de rendement sont des **simulations historiques indicatives**, ne constituant ni une cotation ferme d'émetteur ni un conseil d'investissement, et excluant la marge de structuration, la surface de volatilité implicite et les coûts de financement.

#### Scenario: Présence de la mention indicative
- **WHEN** une `TermSheetCard` ou une `ScenarioStressCard` est affichée dans le Terminal
- **THEN** la carte comporte un bandeau discret en Texte 3 rappelant le caractère indicatif de la simulation historique

### Requirement: Extension GenUI Option A pour la structuration
Le catalogue GenUI Option A SHALL ajouter cinq cartes typées validées par Pydantic et conformes à `DESIGN.md` : `TermSheetCard`, `ObservationScheduleCard`, `PayoffDiagramCard` (SVG Graphite), `CorrelationMatrixCard` et `ScenarioStressCard`.

#### Scenario: Rendu d'une structuration complète
- **WHEN** l'utilisateur demande la composition d'un produit structuré sur un panier d'actions
- **THEN** Jev sélectionne les cartes de structuration pertinentes (`TermSheetCard`, `PayoffDiagramCard`, `CorrelationMatrixCard`, `ObservationScheduleCard`, `ScenarioStressCard`) ainsi que la synthèse `ThesisSynthesisCard` du Structureur

### Requirement: Itération sans persistance dédiée
L'utilisateur SHALL pouvoir ajuster les paramètres d'un produit structuré par messages de suivi dans le Terminal (ex. modification d'une barrière, de la maturité, d'un sous-jacent ou du type de produit), déclenchant un recalcul déterministe complet. Aucune fonctionnalité de sauvegarde ou d'export dédié des fiches de produits structurés n'est fournie dans ce change.

#### Scenario: Ajustement d'une barrière par prompt
- **WHEN** l'utilisateur répond « Baisse la barrière de protection à 50 % et passe en coupon mensuel »
- **THEN** le Structureur met à jour `protectionBarrierPct = 50.0` et `observationFrequency = "monthly"`, relance le moteur déterministe, et remplace les cartes précédentes sur le canvas
