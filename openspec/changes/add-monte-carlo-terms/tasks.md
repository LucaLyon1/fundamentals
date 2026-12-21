# Tasks

## 1. État simulé

- [ ] 1.1 Dans `useMonteCarlo` (`useProduct.ts`), garder l'état du produit (`ProductState`) au lancement à côté de la clé et du résultat, et l'exposer ; `useProduct.test.ts` : l'état exposé est celui du lancement, même après un changement du produit
- [ ] 1.2 Exporter les lignes de paramètres de `ProductComparison.tsx` (`PARAMETERS` et le filtre des lignes sans objet) sans en changer le rendu ; `ProductComparison.test.tsx` reste vert

## 2. Paramètres à l'écran

- [ ] 2.1 Dans `MonteCarloPanel.tsx`, afficher la liste des paramètres simulés à droite des cartes (une seule colonne sous 1 100 px) ; nouveau `MonteCarloPanel.test.tsx` : scénarios « Phoenix worst-of » et « Discount »
- [ ] 2.2 Notes des cartes : barrière de rappel, `maturityTerms` pour la perte en capital (en gardant la perte moyenne), « n mois, sur M au plus » pour la durée de vie, et selon la mesure au pair : barrière de coupon et fréquence, plancher ou cap ; tests « Notes d'un Phoenix » et « Perte moyenne gardée »
- [ ] 2.3 Résultat périmé : marquer chaque ligne dont la valeur diffère de celle du produit en cours, avec « en cours : … » ; test « Paramètre changé marqué » et « Barrière modifiée » toujours vert

## 3. Documentation et vérification

- [ ] 3.1 Mettre à jour DESIGN.md (« Monte Carlo ») : panneau des chiffres en deux colonnes (cartes 8/12, paramètres 4/12), paramètres en paires libellé Texte 2 / valeur Texte 1, ligne changée au rendu d'une valeur différente de la Comparaison (graisse 600, filet gauche de 2 px Texte 1) suivie de « en cours : … » en micro ambre. Mettre à jour aussi la ligne du change dans PLAN.md
- [ ] 3.2 Capture Chrome sans tête du Monte Carlo d'un Phoenix réel, à jour puis périmé ; lancer vitest, oxlint et `openspec validate add-monte-carlo-terms --strict`
