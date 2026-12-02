# Design

## Décisions

- **Le décompte suit l'étiquette de chaque valeur.** Une valeur compte si son `recommendationLabel` vaut `buy` ou `strong_buy`, c'est-à-dire si son score moyen Yahoo est inférieur à 2,5. Le compteur reprend ainsi les seuils de la colonne Consensus et du filtre Consensus.
- **Le dénominateur est le nombre de valeurs qui ont un consensus.** Une valeur sans analystes n'est ni à l'achat ni ailleurs : la compter ferait baisser la proportion sans raison. « sur N valeurs » reste donc vrai, comme dans les autres tuiles.
- **Un nouveau type `CountOut`**, de même forme que `MeanOut` (`value`, `count`), mais avec une `value` entière. Le frontend réutilise le type `Mean`, et la tuile n'a pas besoin de cas particulier.
- **Pas de couleur.** Un nombre de valeurs n'est ni favorable ni défavorable en soi : il reste en Texte 1, comme la volatilité.
- **Libellé « Au moins Buy »**, les mots de la demande. Il reprend le libellé anglais des crans du consensus.
