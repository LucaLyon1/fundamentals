# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Le Terminal est branché à l'interface en un seul endroit, `App.tsx` : `useTerminal`, le rendu de `TerminalPage`, la prop `terminal` de `TopBar` et les props facultatives `onAnalyzeInTerminal` (page d'une valeur, Screener, News) et `onInterpret` (Macro). Les composants n'affichent leur bouton que si la prop est fournie. La route et l'onglet vivent dans `router.ts` (`TABS`, `parseRoute`).

## Goals / Non-Goals

**Goals :**
- Retirer toute entrée vers le Terminal par une modification limitée à `router.ts` et `App.tsx`, plus les tests.
- Pouvoir réactiver le Terminal en annulant ce change, sans rien réécrire.

**Non-Goals :**
- Nettoyer le code mort du Terminal.

## Decisions

### 1. Mettre en sommeil plutôt que supprimer
Le code du Terminal (environ 4 500 lignes de backend, ses composants, ses tests, son jeu d'évaluation) reste en place. Le retirer coûterait autant que de le remettre, et le Terminal doit revenir.
Alternative écartée : un drapeau d'environnement qui masque l'onglet. Il garde deux chemins à tester pour un état qu'on ne veut pas proposer.

### 2. Débrancher dans `App.tsx`, pas dans les composants
On ne passe plus les props `onAnalyzeInTerminal`, `onInterpret` et `terminal`. Les composants restent capables de les recevoir. `useTerminal` n'est plus appelé, ce qui supprime aussi l'appel de statut `GET /api/terminal/status`.
Les props devenues inutilisées dans `MacroPage`, `NewsPage`, `ScreenerPage`, `StockPage` et `TopBar` sont conservées : les retirer serait un nettoyage hors sujet.

### 3. `/terminal` suit la règle des chemins inconnus
`parseRoute` ne connaît plus `/terminal`, qui retombe sur le Dashboard. Aucune redirection dédiée.

## Risks / Trade-offs

- [Code en sommeil qui dérive] → ses tests backend et de composants continuent de tourner dans la suite. S'ils cassent, on les répare ou on décide alors de supprimer.
- [Tests du Terminal qui passent par la route `/terminal`] → les adapter pour rendre `TerminalPage` directement, ou les retirer s'ils ne testent que la navigation.
