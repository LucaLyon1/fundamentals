# Proposal

## Why

Les trois spécialistes du Terminal rendent du texte (une carte d'opinion chacun). Les cartes de données sont choisies par l'orchestrateur dans un catalogue fermé. Un spécialiste ne peut donc pas montrer sa propre construction : un DCF pour le Financial Analyst, un quadrant de rotation pour le Market Strategist, un graphique annoté pour le Technical Analyst. Les structureurs ont besoin de voir le raisonnement chiffré, pas seulement de le lire.

## What Changes

- **Visuels des spécialistes** : après son analyse, chaque spécialiste choisit ses visuels par sa propre décision System One (Laya ou Jev). Il en ajoute au plus 2 par tour au canvas, sous la forme d'une nouvelle carte `AgentVisualCard`.
- **Bibliothèque par spécialiste** : chaque spécialiste a une bibliothèque de modèles de visuels. Des modèles intégrés y sont fournis d'origine :
  - Financial Analyst : pont de valorisation DCF, sensibilité du DCF, projections de free cash flow ;
  - Market Strategist : quadrant croissance / valorisation, rotation sectorielle 1 mois / 3 mois, performance des marchés ;
  - Technical Analyst : cours avec moyennes mobiles et niveaux, RSI avec zones 30 / 70, écarts aux moyennes.
- **Grammaire visuelle déclarative** : un modèle est une spécification JSON validée strictement. Elle déclare un type de visuel (ligne, barres, nuage avec quadrants, cascade, carte de chaleur, tableau), les encodages et les jeux de données calculés en Python auxquels elle se lie. Elle ne contient ni code, ni HTML, ni donnée chiffrée, hors seuils et repères. Le frontend la rend avec ses propres composants, selon `DESIGN.md`.
- **Modèles créés à la volée** : si aucun modèle ne convient, le spécialiste en écrit un nouveau dans la grammaire, au plus un par tour. Le canvas montre une carte de chargement « Construction du visuel… » pendant sa construction. Le visuel arrive avec la pastille « Nouveau modèle » et un bouton « Garder dans la bibliothèque » : seuls les modèles gardés par l'utilisateur sont réutilisés. Un panneau « Bibliothèque des visuels » liste les modèles de chaque spécialiste et permet d'en retirer.
- **Modèles calculés en Python, DCF d'abord** : le Financial Analyst choisit et justifie ses hypothèses (croissance du chiffre d'affaires, marge de free cash flow, WACC, croissance terminale). Un outil déterministe calcule les projections, la valeur terminale, la valeur par action et la table de sensibilité. La carte sépare les hypothèses (opinion IA) des résultats (calcul).
- Nouvel événement SSE `visual_building`, et nouveaux endpoints de la bibliothèque.

**Hors périmètre** :
- du code ou du HTML généré par l'IA, sous quelque forme que ce soit ;
- des chiffres calculés par un LLM : tout nombre affiché vient d'un outil Python ;
- d'autres modèles calculés que le DCF (multiples cibles, somme des parties…) : les changes suivants les ajouteront à la même mécanique ;
- le DCF des valeurs financières (banques, assurances), où le free cash flow n'a pas de sens ;
- un DCF sur plus de 3 valeurs par tour ;
- le partage de bibliothèques entre utilisateurs (l'application n'a pas de comptes) ;
- l'édition manuelle d'un modèle.

## Capabilities

### New Capabilities
- `agent-visuals` : visuels des spécialistes. Couvre la grammaire visuelle et sa validation, les jeux de données liables, la bibliothèque (modèles intégrés, gardés, brouillons), le choix par System One, la création à la volée, l'approbation et la carte `AgentVisualCard`.
- `valuation-models` : modèles de valorisation calculés en Python à partir d'hypothèses choisies par un spécialiste, d'abord le DCF (bornes des hypothèses, calcul, sensibilité, devises).

### Modified Capabilities
- `ai-terminal` : le catalogue GenUI accueille `AgentVisualCard`, et le flux SSE émet `visual_building`.

## Impact

- **Backend** : nouveaux modules `visual_grammar.py` (schéma, validation, résolution des données), `visual_library.py` (bibliothèque SQLite et modèles intégrés) et `valuation.py` (DCF). Sont aussi modifiés `terminal_agents.py` (hypothèses DCF dans la sortie du Financial Analyst, sortie de construction d'un modèle), `terminal_service.py` (décision des visuels par spécialiste, construction, événements), `terminal_ui.py` (`AgentVisualCard`), `cache.py` (table `visual_templates`) et `main.py` (endpoints de la bibliothèque).
- **Frontend** : un rendu générique par type de visuel (SVG, sur les utilitaires de `chart.ts`), la carte de chargement, la pastille et le bouton d'approbation, et le panneau de la bibliothèque.
- **Coût et latence** : un appel System One de plus par spécialiste et par tour. Un appel au modèle de raisonnement de plus quand un modèle est créé, au plus un par tour. 3 appels Yahoo par valeur pour les états financiers d'un DCF, avec le cache à la demande existant.
- **Ordre** : ce change suppose `add-specialist-agents` archivé : il étend son registre et son catalogue.
