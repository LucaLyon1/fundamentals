# Design

## Decisions

- Échelle de temps en HTML sous la courbe, pas dans le SVG : la courbe est étirée (`preserveAspectRatio="none"`), un texte SVG y serait déformé. Chaque année est placée au pourcentage de l'indice du premier point de sa date ; les points d'un indicateur sont réguliers (mensuels ou trimestriels), donc l'indice suit le temps.
- La gouttière des seuils (84 px à droite) est laissée libre par l'échelle, pour rester sous le tracé.
- Grille 2 × 2 à parts égales plutôt que le CAPE seul en pleine largeur : les deux indicateurs de valorisation se lisent côte à côte, sur le même rendu.
