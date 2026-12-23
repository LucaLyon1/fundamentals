# Proposal

## Why

En observant le structureur (2026-12-18) dans le sous-onglet Monte Carlo, on l'a vu vouloir mettre les cartes du haut (coupon au pair, rappel anticipé, perte en capital…) en regard des paramètres du produit. Ces paramètres ne sont pas à l'écran : il faut revenir au sous-onglet Produit pour relire la barrière de protection derrière une perte de 18 %. Après un changement, rien ne dit non plus quel paramètre a bougé depuis la simulation.

## What Changes

- Le panneau des chiffres du Monte Carlo gagne, à droite des cartes, la liste des **paramètres simulés**. Ce sont ceux du produit au lancement de la simulation, avec les mêmes lignes et libellés que la Comparaison : sous-jacents, mécanisme, panier, maturité, observations, barrières, coupon saisi. Les lignes sans objet pour le mécanisme sont omises.
- Chaque carte **nomme dans sa note le paramètre qu'elle lit** :
  - Rappel anticipé : « barrière de rappel 100 % » ;
  - Perte en capital : « protection 60 % à maturité » (l'échéance du mécanisme, en clair, comme le Résultat) ;
  - Durée de vie espérée : « 17 mois, sur 36 au plus » ;
  - mesure au pair : la barrière de coupon et la fréquence pour un Phoenix, le plancher pour un capital protégé, le cap pour un discount.
- **Résultat périmé** : quand le produit a changé depuis la simulation, les paramètres qui diffèrent sont marqués, avec la valeur en cours à côté (« en cours : 65 % »). Le structureur voit ainsi ce qui rend le résultat périmé.

## Hors périmètre

- Modifier un paramètre depuis le Monte Carlo : on le change dans le sous-onglet Produit.
- Comparer deux simulations entre elles : c'est le rôle de la Comparaison, sur la simulation de référence.
- Les paramètres dans le rapport PDF : sa page de tête les donne déjà.
- Le même ajout dans le Diagnostic : à décider avec le structureur, s'il le demande aussi.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `product-monte-carlo` :
  - nouvelles exigences « Paramètres simulés » et « Paramètre de chaque indicateur » ;
  - « Résultat périmé » : les paramètres changés sont marqués.

## Impact

- Frontend :
  - `useProduct.ts` : `useMonteCarlo` garde l'état du produit au lancement, à côté de la clé ;
  - `ProductComparison.tsx` : ses lignes de paramètres sont exportées pour être réutilisées ;
  - `MonteCarloPanel.tsx` : liste des paramètres, notes des cartes, marques de péremption ;
  - `app.css` ;
  - nouveau test `MonteCarloPanel.test.tsx`.
- Docs : `DESIGN.md` (« Monte Carlo »).
- Aucun changement du backend ni de l'API : le résultat porte déjà les termes simulés, et le frontend garde l'état au lancement.
