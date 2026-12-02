# Proposal

## Why

Le Screener (`add-stock-screener`) laisse poser n'importe quels critères. Encore faut-il savoir par où commencer, et pouvoir retrouver un screen qu'on a mis au point. Ce change ajoute des screens prédéfinis, qui servent de points de départ éprouvés, et l'enregistrement de ses propres screens dans le navigateur. C'est le dernier des quatre changes du Screener.

## What Changes

- **Menu « Screens »**, au-dessus du constructeur de critères, à côté du titre de l'onglet. C'est un menu déroulant, comme les filtres du Dashboard, en deux sections :
  - « Prédéfinis » : six screens, chacun avec une description d'une ligne ;
  - « Mes screens » : les screens enregistrés, du plus récent au plus ancien.
- **Six screens prédéfinis**, tous en « Toutes les conditions » :
  - **Value** : PER entre 0 et 15, cours / valeur comptable ≤ 2, DIV% ≥ 2 ;
  - **Rendement** : DIV% ≥ 4, dette / fonds propres ≤ 1,5, bêta ≤ 1 ;
  - **Croissance raisonnable (GARP)** : PEG entre 0 et 1,5, croissance des bénéfices ≥ 10 %, PER ≤ 25 ;
  - **Momentum** : Perf. 3 mois ≥ 10 %, écart à la moyenne mobile 200 jours ≥ 0, écart au plus haut sur 52 semaines ≥ −10 % ;
  - **Qualité** : ROE ≥ 15 %, marge opérationnelle ≥ 15 %, dette / fonds propres ≤ 1 ;
  - **Plébiscitées** : consensus Strong Buy ou Buy, Potentiel ≥ 15 %, au moins 10 analystes.
- **Ouvrir un screen** remplace les critères, la combinaison et le tri du constructeur. Le nom du screen ouvert s'affiche, avec la mention « modifié » dès qu'on change un critère.
- **Enregistrer** : un bouton « Enregistrer », qui demande un nom (60 caractères au plus) dans le menu.
  - Les critères, la combinaison et le tri sont gardés dans le navigateur (`localStorage`), sans compte.
  - Un nom déjà pris demande confirmation avant de remplacer.
  - « Enregistrer » sur un screen enregistré et modifié met ce screen à jour.
- **Gérer** : renommer et supprimer un screen enregistré depuis le menu. La suppression demande confirmation.
- **Robustesse** :
  - des données enregistrées illisibles sont ignorées, sans bloquer l'écran ;
  - un critère qui porte sur un indicateur disparu du catalogue est retiré à l'ouverture, avec un avertissement.

## Capabilities

### New Capabilities
- `screener-presets` : screens prédéfinis, ouverture d'un screen, enregistrement, renommage et suppression dans le navigateur, et robustesse des données enregistrées.

### Modified Capabilities
- Aucune : le constructeur de critères (spec `stock-screener`) n'est pas modifié. Le menu « Screens » remplit seulement son état.

## Impact

- **Frontend uniquement** :
  - nouveau module `screens.ts` : définitions prédéfinies, lecture et écriture versionnées dans `localStorage`, validation contre le catalogue ;
  - nouveau composant `ScreensMenu` ;
  - `ScreenerPage` : nom du screen courant et mention « modifié » ;
  - `app.css` ;
  - tests.
- **Documentation** : DESIGN.md (menu Screens) et PLAN.md (feuille de route).
- **Dépendance** : `add-stock-screener` doit être archivé avant ce change.

## Hors périmètre

- La synchronisation des screens entre navigateurs ou appareils, les comptes utilisateurs, et le partage d'un screen par URL ou par fichier.
- Les alertes quand une valeur entre dans un screen ou en sort.
- La création ou la modification de screens prédéfinis par l'utilisateur : il enregistre ses propres screens.
- Le backtest d'un screen sur l'historique.
