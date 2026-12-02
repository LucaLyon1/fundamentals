# Proposal

## Why

L'interface est dense et sa hiérarchie est plate, ce qui la rend fatigante à lire :
- le texte courant est à 13 px et les micro-textes à 11 px ;
- les titres de panneaux (« Cours sur 6 mois », « Actualités ») ont le même style que les libellés de famille (« Marché ») et que les en-têtes de colonnes : des capitales de 11 px en Texte 2 ;
- les paires libellé / valeur, les actualités et le pied de tableau sont serrés.

L'utilisateur demande un effort de lisibilité : espacer les éléments, agrandir légèrement les polices et hiérarchiser l'information.

## What Changes

- **Échelle typographique** relevée d'un cran :
  - texte courant et cellules : 14 px ;
  - en-têtes de colonnes et micro : 12 px ;
  - titre d'écran : 24 px ;
  - chiffre clé : 28 px ;
  - interligne : 1,45.
- **Nouveau rôle « Titre de section »** : 16 px, graisse 650, en Texte 1 et en casse normale, pour les titres de panneaux. Les capitales de 12 px sont réservées aux libellés de groupe : familles d'indicateurs, groupes des données approfondies, objectifs de cours. On passe ainsi de un à trois niveaux : section, groupe, paire.
- **Rythme** :
  - lignes du tableau de 56 px (contre 40) et 20 px entre les colonnes ;
  - 24 px entre les blocs d'un écran ;
  - barre supérieure de 64 px ;
  - tuiles, panneaux, paires libellé / valeur, actualités et pied de tableau desserrés.
- **Repères** :
  - le nom de la société passe en graisse 550 dans le tableau, et le ticker passe sous le nom au lieu d'être à côté. Le tableau y gagne en largeur ;
  - les titres d'actualités sont en 15 px ;
  - les résumés d'actualités sont limités à 100 caractères par ligne.
- **Libellés du dividende** : la colonne et la tuile « Rendement » deviennent « DIV% », et la colonne « Ex-date » devient « EX-DIV ». Ces libellés sont plus courts et plus explicites pour un lecteur de marché.
- **Libellés du consensus** : Strong Buy, Buy, Hold, Sell et Strong Sell, en anglais comme sur les marchés, à la place d'Achat fort… Vente forte. Chaque libellé est posé dans une pastille de la couleur de son cran. La barre de répartition passe de 64 × 6 px à 72 × 10 px, avec des extrémités arrondies. Les décomptes de votes deviennent « 26 buy · 13 hold · 6 sell ». À côté du libellé, le score moyen de 1 à 5 remplace le nombre d'analystes.
- **Ordre des colonnes** : Identité, Marché (Clôture, Var. j, Cap.), Valorisation, Analystes, Volatilité (10 j, 30 j, 50 j), Dividende et Agenda. La lecture suit le prix, ce que vaut la valeur, l'avis des analystes, puis le risque. La volatilité 20 j est retirée de l'affichage ; l'API la fournit toujours.
- **Couleur** : les volatilités ne sont plus colorées, ni dans le tableau ni dans la tuile Vol. 30 j. La couleur reste sur la variation du jour, la valorisation, le rendement et le potentiel.
- **Score du consensus** : à 1 décimale. Près des seuils, le chiffre arrondi peut sembler contredire le libellé (1,46 s'affiche « Strong Buy 1,5 ») ; on l'accepte pour garder un affichage sobre.
- **Consensus plus frappant** : libellés en capitales, dans une pastille aux coins arrondis, sans filet. Les couleurs sont franches : Strong Buy vert franc, Buy vert clair, Hold orange, Sell rouge, Strong Sell rouge vif. La barre de répartition reprend le vert, l'orange et le rouge. Le violet ne sert plus qu'au repère de l'objectif moyen.
- **Potentiel** : seul le pourcentage est affiché, en gras ; le potentiel absolu disparaît.
- **Specs** : le chiffre clé de la synthèse passe de 24 à 28 px (`index-summary`), et le titre de la page d'une valeur de 20 à 24 px (`stock-page`).

## Capabilities

### Modified Capabilities
- `index-summary` : taille du chiffre clé des tuiles, libellé de la tuile DIV%, et libellé anglais en pastille dans la tuile Consensus.
- `screener-table` : libellés des colonnes DIV% et EX-DIV, et libellés anglais du consensus en pastille.
- `stock-page` : taille du titre d'écran dans l'en-tête et libellés des indicateurs du dividende, et décomptes de votes en anglais.

## Impact

- Frontend uniquement : `styles/tokens.css`, `styles/app.css`, la classe des titres de groupe (`StockPage`, `Fundamentals`, `ConsensusDetail`) et la largeur des infobulles (`useTooltip`).
- DESIGN.md : typographie, rythme des tableaux, écran de référence.
- Aucun changement de données, d'API ni de backend.

## Hors périmètre

- Le réglage de densité (compacte / confort) et les autres réglages utilisateur, toujours non implémentés.
- Une refonte de la largeur du tableau : il défilait déjà horizontalement à 1 440 px, et il défile un peu plus, avec la colonne Société toujours figée.
- Le mode daltonisme et les couleurs : aucune couleur ne change.
