# Design

> **Consigne : les specs ont toujours la priorité.** En cas d'écart entre ce document (ou DESIGN.md) et les specs (`specs/`), ce sont les specs qui font foi.

## Context

Voir proposal.md pour la motivation. Les tailles et espacements sont centralisés dans `frontend/src/styles/tokens.css`. Seules deux specs fixent une taille en pixels : le chiffre clé de la synthèse et le titre de la page d'une valeur.

## Decisions

- **Un cran, pas plus.** Chaque taille gagne 1 à 4 px. L'outil reste un screener dense : 18 colonnes, et une page d'une valeur qui doit tenir en peu d'écrans.
- **Trois niveaux de titre** :

  | Niveau | Style | Exemples |
  | --- | --- | --- |
  | Titre de section | 16 px, 650, Texte 1, casse normale | Cours sur 6 mois, Consensus, Données approfondies, Actualités |
  | Libellé de groupe | 12 px, 600, capitales, interlettrage +6 %, Texte 2 | Marché, Valorisation, Croissance, Objectifs de cours |
  | Libellé de paire | 14 px, 400, Texte 2 | PER, Marge nette |

  Les titres de section ne sont plus en capitales : les capitales servent déjà aux en-têtes de colonnes et aux libellés de groupe, et un troisième usage effaçait la hiérarchie.
- **Nouveaux jetons** : `--fs-section` (16 px), `--lh-text` (1,45), `--cell-pad` (10 px) et `--section-gap` (24 px). On garde `--gutter` (16 px) pour les espacements internes.
- **Infobulles** : 13 px pour un interligne de 1,5, sur une largeur de 340 px (contre 320) pour garder le même nombre de lignes.
- **Largeur du tableau** : le texte plus grand et les cellules plus larges élargissent le tableau d'environ 10 %. C'est acceptable : il défilait déjà à 1 440 px et la colonne Société reste figée. La colonne Secteur passe de 150 à 170 px au plus, pour que « Communication Services » ne soit pas tronqué.
- **Ticker sous le nom** : la cellule Société tient sur deux lignes, d'où des lignes de 56 px, qui laissent de l'air autour des deux lignes et de la pastille de consensus. La colonne n'est plus aussi large que le nom et le ticker mis bout à bout, ce qui compense en partie l'élargissement.

## Risks / Trade-offs

- Avec 20 lignes de 56 px, le tableau dépasse un peu la hauteur d'un écran de portable. On accepte ce compromis : le bouton « Afficher 20 de plus » le borne déjà.
