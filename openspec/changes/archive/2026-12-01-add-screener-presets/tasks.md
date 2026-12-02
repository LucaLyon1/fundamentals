# Tasks

## 1. Données des screens

- [x] 1.1 Créer `screens.ts` :
  - `PRESETS` ;
  - `fromCriteria` ;
  - `loadScreens` (version, validation, critères ignorés) ;
  - `saveScreens`, protégé contre un stockage indisponible.

  Vérifier par des tests unitaires :
  - les deux exigences « Critères des screens… » (identifiants du catalogue, aller-retour avec `toCriteria`, valeurs du tableau de la spec) ;
  - « Données corrompues » et format de version inconnue ;
  - « Indicateur disparu » (décompte des critères ignorés) ;
  - aller-retour d'enregistrement et de relecture ;
  - stockage indisponible.

## 2. Menu Screens

- [x] 2.1 Créer `ScreensMenu`, construit sur `FilterMenu` :
  - sections « Prédéfinis » et « Mes screens » ;
  - ouverture d'un screen ;
  - « Enregistrer le screen actuel » avec champ de nom, confirmation de remplacement et limite de 50 ;
  - « Mettre à jour » ;
  - renommage et suppression avec confirmation dans le panneau.

  Vérifier par des tests de composant :
  - « Ouverture du menu » ;
  - « Ouverture du screen Value », « Screen Rendement » et « Screen Plébiscitées » (requête envoyée) ;
  - « Nouveau screen », « Nom déjà pris » et « Limite atteinte » ;
  - « Mise à jour » et « Suppression » ;
  - nom vide ou de plus de 60 caractères refusé.
- [x] 2.2 Brancher le menu dans `ScreenerPage` et tenir `currentScreen` dans `App`. Afficher le nom du screen ouvert avec « · modifié », et l'avertissement des critères ignorés. Ajouter les styles. Vérifier par des tests :
  - « Screen modifié » ;
  - retour à l'identique qui efface « modifié » ;
  - persistance après rechargement : nouveau rendu d'`App` avec le même `localStorage`.

## 3. Vérification et documentation

- [x] 3.1 Vérifier que `npm test`, `npm run lint` et `npm run build` passent.
- [x] 3.2 Vérifier dans le navigateur, à 1 440 px, avec des captures :
  - le menu ouvert, avec et sans screens enregistrés ;
  - l'enregistrement et la confirmation de remplacement ;
  - le nom du screen avec « modifié » ;
  - les six screens prédéfinis sur l'univers réel.

  Relever le nombre de valeurs retenues par chaque screen prédéfini, et signaler tout screen qui ne retient aucune valeur.
- [x] 3.3 Mettre à jour la documentation :
  - DESIGN.md : menu Screens ;
  - PLAN.md : feuille de route, avec l'étape 6 faite.

  Vérifier la cohérence avec la spec `screener-presets`.

## Workflow follow-up

- Archiver `add-stock-screener` avant ce change.
