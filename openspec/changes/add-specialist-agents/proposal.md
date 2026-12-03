# Proposal

## Why

Les trois agents du Terminal (Analyst, Economist, Trader Mentor) ne correspondent pas à la façon de travailler d'un structureur. Il raisonne en trois angles : la vue de marché descendante, la qualité financière des sociétés et la lecture du graphique. Par ailleurs, une demande de « 5 valeurs » affiche jusqu'à 12 lignes et ajoute des pairs non demandés, ce qui encombre le canvas.

## What Changes

- **BREAKING : nouveaux agents.** Trois spécialistes remplacent l'Analyst, l'Economist et le Trader Mentor. Chacun a une identité, un profil de routage lu par Laya, une routine fixe d'analyse et une sortie structurée :
  - **Market Strategist** : vue descendante (régime macro, appétit pour le risque, rotation entre régions et secteurs, effet sur les valeurs étudiées) ;
  - **Financial Analyst** : valorisation face aux pairs, croissance, rentabilité, bilan, free cash flow, consensus, catalyseurs, et sélection du panier du screening des baisses ;
  - **Technical Analyst** : tendance, moyennes mobiles, RSI, MACD, supports et résistances, position dans les plus hauts et plus bas, à partir des seules clôtures quotidiennes. Ce rôle est expérimental.
- **Le Trader Mentor est retiré.** L'intention `thesis_critique` disparaît : une idée de trade est analysée par les spécialistes utiles. La `MentorCritiqueCard` reste lisible dans les vues sauvegardées mais n'est plus produite.
- **Nouvelles cartes de faits** : `MarketBreadthCard` (performances, part des valeurs au-dessus de leur moyenne 200 jours, P/E et volatilité médians par marché et par secteur) et `TechnicalSnapshotCard` (indicateurs techniques par valeur).
- **Une carte d'opinion par spécialiste** : la `ThesisSynthesisCard` couvre les trois spécialistes et porte des rubriques propres à chacun (régime et inclinaisons, valorisation et catalyseurs, tendance et niveaux).
- **Nouvelle intention `technical_analysis`**, pour une demande de lecture du graphique.
- **Tableaux limités aux valeurs demandées** :
  - le screening des baisses lit le nombre de valeurs demandé (5 par défaut) ;
  - le Financial Analyst en retient exactement ce nombre, et la carte n'affiche que ces valeurs, avec en tête « 5 retenues sur 82 candidates » ;
  - un tableau de fondamentaux ne montre que les valeurs demandées. Les pairs n'apparaissent que si la demande les réclame.

## Capabilities

### New Capabilities
- `terminal-specialists` : identité, profil de routage, routine et sortie des trois spécialistes, faits dédiés (largeur de marché, indicateurs techniques) et cartes `MarketBreadthCard` et `TechnicalSnapshotCard`.

### Modified Capabilities
- `ai-terminal` :
  - configuration (niveaux de modèle des spécialistes) ;
  - routage (agents, intentions `technical_analysis` et retrait de `thesis_critique`, besoin de pairs) ;
  - ancrage Faits / Opinion (noms des badges) ;
  - détection et screening des baisses (nombre demandé, sélection par le Financial Analyst, lignes affichées) ;
  - catalogue GenUI (deux cartes, `MentorCritiqueCard` conservée pour les vues sauvegardées) ;
  - nouvelle exigence : tableaux limités aux valeurs demandées.

## Impact

- **Backend** :
  - `terminal_agents.py` : nouveau registre, identités, routines, sorties ;
  - `terminal_tools.py` : agrégats de largeur de marché sur l'univers en cache, indicateurs techniques sur l'historique 2 ans ;
  - nouveau module pur `technicals.py` ;
  - `terminal_service.py` : routage, intentions, nombre de valeurs du screening, pairs à la demande, cartes candidates ;
  - `terminal_ui.py` : deux cartes, rubriques de la `ThesisSynthesisCard`.
- **Frontend** :
  - `terminalTypes.ts`, `terminalLabels.ts` (libellés des agents) ;
  - `GenUIRenderer.tsx`, `cards.tsx` (deux cartes, rubriques) ;
  - styles dans `app.css`.
- **Documentation** : `DESIGN.md` (badges, carte de screening), `PLAN.md`, `backend/README.md`, et le paragraphe Purpose de la spec principale `ai-terminal`, qui nomme les anciens agents.
- **`add-basket-analytics`** (non commencé) : il est rebasé sur ce change, qui doit être implémenté et archivé avant lui. Ses blocs MODIFIED `ai-terminal` et son commentaire de panier reprennent les nouveaux agents.

## Hors périmètre

- Volume, plus hauts et plus bas intraday : le Technical Analyst ne lit que les clôtures quotidiennes. Pas d'ATR, d'OBV ni de VWAP.
- Figures chartistes (épaule-tête-épaule, triangles), Fibonacci, données intraday.
- Ajout ou configuration d'agents depuis l'interface.
- Critique comportementale d'une idée de trade (rôle de l'ancien Trader Mentor).
- Signaux d'achat ou de vente : les spécialistes donnent une lecture, jamais un ordre.
