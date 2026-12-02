# Tasks

## 1. Format et colonne

- [x] 1.1 Ajouter `formatCap(value, currency)` à `format.ts` : échelle, 3 chiffres significatifs, passage à l'échelle supérieure, zéros finaux retirés, symbole ou code ISO. Vérifier par des tests unitaires :
  - « Milliers de milliards » (« 5,17 T$ ») et « Centaines de milliards » (« 843 Md$ ») ;
  - « Zéro final retiré » (« 8,4 Md£ », pence ramenés aux livres) ;
  - « Millions » (« 950 M¥ ») et « Arrondi qui change d'unité » (« 1 T€ ») ;
  - devise hors table (« Md CHF ») et devise inconnue ;
  - valeur `null`.
- [x] 1.2 Faire rendre la colonne `marketCap` avec `formatCap` et l'unité dans `.cap-unit`. Retirer son `unit` d'en-tête, et mettre à jour `HELP.marketCap` et les styles. Vérifier par des tests :
  - « Indice en pence » et « Indice en dollars » (en-tête « Cap. ») ;
  - « Capitalisation » ;
  - « Valeur du FTSE cotée en dollars » (« 45,6 Md$ » sans code supplémentaire) ;
  - cellule Cap. du Calendrier corporate au même format ;
  - tri par Cap. inchangé ;
  - page d'une valeur inchangée (« 100,0 Md USD »).

  Mettre à jour les tests existants qui attendaient « Cap. Md$ » ou « 5 167,4 ».

## 2. Vérification et documentation

- [x] 2.1 Vérifier que `npm test`, `npm run lint` et `npm run build` passent.
- [x] 2.2 Vérifier dans le navigateur, à 1 440 px, sur le S&P 100, le FTSE 100 (dont CPG.L) et le Nikkei 225, avec des captures avant et après :
  - la colonne Cap. du Dashboard et du Calendrier ;
  - l'alignement à droite ;
  - le gain de largeur du tableau.
- [x] 2.3 Mettre à jour DESIGN.md :
  - règle n° 2, avec l'exception de la capitalisation ;
  - règle n° 6, avec le format compact ;
  - tableau des familles (« Cap. ») ;
  - écran de référence.

  Vérifier que le texte correspond à l'exigence « Capitalisation compacte ».
