# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou `DESIGN.md`) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

- `useTerminal().submit(text)` envoie une demande avec le fil et le canvas ; c'est déjà le chemin des suggestions du canvas vide.
- Le chemin `structuring` (routage System One, lecture des paramètres et des tickers par le modèle léger, panier, simulation) traite des demandes comme « Structure-moi un Phoenix 3 ans worst-of sur ASML, SAP et LVMH ».
- Les deux tableaux visés partagent le composant `StockTable` de `cards.tsx`. `GenUIRenderer` rend l'enveloppe d'une carte (en-tête et actions) et son corps, et il rend aussi ce corps dans la modale « Agrandir ».

## Goals / Non-Goals

**Goals :** un geste depuis le tableau, sans nouveau chemin serveur, dont le résultat est identique à la même demande tapée.

**Non-Goals :** une API d'action structurée qui contournerait le routage.

## Decisions

### 1. Le menu envoie une demande en langage naturel
Le choix construit une phrase : « Structure-moi un Autocall Phoenix worst-of sur NKE, EL et PYPL ». Elle cite les tickers Yahoo, que la lecture reprend tels quels dans `include`.
- Ce qui joue pour ce choix : aucun code serveur, une demande lisible dans le fil et rejouable, l'ajustement suivant (« baisse la barrière à 50 % ») fonctionne comme d'habitude.
- *Alternative écartée* : un champ `action` dans `TerminalStreamRequest`, qui forcerait l'intention et les paramètres. C'est plus déterministe, mais ça crée un second chemin d'entrée à maintenir et à tester. Le risque de routage est couvert par le jeu d'évaluation (tâche 2.1). S'il se révèle réel, ce sera un change à part.
- Note : la phrase dit « sur un panier équipondéré » pour la note à capital protégé. Une participation au worst-of est atypique, alors que le défaut serait `worst_of`.

### 2. Sélection tenue par `GenUIRenderer`, menu dans l'en-tête
L'état de sélection vit dans `GenUIRenderer`, qui le partage entre le menu de l'en-tête et les cases du corps. `StockTable` reçoit une prop `selection` facultative : sans elle, comme dans la modale agrandie, il n'a pas de cases. Au moment de l'envoi, la sélection est filtrée sur les lignes présentes, dans l'ordre du tableau. Une valeur retirée entre-temps par une modification de la carte est donc ignorée.

### 3. Accès au Terminal par un contexte React
`TerminalPage` fournit `{ submit, running }` par un contexte (`TerminalActionsContext`). Sans fournisseur (tests de rendu, autres usages), ni cases ni menu ne s'affichent. On évite ainsi de faire descendre deux props à travers `TerminalCanvas` et `GenUIRenderer`.

### 4. Menu
Le menu réutilise `FilterMenu`, le motif « disclosure » existant (Échap, clic extérieur, focus rendu). Une règle CSS limitée à `.term-card-actions` lui donne la taille du bouton « Épingler ». Le panneau liste les quatre mécanismes, et, au-dessus, en micro, « N valeurs cochées · worst-of », « 1 valeur · produit mono-sous-jacent » ou la consigne de cocher. Après un choix, le menu se ferme et la sélection se vide.

## Risks / Trade-offs

- [System One route la demande vers `basket` à cause du tableau présent sur le canvas] → Lignes ajoutées au jeu d'évaluation avec un `DropScreenCard` sur le canvas. À vérifier lors de l'essai réel.
- [Un worst-of de 5 à 10 valeurs donne un coupon très élevé et peu réaliste] → Aucune case n'est cochée par défaut, c'est l'utilisateur qui choisit. La term sheet montre le risque.
