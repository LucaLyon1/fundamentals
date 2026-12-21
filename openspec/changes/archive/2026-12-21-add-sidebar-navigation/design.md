# Design

Rappel : les specs font foi sur tout autre document (ce design, DESIGN.md, PLAN.md, README).

## Context

- `App.tsx` rend `TopBar`, puis, dans chaque `<main>`, `TabNav` (rangée de liens `nav.tabs`, `aria-label="Vues de l’indice"`). Pour les onglets d'indice, il insère `SummaryBand` au-dessus. `StructuringPage` ajoute sa propre rangée `nav.subtabs` dessous.
- `router.ts` définit `TABS` (route, chemin, libellé) dans l'ordre d'affichage, et `STRUCTURING_TABS`.
- `TopBar` affiche `APP_NAME`, les sélecteurs (masqués sur les onglets globaux) et la fraîcheur des données.
- Le frontend n'a que deux dépendances d'exécution (React, Archivo). Aucune icône n'existe aujourd'hui : les rares pictos (croix, grille de sensibilité) sont du texte ou du SVG en ligne.
- DESIGN.md : thème Graphite, la navigation n'est pas une donnée, donc pas de couleur vive ; 24 px entre blocs.

## Goals / Non-Goals

**Goals:** une seule navigation principale, à une place et sous une forme qu'aucune autre n'a ; aucun changement d'URL ni d'état ; un diff limité à la charpente.

**Non-Goals:** pas de refonte des écrans eux-mêmes, pas de bibliothèque de composants.

## Decisions

**1. Charpente en grille CSS.** `.app` devient `grid-template-columns: var(--sidebar-w) minmax(0, 1fr)`. La barre est `position: sticky; top: 0; height: 100dvh`, la colonne de contenu défile avec la page. `--sidebar-w` vaut 224 px dépliée, 56 px repliée. Alternative écartée : `position: fixed` avec une marge sur le contenu. Elle demande de recalculer la marge à chaque bascule, et les modales plein écran (sensibilité, agrandissement) en tiennent déjà compte via le viewport.

**2. Icônes : `lucide-react`.** Le rail replié a besoin d'une icône par entrée, et le bouton de repli en a besoin de deux.
- Les icônes Lucide ont un trait de 2 px homogène, qui va avec Archivo. Chaque icône est un composant importé un par un : le build n'embarque que les neuf utilisées.
- Elles sont `aria-hidden` par défaut. Le nom accessible reste porté par le lien, comme le recommande la doc Lucide.
- Licence ISC.

Correspondance : Dashboard `LayoutDashboard`, Secteurs `ChartPie`, Calendrier corporate `CalendarDays`, Screener `ListFilter`, Macro `Gauge`, News `Newspaper`, Structuration `Layers`, repli `PanelLeftClose` / `PanelLeftOpen`.

Alternative écartée : dessiner neuf SVG à la main. C'est faisable, mais il faudrait tenir à la main un style cohérent pour les icônes à venir, comme celles des états vides du change `improve-ui-friendliness`.

**3. `TABS` porte son groupe.** Chaque entrée de `TABS` gagne `group: 'index' | 'markets' | 'products'`, `icon` et `description` (la phrase de l'en-tête d'écran), dans le nouvel ordre. Le composant `Sidebar` les regroupe et remplace `TabNav`, qui est supprimé. L'en-tête d'écran (`ScreenHeader`) lit `TABS` pour le titre et la phrase, et reçoit le nom de l'indice pour les onglets d'indice. Une seule source pour l'ordre, les libellés et les phrases.

**4. Repli.** L'état initial vient de `localStorage` (clé `sidebar`, `"collapsed"` ou `"expanded"`), sinon de `matchMedia('(min-width: 1100px)')`. Il est lu une fois au montage et écrit à chaque bascule. On ne suit pas le redimensionnement de la fenêtre : la barre qui bougerait seule pendant un redimensionnement surprendrait. Repliée, l'infobulle est le libellé de l'entrée lui-même, masqué visuellement (et non `display: none`, pour qu'il reste le nom accessible), puis affiché à droite de l'icône en CSS au survol et au focus clavier. Alternative écartée : `useTooltip`, qui place une bulle de 340 px sous son ancre, faite pour les en-têtes de colonnes et non pour un rail de 56 px.

**5. Rendu** (à reporter dans DESIGN.md) :
- barre sur fond Panneau avec un filet droit Filet ; nom de l'application en tête, en 16 px graisse 650 ;
- titres de groupe en libellé de groupe (12 px, capitales, Texte 2) ;
- entrées de 40 px, icône de 18 px et libellé en 14 px graisse 550, en Texte 2 ;
- entrée courante en Texte 1, sur fond Survol, avec un trait de 2 px Texte 1 à gauche ;
- aucune couleur vive.

L'en-tête d'écran prend le titre d'écran (24 px, 650) et la phrase en texte courant Texte 2, à 24 px du bloc suivant. Les sous-onglets de Structuration gardent leur rendu actuel. Leur ressemblance avec la rangée d'onglets venait de l'empilement, qui disparaît.

## Risks / Trade-offs

- [Largeur perdue : 224 px] → le tableau des valeurs défile déjà horizontalement avec la colonne Société figée, et le rail ne prend que 56 px. À vérifier en capture à 1 440 px (tâche 4.2).
- [Sélecteurs d'indice loin du groupe « Indice »] → le titre du groupe nomme l'indice, pour que le lien se voie. Si le structureur bute encore, les sélecteurs pourront rejoindre la barre latérale dans un change à part.
- [Nouvelle dépendance] → une seule, petite et sans dépendance transitive. On la retire en remplaçant neuf imports.

## Migration Plan

Change d'interface seul : pas de donnée à migrer. Retour arrière : réintroduire `TabNav` et l'ancienne grille.
