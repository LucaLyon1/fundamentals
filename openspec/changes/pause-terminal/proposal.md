# Proposal

## Why

Au premier entretien avec le structureur (11 décembre 2026), il est ressorti que le Terminal IA ne sert pas encore son travail : on le reprendra quand on connaîtra mieux le métier. Pour le moment, l'effort va à un onglet de structuration par formulaire (changes `add-product-builder` et suivants). On retire donc le Terminal de l'interface, sans supprimer son code, pour qu'il ne prenne ni place ni attention.

## What Changes

- **BREAKING (interface)** : l'onglet « Terminal » disparaît. L'écran compte six onglets : Dashboard, Screener, Secteurs, Calendrier corporate, Macro, News.
- L'adresse `/terminal` n'est plus une route : comme tout chemin inconnu, elle mène au Dashboard.
- Les passerelles vers le Terminal sont retirées :
  - « Analyser dans Terminal » sur la page d'une valeur ;
  - « Analyser la sélection dans Terminal » sur le Screener ;
  - « Interpréter le régime macro » sur Macro ;
  - « Analyze in Terminal » sur News.
- L'état des moteurs IA dans la barre supérieure disparaît avec l'onglet.
- Le backend du Terminal (`/api/terminal/*`), ses agents, ses tests et ses composants frontend restent dans le dépôt, en sommeil : rien dans l'interface ne les appelle.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `index-tabs` : six onglets au lieu de sept, plus d'URL `/terminal`, scénarios du Terminal retirés de l'ordre des zones et de l'état conservé.
- `index-navigation` : le Terminal n'est plus un onglet global ; l'exigence « État du Terminal dans la barre supérieure » est retirée.
- `ai-terminal` : nouvelle exigence « Terminal en pause » ; l'exigence « Passerelles inter-onglets vers Terminal » est retirée.
- `market-news` : les pastilles des valeurs touchées n'ont plus de bouton « Analyze in Terminal ».
- `macro-dashboard` : l'onglet Macro n'a plus le bouton « Interpréter le régime macro ».

## Impact

- **Frontend** :
  - `router.ts` : route et onglet `terminal` retirés ;
  - `App.tsx` : `useTerminal`, `TerminalPage` et les props `onAnalyzeInTerminal` / `onInterpret` ne sont plus branchés ; libellé de retour `/terminal` retiré ;
  - `TopBar.tsx` : prop `terminal` plus utilisée ;
  - tests : `router.test.tsx`, `tabs.test.tsx`, `TopBar.test.tsx`, `MacroPage.test.tsx`, `NewsPage.test.tsx` et ceux des passerelles.
- **Backend** : aucun changement. Les endpoints `/api/terminal/*` restent servis et testés.
- **Documentation** : `DESIGN.md` (onglets), nouvelle ligne dans `PLAN.md`.

## Hors périmètre

- Supprimer le code du Terminal (backend, agents, composants, tests, specs `ai-terminal`, `agent-visuals`, `terminal-specialists`, `basket-analytics`, `product-structurer`, `product-analytics`).
- Couper les endpoints `/api/terminal/*` ou la configuration des clients IA.
- Le nouvel onglet de structuration : change `add-product-builder`.
- Un interrupteur (variable d'environnement, réglage) pour réafficher le Terminal.
