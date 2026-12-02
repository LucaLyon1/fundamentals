# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Ce change s'appuie directement sur le registre d'agents, le moteur de décision **Jev**, le cache à la demande (`on_demand_cache`) et le catalogue GenUI Option A définis dans `add-ai-terminal`. Il ajoute la dernière brique du projet : l'agent **Structureur (`ProductStructurerAgent`)** et son moteur quantitatif pur Python.

## Goals / Non-Goals

**Goals :**
- Traduire des objectifs d'investissement en produits structurés institutionnels réalistes (Phoenix, Athena, BRC, Note protégée) ancrés dans les données réelles de l'univers (volatilité, dividendes, corrélation).
- Garantir la reproductibilité exacte des simulations (graine fixe) et la transparence sur les limites du modèle historique.
- Représenter visuellement des mécanismes complexes (step-down, effet mémoire, worst-of, payoff à maturité) avec la sobriété de `DESIGN.md`.

**Non-Goals :**
- Modèle de pricing Black-Scholes local vol / Heston complet calibré sur une surface d'options cotées (données non disponibles gratuitement).
- Persistance en base d'un catalogue de produits structurés (`not saveable for now`).

## Decisions

### 1. Moteur quantitatif (`backend/app/structurer.py`)
- **Données d'entrée** : pour chaque sous-jacent, lecture des clôtures ajustées/closes sur `2y` (environ 500 séances) via `terminal_tools.get_extended_history(ticker, "2y")`, plus le rendement du dividende (`universe_quotes` / `snapshots`).
- **Alignement temporel** : intersection des dates communes aux sous-jacents du panier (critique pour des paniers transatlantiques US + Europe ou Asie à jours fériés différents). Minimum requis : 60 séances communes.
- **Calculs** :
  - Rendements log quotidiens $r_{i,t} = \ln(C_{i,t} / C_{i,t-1})$.
  - Vecteur de volatilité annualisée $\sigma_i = \text{std}(r_i) \times \sqrt{252}$.
  - Matrice de corrélation $R$ ($n \times n$) et décomposition de Cholesky $L$ ($L L^T = R$, avec régularisation diagonale minime si matrice quasi-singulière).
- **Simulation Monte Carlo corrélée (`seed=42`, `N=5000`)** :
  - Pas de temps aligné sur `observationFrequency` (ex. $\Delta t = 0,25$ an pour trimestriel) ; pour les barrières américaines, pas hebdomadaire ou journalier approché.
  - Dérive neutre/historique configurable : par défaut, simulation neutre simplifiée ($r_f - q_i - \frac{1}{2}\sigma_i^2$) en utilisant un taux sans risque issu du cache `macro_series` (`us2y` / `us5y` ou `ecb-deposit` selon la devise, repli 3,0 %).
  - Calcul vectorisé rapide via `numpy` (< 30 ms pour 5 000 trajectoires).
- **Justification du rôle de Claude vs Python** :
  - Claude (`ProductStructurerAgent`, niveau raisonnement) choisit les paramètres structurants (archétype, sélection de 2–4 sous-jacents cohérents avec le prompt, niveaux de barrière, fréquence, et explication des risques/mécanismes), puis appelle l'outil déterministe `simulate_structured_product(spec)`.
  - Si un coupon cible est demandé ou si les probabilités simulées montrent un déséquilibre manifeste (ex. risque de perte > 35 %), l'agent peut expliquer l'arbitrage risque/rendement dans `ThesisSynthesisCard` sans jamais modifier les chiffres issus de `simulate_structured_product`.

### 2. Représentation SVG `PayoffDiagramCard` (`DESIGN.md`)
- Courbe SVG épurée sur fond `#12161A` :
  - Axe X : performance du sous-jacent (ou *worst-of*) à maturité de `−80 %` à `+60 %`.
  - Axe Y : remboursement total en % du nominal (`0 %` à `160 %`).
  - Lignes de repère neutres en `#2F373F` (`100 %` nominal, barrière de protection ex. `60 %`, strike).
  - Courbe principale en `#E8EBEE` (Texte 1) ; zone sous la barrière de protection accentuée sobrement en `#F26B5E` (Baisse) et zone coupon/autocall en `#4CCB8A` (Hausse) pour une lecture immédiate du profil asymétrique.
  - Zéro surcharge décorative : valeurs clés en `tnum` au survol ou aux points d'inflexion.
