# Design

## Décisions

- **Mois en trois lettres, sans accent ni point** : jan, fev, mar, avr, mai, jun, jul, aou, sep, oct, nov, dec. On suit l'exemple de l'utilisateur (« dec »). Avec trois lettres fixes, toutes les dates d'une colonne ont la même largeur. « juin », « juil. » ou « déc. » casseraient cet alignement.
- **Jour sur deux chiffres** (« 03 fev 27 ») : en chiffres tabulaires, les dates d'une colonne s'alignent.
- **Un seul format partout** (tableau, barre supérieure, page d'une valeur, actualités) : seuls `formatDate` et `formatDateTime` changent, et tous leurs appelants suivent.
- **Tableaux à 13 px (cellules) et 11 px (en-têtes, micro)** : un cran sous le texte courant, qui reste à 14 et 12 px.
  - La hauteur des lignes reste à 56 px.
  - L'écart entre colonnes passe à 24 px.
  - Les pastilles du consensus sont dimensionnées en `em` et suivent la réduction.
- **DIV% sans couleur** : sa colonne n'a plus de `tone`. `yieldTone` et `YIELD_BANDS` ne servent plus et sont supprimés.
