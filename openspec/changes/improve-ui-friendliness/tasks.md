# Tasks

## 1. Action principale

- [ ] 1.1 Ajouter `.button-primary` dans `app.css` (36 px de haut, fond Texte 1, texte Fond, graisse 600, coins à 5 px ; survol à 90 % ; inactif à 35 % d'opacité ; focus au contour commun) ; capture Chrome du rendu repos, survol, focus et inactif
- [ ] 1.2 Passer « Lancer / Relancer la simulation » (`MonteCarloPanel.tsx`), « Rapport » (`ProductReport.tsx`), « Structurer » (`Selection.tsx`) et « Ajouter au produit » (`StockPage.tsx`) à `.button-primary` ; tests « Monte Carlo », « Une seule par écran » et « Action inactive » (une seule `.button-primary` par écran rendu)

## 2. Produit vide guidé

- [ ] 2.1 Dans `StructuringPage.tsx`, remplacer la phrase vide par les trois chemins et leurs phrases ; focus sur le champ de recherche à l'ouverture d'un produit vide ; tests « Ouverture d'un produit vide » et « Produit non vide »
- [ ] 2.2 « Choisir dans le Screener » ouvre `/screener` avec la vue carte (état `screenerView` d'`App.tsx`) ; « Choisir dans le Dashboard » ouvre `/` ; test « Vers la carte du Screener » de bout en bout dans `StructuringPage.test.tsx` ou `selection.test.tsx`

## 3. Textes de guidage

- [ ] 3.1 Passer les aides de saisie, les erreurs de saisie et les notes d'explication (Mécanisme, Résultat, Monte Carlo, Suggestions, constructeur de critères) en 13 px Texte 2 ; le micro reste pour tickers, dates et sources ; captures avant / après du sous-onglet Produit et du Monte Carlo à 1 440 px

## 4. Documentation et vérification

- [ ] 4.1 Mettre à jour DESIGN.md : nouvelle section « Boutons » (action principale, bouton secondaire, bouton de filtre et choix sélectionné), rôle « Texte de guidage » dans le tableau de typographie, état vide du sous-onglet Produit ; et la ligne du change dans PLAN.md
- [ ] 4.2 Lancer vitest, oxlint, `npm run build` et `openspec validate improve-ui-friendliness --strict`
- [ ] 4.3 Séance avec le structureur sur un parcours complet (choisir trois sous-jacents depuis la carte, régler un Phoenix, simuler, générer le rapport) ; noter chaque hésitation et confirmer ou infirmer les trois hypothèses de la proposition avant d'archiver

## Workflow follow-up

- Archiver après `add-sidebar-navigation`, qui crée la capacité `app-shell`.
