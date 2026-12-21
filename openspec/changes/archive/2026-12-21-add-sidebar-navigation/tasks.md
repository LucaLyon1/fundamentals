# Tasks

## 1. Données de navigation

- [x] 1.1 Dans `frontend/src/router.ts`, réordonner `TABS` (Dashboard, Secteurs, Calendrier corporate, Screener, Macro, News, Structuration) et ajouter `group`, `icon` et `description` à chaque entrée (design, décision 3) ; `router.test.tsx` vert, URL inchangées
- [x] 1.2 Ajouter `lucide-react` aux dépendances du frontend ; `npm run build` passe et le bundle n'embarque que les icônes importées. Fait : `vite build` passe et seules les 9 icônes utilisées sont dans le bundle ; `tsc -b` échoue sur une erreur antérieure au change (`api.test.ts` : `vol252` absent de `STOCK_KEYS` et de la fixture FTSE 100 depuis 700baad), hors périmètre

## 2. Barre latérale

- [x] 2.1 Créer `components/Sidebar.tsx` : nom de l'application, trois groupes titrés (« Indice · <indice> », « Tous marchés », « Produits »), liens avec `aria-current="page"` sur l'onglet affiché (Structuration courante sur tous ses sous-onglets, aucune sur la page d'une valeur) ; tests des scénarios « Ouverture de l'application », « Changement d'indice », « Sous-onglet de Structuration » et « Page d'une valeur » de `app-shell`
- [x] 2.2 Repli : bouton « Replier la barre » / « Déplier la barre », rail d'icônes avec infobulles en CSS (design, décision 4), état gardé dans `localStorage`, défaut selon la largeur 1 100 px (design, décision 4) ; tests « Replier », « Choix gardé », « Fenêtre étroite », « Entrée repliée au clavier »
- [x] 2.3 Dans `App.tsx`, poser la grille deux colonnes et la barre latérale sticky, retirer `TabNav` de chaque `<main>`, supprimer `TabNav.tsx` ; retirer le nom de l'application de `TopBar` ; adapter `tabs.test.tsx` et `TopBar.test.tsx` (navigation « Navigation principale »)

## 3. En-tête d'écran

- [x] 3.1 Créer `ScreenHeader` (titre d'écran, nom de l'indice pour les onglets d'indice, phrase de `TABS`) et le poser en tête de chaque onglet, au-dessus de la synthèse pour les onglets d'indice ; tests « En-tête d'un onglet d'indice », des sept « Phrase de … » (`app-shell`) et de « Ordre des zones » (`index-tabs`)
- [x] 3.2 Dans `StructuringPage`, garder les sous-onglets sous l'en-tête ; test « Une seule navigation horizontale » (une seule `nav` horizontale dans le contenu)

## 4. Documentation et vérification

- [x] 4.1 Mettre à jour DESIGN.md : « Écran de référence » (zones), « Onglets » remplacé par « Barre latérale » (rendu de la décision 5), en-tête d'écran ; et la ligne du change dans PLAN.md
- [x] 4.2 Captures Chrome sans tête à 1 440 px et 1 000 px (Dashboard, Screener carte, Structuration Produit et Monte Carlo), barre dépliée et repliée ; vérifier qu'aucun tableau ne perd sa colonne figée ni ne déborde de son cadre. Fait le 2026-12-18 : tableau du Dashboard défilant dans son cadre, colonne Société figée, à 1 440 et 1 000 px ; infobulle du rail au focus clavier. Restent vides, sans lien avec ce change : la carte du Screener (`vol252` nul pour les 542 points de l'API en cours) et le produit de démonstration (non amorcé)
- [x] 4.3 Lancer vitest, oxlint, `npm run build` et `openspec validate add-sidebar-navigation --strict`. Fait : 683 tests verts, oxlint sans erreur (7 avertissements antérieurs), `vite build` vert, validation stricte verte ; `tsc -b` : erreur antérieure de 1.2
- [ ] 4.4 Faire essayer la nouvelle navigation au structureur et noter s'il hésite encore entre deux navigations
