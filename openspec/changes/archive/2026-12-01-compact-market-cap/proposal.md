# Proposal

## Why

La colonne Cap. affiche aujourd'hui le nombre seul, en milliards, avec l'unité dans l'en-tête (« Cap. Md$ »). C'est la règle n° 2 des tableaux de DESIGN.md. Cela donne des nombres longs et difficiles à comparer d'un coup d'œil : « 5 167,4 » à côté de « 8,4 ». Une valeur cotée dans une autre devise que celle de l'indice porte en plus un code (« USD »). L'utilisateur demande une information plus condensée et plus lisible : l'unité et la devise sur chaque ligne, et moins de chiffres.

## What Changes

- **Capitalisation compacte dans chaque cellule** : 3 chiffres significatifs au plus, sans zéro final inutile, suivis de l'unité et du symbole de la devise.
  - Les unités sont M (millions), Md (milliards) et T (milliers de milliards).
  - Exemples : « 5,17 T$ », « 843 Md$ », « 84,3 Md€ », « 8,4 Md£ », « 950 M¥ ».
- **Devise de la valeur dans la cellule** :
  - le symbole de sa propre devise ($, €, £, ¥), pence ramenés aux livres ;
  - le code ISO pour une autre devise.

  Les valeurs cotées dans une autre devise que celle de l'indice n'ont donc plus besoin d'un traitement d'exception pour la capitalisation.
- **En-tête « Cap. »**, sans unité. Son infobulle explique les unités et rappelle l'absence de conversion.
- **Tri inchangé** : il porte toujours sur la valeur numérique.
- **Tableaux concernés** :
  - le Dashboard ;
  - le Calendrier corporate, qui reprend le rendu du Dashboard ;
  - le futur Screener, avec « 1,21 T€ » : le symbole € dans chaque cellule répond à l'exigence d'indiquer toujours l'euro.
- **DESIGN.md** : la règle n° 2 gagne une exception pour la capitalisation, et la règle n° 6 (précision fixe par colonne) une autre, pour son format compact.
- **Change `add-stock-screener`, non encore implémenté** : il est aligné. L'en-tête devient « Cap. », les cellules sont au format compact en euros, et la saisie affiche sa lecture au même format (« = 1,2 T€ »).

## Capabilities

### New Capabilities
- Aucune.

### Modified Capabilities
- `screener-table` :
  - nouvelle exigence « Capitalisation compacte » ;
  - « Format des nombres » : la capitalisation sort de la précision fixe à 1 décimale ;
  - « Unités dans l'en-tête » : l'en-tête Cap. n'a plus d'unité ;
  - « Devise dans la cellule pour les exceptions » : la capitalisation n'est plus concernée.

## Impact

- **Frontend** :
  - `format.ts` : nouvelle fonction `formatCap` ;
  - `columns.tsx` : rendu et en-tête de Cap. ;
  - `help.ts` : infobulle de Cap. ;
  - `app.css` : unité en Texte 2 ;
  - tests.
- **Documentation** : DESIGN.md (règles des tableaux, tableau des familles) ; le change `add-stock-screener` (spec, design, tâches), déjà aligné.
- **Backend** : aucun changement. Les montants restent bruts dans l'API.

## Hors périmètre

- La page d'une valeur, qui garde « 100,0 Md USD » : elle présente ses montants avec le code de devise, comme ses données approfondies (« 478,8 Md USD »). On pourra l'aligner dans un change à part.
- Le format compact pour d'autres montants (cours, objectif, EPS) : ils sont de l'ordre de l'unité et lisibles tels quels.
- La conversion des capitalisations entre devises dans le Dashboard : elle reste réservée au Screener.
